"""Multi-step AI Agent Orchestrator (Gemini Native Function Calling + Honest Deterministic Local Engine)."""
import json
import logging
import re
import time
from typing import Any, Optional
import httpx
from sqlalchemy.orm import Session

from app.agents.approval import create_approval_request
from app.agents.memory import get_or_create_conversation, load_agent_context
from app.agents.prompts import SYSTEM_PROMPT
from app.agents.tools import execute_tool, list_tool_schemas
from app.core.constants import INDONESIAN_COMMODITIES
from app.core.config import get_settings
from app.models.entities import (
    AgentExecutionLog,
    AgentMessage,
    CultivationProject,
    PurchaseOrder,
    User,
)
from app.utils.formatters import format_rupiah

settings = get_settings()
logger = logging.getLogger(__name__)

GEMINI_FALLBACK_MODELS = (
    "gemini-2.5-flash",
    "gemini-2.5-flash-lite",
    "gemini-flash-latest",
    "gemini-3.5-flash-lite",
)


def _classify_intent(message: str) -> str:
    m = message.lower()
    if any(k in m for k in ["terima po", "setujui po", "tolak po", "counteroffer", "nego", "tawar", "po-", "harga po", "penawaran", "purchase order", "daftar po"]):
        return "PO_ANALYSIS"
    if any(k in m for k in ["bandingkan", "seluruh proyek", "semua proyek", "perbandingan"]):
        return "COMPARE_PROJECTS"
    if any(k in m for k in ["laporan monitoring", "monitoring", "kondisi tanaman"]):
        return "MONITORING_ANALYSIS"
    if any(k in m for k in ["jadwal tanam", "kapan tanam", "keterlambatan", "terlambat", "estimasi panen"]):
        return "SCHEDULE_AND_DELAY"
    if any(k in m for k in ["laporan", "ringkasan keuangan", "rekap"]):
        return "FINANCIAL_REPORT"
    if any(k in m for k in ["keuntungan", "laba", "profit", "margin", "bep", "harga impas", "biaya operasional", "proyeksi keuangan", "proyek "]):
        return "PROFIT_ANALYSIS"
    if any(k in m for k in [
        "harga", "pasar", "musim", "berita", "tren", "panen raya",
        "tanaman", "pertanian", "pangan", "bawang", "cabai", "tomat",
        "padi", "wortel", "kentang", "sayur", "buah", "harga hari ini",
        "pasokan", "sentra produksi", "pembelian",
    ]):
        return "GENERAL_AGRICULTURE"
    if any(k in m for k in ["hama", "penyakit", "daun", "cuaca"]):
        return "MONITORING_ANALYSIS"
    return "PROFIT_ANALYSIS"


def _extract_po_number(message: str) -> Optional[str]:
    match = re.search(r"(PO-\d{4}-\d{3,4})", message, re.IGNORECASE)
    return match.group(1).upper() if match else None


def _extract_counteroffer_price(message: str) -> Optional[float]:
    m = re.search(r"rp\s?([\d.]{4,9})", message, re.IGNORECASE)
    if m:
        raw = m.group(1).replace(".", "")
        if raw.isdigit():
            val = float(raw)
            if 5000 <= val <= 200000:
                return val
    return None


def _run_logged_tool(
    db: Session,
    user: User,
    conversation_id: str,
    message_id: str,
    step_order: int,
    step_name: str,
    tool_name: str,
    tool_input: dict[str, Any],
    logs_out: list[dict[str, Any]],
) -> dict[str, Any]:
    t0 = time.perf_counter()
    status_val = "COMPLETED"
    error_msg = None
    try:
        output = execute_tool(db, user, tool_name, tool_input)
    except Exception as exc:
        output = {"error": str(exc)}
        status_val = "FAILED"
        error_msg = str(exc)
    duration_ms = max(1, int((time.perf_counter() - t0) * 1000))

    log_row = AgentExecutionLog(
        conversation_id=conversation_id,
        message_id=message_id,
        step_order=step_order,
        step_name=step_name,
        tool_name=tool_name,
        tool_input=tool_input,
        tool_output=output,
        status=status_val,
        duration_ms=duration_ms,
        error_message=error_msg,
    )
    db.add(log_row)
    db.flush()
    logs_out.append(
        {
            "id": log_row.id,
            "step_order": step_order,
            "step_name": step_name,
            "tool_name": tool_name,
            "tool_input": tool_input,
            "tool_output": output,
            "status": status_val,
            "duration_ms": duration_ms,
            "error_message": error_msg,
        }
    )
    return output


def _try_gemini_synthesis(
    user_message: str,
    tool_results: dict[str, Any],
    user_role: str = "FARMER",
) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Optional Gemini prose enhancement using real backend tool results (never fabricates numbers)."""
    api_key = settings.GEMINI_API_KEY.strip()
    if not api_key:
        return None, None, None

    configured_model = (settings.GEMINI_MODEL or "").strip()
    candidates: list[str] = []
    for model_name in [configured_model, *GEMINI_FALLBACK_MODELS]:
        if model_name and model_name not in candidates:
            candidates.append(model_name)

    role_instruction = (
        "Pengguna saat ini berperan sebagai PEMBELI / DISTRIBUTOR. "
        "Fokuskan sudut pandang pada daya saing harga beli, efisiensi pengadaan, ketersediaan pasokan, dan negosiasi pembelian. "
        "JANGAN menyarankan pembeli untuk 'menerima PO sendiri' atau 'menjual panen' — pembeli hanya dapat bernegosiasi (counteroffer) atau membuat PO baru."
        if user_role == "BUYER"
        else "Pengguna saat ini berperan sebagai PETANI. Fokuskan sudut pandang pada biaya produksi (HPP/BEP), margin keuntungan, kesehatan tanaman, jadwal panen, dan keputusan menerima/menolak/negosiasi PO."
    )
    serialized_tools = json.dumps(tool_results, ensure_ascii=False, default=str)
    prompt = (
        f"{SYSTEM_PROMPT}\n\n"
        f"Peran pengguna aktif: {user_role}\n"
        f"{role_instruction}\n\n"
        f"Pertanyaan pengguna:\n{user_message}\n\n"
        f"Hasil eksekusi tool backend NYATA (JSON):\n{serialized_tools}\n\n"
        "Jawab sebagai asisten pertanian umum bila pertanyaan tidak hanya membahas PO. "
        "Gunakan angka dan sumber dari hasil tool di atas; boleh merangkum judul berita/tautan eksternal "
        "yang benar-benar tersedia, tetapi jangan mengarang fakta atau harga. "
        "Tulis respons analisis ringkas, jelas, terstruktur dalam Bahasa Indonesia (maksimal 220 kata). "
        "Cantumkan secara jujur jika data berstatus LIVE, SAMPLE, atau UNAVAILABLE."
    )

    last_error: Optional[str] = None
    with httpx.Client(timeout=20.0) as client:
        for model_name in candidates:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent"
            try:
                resp = client.post(
                    url,
                    params={"key": api_key},
                    json={"contents": [{"parts": [{"text": prompt}]}]},
                )
                if resp.status_code == 404:
                    last_error = f"Model '{model_name}' tidak tersedia (HTTP 404)."
                    logger.warning("Gemini model unavailable: %s", last_error)
                    continue
                if resp.status_code >= 400:
                    try:
                        err_msg = resp.json().get("error", {}).get("message") or resp.text[:200]
                    except Exception:
                        err_msg = resp.text[:200]
                    last_error = f"Gemini HTTP {resp.status_code} ({model_name}): {err_msg}"
                    logger.warning("Gemini API error: %s", last_error)
                    if resp.status_code in {400, 401, 403}:
                        break
                    continue
                data = resp.json()
                parts = (
                    data.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [])
                )
                text = "\n".join(
                    str(part.get("text", "")).strip()
                    for part in parts
                    if isinstance(part, dict) and part.get("text") and not part.get("thought")
                ).strip()
                if text:
                    return text, model_name, None
                last_error = f"Gemini ({model_name}) mengembalikan respons kosong."
            except Exception as exc:
                last_error = f"Gemini ({model_name}) gagal dihubungi: {exc}"
                logger.warning("Gemini synthesis exception: %s", last_error)

    return None, None, last_error


def run_agent_chat(
    db: Session,
    user: User,
    message: str,
    conversation_id: Optional[str] = None,
    project_id: Optional[str] = None,
    purchase_order_id: Optional[str] = None,
) -> dict[str, Any]:
    """Execute the full multi-step PANGANKU AI orchestration pipeline."""
    title = message[:60] + ("..." if len(message) > 60 else "")
    conv = get_or_create_conversation(
        db,
        user=user,
        conversation_id=conversation_id,
        project_id=project_id,
        purchase_order_id=purchase_order_id,
        title=title,
    )

    user_msg = AgentMessage(conversation_id=conv.id, role="USER", content=message)
    db.add(user_msg)
    db.flush()

    ctx = load_agent_context(
        db,
        user=user,
        project_id=project_id or conv.project_id,
        purchase_order_id=purchase_order_id or conv.purchase_order_id,
    )
    active_project: Optional[CultivationProject] = ctx["active_project"]
    active_po: Optional[PurchaseOrder] = ctx["active_po"]

    # Step 1: Intent classification (logged)
    intent = _classify_intent(message)
    message_lower = message.casefold()
    mentioned_commodities = [
        str(item["name"])
        for item in INDONESIAN_COMMODITIES
        if str(item["name"]).casefold() in message_lower
    ]
    if (
        user.role == "FARMER"
        and mentioned_commodities
        and intent not in {"PO_ANALYSIS", "GENERAL_AGRICULTURE", "MONITORING_ANALYSIS"}
    ):
        projects = (
            db.query(CultivationProject)
            .filter(CultivationProject.farmer_id == user.id)
            .order_by(CultivationProject.created_at.desc())
            .all()
        )
        matching_project = next(
            (
                project for project in projects
                if any(
                    commodity.casefold() in project.commodity.casefold()
                    or project.commodity.casefold() in commodity.casefold()
                    or commodity.casefold() in project.name.casefold()
                    for commodity in mentioned_commodities
                )
            ),
            None,
        )
        if matching_project:
            active_project = matching_project
        else:
            active_project = None
            intent = "NO_MATCHING_PROJECT"
    po_number_in_msg = _extract_po_number(message)
    logs_out: list[dict[str, Any]] = []

    def _log_step(order: int, name: str, status_val: str = "COMPLETED", tool_name: Optional[str] = None, output: Optional[dict] = None):
        row = AgentExecutionLog(
            conversation_id=conv.id,
            message_id=user_msg.id,
            step_order=order,
            step_name=name,
            tool_name=tool_name,
            tool_input={"intent": intent},
            tool_output=output or {},
            status=status_val,
            duration_ms=2,
        )
        db.add(row)
        db.flush()
        logs_out.append(
            {
                "id": row.id,
                "step_order": order,
                "step_name": name,
                "tool_name": tool_name,
                "tool_input": {"intent": intent},
                "tool_output": output or {},
                "status": status_val,
                "duration_ms": 2,
                "error_message": None,
            }
        )

    _log_step(1, "Memahami permintaan & mengklasifikasikan niat", output={"intent": intent, "role": user.role})

    step = 2
    tool_bag: dict[str, Any] = {}
    structured_card: dict[str, Any] = {"type": "analysis", "metrics": [], "recommendations": [], "risks": [], "assumptions": []}
    created_approval: Optional[dict[str, Any]] = None
    reply_text = ""

    if intent == "NO_MATCHING_PROJECT":
        commodity_list = ", ".join(mentioned_commodities)
        structured_card = {
            "type": "context_required",
            "title": "Proyek Komoditas Belum Ditemukan",
            "metrics": [],
            "recommendations": [],
            "risks": [],
            "assumptions": ["Analisis tidak menggunakan proyek komoditas lain secara otomatis."],
        }
        reply_text = (
            f"Saya belum menemukan proyek budidaya **{commodity_list}** pada akun Anda. "
            "Buat atau tautkan proyek dengan komoditas tersebut terlebih dahulu agar analisis "
            "biaya, risiko, dan estimasi panen tidak keliru memakai data tanaman lain."
        )

    elif intent == "PO_ANALYSIS":
        po_input = {"po_number": po_number_in_msg} if po_number_in_msg else ({"po_id": active_po.id} if active_po else {})
        po_data = _run_logged_tool(db, user, conv.id, user_msg.id, step, "Mengambil data Purchase Order", "get_purchase_orders", po_input, logs_out)
        step += 1
        tool_bag["po"] = po_data

        if "error" in po_data or ("id" not in po_data and not po_data.get("purchase_orders")):
            reply_text = "Saat ini belum ditemukan Purchase Order aktif yang sesuai. Silakan buka halaman Marketplace untuk meninjau penawaran tersedia."
        elif user.role == "BUYER":
            all_pos_data = po_data if "purchase_orders" in po_data else _run_logged_tool(
                db, user, conv.id, user_msg.id, step, "Mengambil daftar Purchase Order pembeli", "get_purchase_orders", {}, logs_out
            )
            if "purchase_orders" not in po_data:
                step += 1
            if "id" not in po_data and po_data.get("purchase_orders"):
                po_id_target = po_data["purchase_orders"][0]["id"]
                po_data = _run_logged_tool(db, user, conv.id, user_msg.id, step, "Memuat rincian PO terpilih", "get_purchase_orders", {"po_id": po_id_target}, logs_out)
                step += 1

            mkt_data = _run_logged_tool(
                db, user, conv.id, user_msg.id, step,
                "Membandingkan harga PO dengan referensi pasar",
                "compare_market_prices",
                {"offered_price_per_kg": po_data["offered_price_per_kg"], "commodity": po_data["commodity"]},
                logs_out,
            )
            step += 1
            tool_bag.update({"po": po_data, "all_pos": all_pos_data, "market": mkt_data})

            qty = float(po_data["quantity_kg"])
            offered = float(po_data["offered_price_per_kg"])
            total_val = float(po_data.get("total_value", round(qty * offered, 2)))
            market_avg = float(mkt_data.get("market_average_price_per_kg", offered))
            diff_per_kg = round(offered - market_avg, 2)
            diff_pct = float(mkt_data.get("difference_pct", 0.0))
            po_number = po_data.get("po_number")
            po_status = po_data.get("status", "OFFERED")
            po_list = all_pos_data.get("purchase_orders", []) if isinstance(all_pos_data, dict) else []
            msg_lower = message.lower()
            counter_price = _extract_counteroffer_price(message)

            risks = [
                "Harga pasar dapat berubah sesuai pasokan dan cuaca di sentra produksi.",
            ]
            if mkt_data.get("assessment") == "DI_ATAS_PASAR":
                risks.append(
                    f"Harga PO {format_rupiah(offered)}/kg berada {abs(diff_pct):.1f}% di atas rata-rata pasar ({format_rupiah(market_avg)}/kg)."
                )

            if po_status in {"OFFERED", "NEGOTIATING"} and (
                counter_price or any(k in msg_lower for k in ["nego", "counteroffer", "tawar"])
            ):
                target_price = counter_price or min(offered, market_avg)
                payload = {
                    "po_number": po_number,
                    "proposed_price_per_kg": round(target_price, 0),
                    "proposed_quantity_kg": qty,
                    "message": f"Pembeli mengajukan penyesuaian harga {format_rupiah(target_price)}/kg berdasarkan referensi pasar terkini.",
                }
                reason_sum = f"Menyiapkan penawaran balik (counteroffer) {format_rupiah(target_price)}/kg untuk {po_number}."
                approval = create_approval_request(
                    db,
                    conversation_id=conv.id,
                    user=user,
                    action_type="prepare_counteroffer",
                    target_entity_type="purchase_order",
                    target_entity_id=po_data["id"],
                    proposed_payload=payload,
                    reasoning_summary=reason_sum,
                    supporting_data={
                        "po_number": po_number,
                        "offered_price_per_kg": offered,
                        "market_average_price_per_kg": market_avg,
                        "data_type": mkt_data.get("data_type", "SAMPLE"),
                    },
                    financial_impact={"quantity_kg": qty, "gross_revenue": round(target_price * qty, 2)},
                    potential_risks=risks,
                )
                created_approval = {
                    "id": approval.id,
                    "action_type": approval.action_type,
                    "target_entity_type": approval.target_entity_type,
                    "target_entity_id": approval.target_entity_id,
                    "proposed_payload": approval.proposed_payload,
                    "reasoning_summary": approval.reasoning_summary,
                    "supporting_data": approval.supporting_data,
                    "financial_impact": approval.financial_impact,
                    "potential_risks": approval.potential_risks,
                    "status": approval.status,
                }
                _log_step(
                    step,
                    "Menunggu persetujuan manusia (Human-in-the-Loop)",
                    status_val="AWAITING_APPROVAL",
                    tool_name="prepare_counteroffer",
                    output={"approval_id": approval.id, "action_type": "prepare_counteroffer"},
                )
                step += 1

            assessment_text = (
                f"Harga PO {po_number} ({format_rupiah(offered)}/kg) lebih hemat {abs(diff_pct):.1f}% dibanding rata-rata pasar ({format_rupiah(market_avg)}/kg)."
                if diff_per_kg < 0
                else (
                    f"Harga PO {po_number} ({format_rupiah(offered)}/kg) berada {abs(diff_pct):.1f}% di atas rata-rata pasar ({format_rupiah(market_avg)}/kg) — pertimbangkan negosiasi harga."
                    if diff_per_kg > 0
                    else f"Harga PO {po_number} ({format_rupiah(offered)}/kg) setara dengan rata-rata pasar terkini."
                )
            )
            structured_card = {
                "type": "po_analysis",
                "title": f"Evaluasi Pembelian — {po_number}",
                "po_number": po_number,
                "metrics": [
                    {"label": "Harga PO", "value": f"{format_rupiah(offered)}/kg"},
                    {"label": "Rata-rata Pasar", "value": f"{format_rupiah(market_avg)}/kg ({mkt_data.get('data_type', 'SAMPLE')})"},
                    {"label": "Selisih vs Pasar", "value": f"{diff_pct:+.1f}%"},
                    {"label": "Volume Pesanan", "value": f"{qty:.0f} kg"},
                    {"label": "Total Nilai PO", "value": format_rupiah(total_val)},
                    {"label": "Total PO Akun", "value": f"{len(po_list)} PO"},
                ],
                "recommendation": assessment_text,
                "risks": risks,
                "assumptions": [
                    f"Sumber harga pasar: {mkt_data.get('source', 'Data Contoh')}.",
                    "Analisis pembeli hanya menggunakan data PO Anda dan referensi pasar (biaya internal petani tetap terjaga privat).",
                ],
            }
            reply_text = (
                f"**Evaluasi Pembelian {po_number}**\n\n"
                f"- Komoditas & volume: **{po_data.get('commodity')}** (**{qty:.0f} kg**)\n"
                f"- Harga penawaran PO: **{format_rupiah(offered)}/kg** (total **{format_rupiah(total_val)}**)\n"
                f"- Rata-rata harga pasar ({mkt_data.get('data_type', 'SAMPLE')}): **{format_rupiah(market_avg)}/kg** (selisih **{diff_pct:+.1f}%**)\n"
                f"- Status PO saat ini: **{po_data.get('status_label', po_status)}**\n\n"
                f"{assessment_text}"
            )
            if created_approval:
                reply_text += "\n\nPermintaan persetujuan penawaran balik telah disiapkan pada panel di bawah. Silakan tinjau lalu klik **Setujui** atau **Tolak**."
        else:
            if "id" not in po_data and po_data.get("purchase_orders"):
                po_id_target = po_data["purchase_orders"][0]["id"]
                po_data = _run_logged_tool(db, user, conv.id, user_msg.id, step, "Memuat rincian PO terpilih", "get_purchase_orders", {"po_id": po_id_target}, logs_out)
                step += 1

            proj_id_for_po = po_data.get("project_id") or (active_project.id if active_project else None)
            proj_data = _run_logged_tool(db, user, conv.id, user_msg.id, step, "Mengambil catatan proyek budidaya", "get_cultivation_project", {"project_id": proj_id_for_po} if proj_id_for_po else {}, logs_out)
            step += 1
            cost_data = _run_logged_tool(db, user, conv.id, user_msg.id, step, "Mengambil biaya operasional aktual", "get_operational_costs", {"project_id": proj_id_for_po} if proj_id_for_po else {}, logs_out)
            step += 1
            mkt_data = _run_logged_tool(db, user, conv.id, user_msg.id, step, "Membandingkan dengan harga pasar", "compare_market_prices", {"offered_price_per_kg": po_data["offered_price_per_kg"], "commodity": po_data["commodity"]}, logs_out)
            step += 1

            qty = float(po_data["quantity_kg"])
            offered = float(po_data["offered_price_per_kg"])
            total_costs = float(cost_data.get("total_costs", 0.0))
            profit_data = _run_logged_tool(
                db, user, conv.id, user_msg.id, step,
                "Menghitung pendapatan, laba bersih & margin",
                "calculate_net_profit",
                {"total_costs": total_costs, "quantity_kg": qty, "price_per_kg": offered},
                logs_out,
            )
            step += 1
            bep_data = _run_logged_tool(
                db, user, conv.id, user_msg.id, step,
                "Menghitung harga impas (break-even)",
                "calculate_break_even_price",
                {"project_id": proj_id_for_po, "expected_yield_kg": qty},
                logs_out,
            )
            step += 1

            tool_bag.update({"project": proj_data, "costs": cost_data, "market": mkt_data, "profit": profit_data, "bep": bep_data})

            cost_per_kg = float(bep_data.get("break_even_price_per_kg", 0.0))
            profit_per_kg = round(offered - cost_per_kg, 2)
            net_profit = float(profit_data.get("net_profit", 0.0))
            margin_pct = float(profit_data.get("profit_margin_pct", 0.0))
            market_avg = float(mkt_data.get("market_average_price_per_kg", offered))
            po_status = po_data.get("status", "OFFERED")
            po_number = po_data.get("po_number")

            # Prepare Human-in-the-Loop approval gate if PO is actionable
            msg_lower = message.lower()
            counter_price = _extract_counteroffer_price(message)
            risks = [
                "Perhitungan belum memperhitungkan biaya tak terduga (susut panen atau cuaca ekstrem).",
            ]
            if mkt_data.get("assessment") == "DI_BAWAH_PASAR":
                risks.append(
                    f"Harga penawaran {format_rupiah(offered)}/kg berada {abs(mkt_data.get('difference_pct', 0)):.1f}% di bawah rata-rata pasar ({format_rupiah(market_avg)}/kg)."
                )
            if total_costs <= 0:
                risks.append("Belum ada catatan biaya operasional untuk proyek ini — tambahkan biaya agar analisis lebih akurat.")

            if po_status in {"OFFERED", "NEGOTIATING", "ACCEPTED", "IN_CULTIVATION", "READY_FOR_HARVEST"} and user.role == "FARMER":
                if any(k in msg_lower for k in ["batal", "cancel"]):
                    action_type = "cancel_purchase_order"
                    payload = {"po_number": po_number, "reason": "Pembatalan PO diajukan karena pertimbangan risiko produksi / kesepakatan ulang."}
                    reason_sum = f"Menyiapkan pembatalan {po_number} untuk ditinjau & disetujui manusia sebelum notifikasi dikirim ke pembeli."
                elif "tolak" in msg_lower:
                    action_type = "reject_purchase_order"
                    payload = {"po_number": po_number, "reason": "Penawaran belum memenuhi target keuntungan petani."}
                    reason_sum = f"Menyiapkan penolakan untuk {po_number} karena keputusan bisnis pengguna."
                elif counter_price or any(k in msg_lower for k in ["nego", "counteroffer", "tawar"]):
                    target_price = counter_price or max(offered + 1000, market_avg)
                    action_type = "prepare_counteroffer"
                    payload = {
                        "po_number": po_number,
                        "proposed_price_per_kg": round(target_price, 0),
                        "proposed_quantity_kg": qty,
                        "message": f"Kami mengajukan harga {format_rupiah(target_price)}/kg berdasarkan biaya produksi dan referensi pasar terbaru.",
                    }
                    reason_sum = f"Menyiapkan penawaran balik (counteroffer) {format_rupiah(target_price)}/kg untuk {po_number}."
                else:
                    action_type = "accept_purchase_order"
                    payload = {
                        "po_number": po_number,
                        "project_id": proj_id_for_po,
                        "agreed_price_per_kg": offered,
                    }
                    reason_sum = (
                        f"Penawaran {po_number} berpotensi memberikan estimasi keuntungan bersih {format_rupiah(net_profit)} "
                        f"(margin {margin_pct:.1f}%). Persetujuan Anda diperlukan sebelum sistem menerbitkan kontrak transaksi."
                    )

                approval = create_approval_request(
                    db,
                    conversation_id=conv.id,
                    user=user,
                    action_type=action_type,
                    target_entity_type="purchase_order",
                    target_entity_id=po_data["id"],
                    proposed_payload=payload,
                    reasoning_summary=reason_sum,
                    supporting_data={
                        "po_number": po_number,
                        "offered_price_per_kg": offered,
                        "cost_per_kg": cost_per_kg,
                        "market_average_price_per_kg": market_avg,
                        "data_type": mkt_data.get("data_type", "SAMPLE"),
                    },
                    financial_impact={
                        "quantity_kg": qty,
                        "gross_revenue": profit_data.get("gross_revenue", 0),
                        "total_costs": total_costs,
                        "net_profit": net_profit,
                        "profit_margin_pct": margin_pct,
                    },
                    potential_risks=risks,
                )
                created_approval = {
                    "id": approval.id,
                    "action_type": approval.action_type,
                    "target_entity_type": approval.target_entity_type,
                    "target_entity_id": approval.target_entity_id,
                    "proposed_payload": approval.proposed_payload,
                    "reasoning_summary": approval.reasoning_summary,
                    "supporting_data": approval.supporting_data,
                    "financial_impact": approval.financial_impact,
                    "potential_risks": approval.potential_risks,
                    "status": approval.status,
                }
                _log_step(
                    step,
                    "Menunggu persetujuan manusia (Human-in-the-Loop)",
                    status_val="AWAITING_APPROVAL",
                    tool_name=action_type,
                    output={"approval_id": approval.id, "action_type": action_type},
                )

            structured_card = {
                "type": "po_analysis",
                "title": f"Analisis Purchase Order — {po_number}",
                "po_number": po_number,
                "metrics": [
                    {"label": "Harga Ditawarkan", "value": f"{format_rupiah(offered)}/kg"},
                    {"label": "Estimasi Biaya Produksi", "value": f"{format_rupiah(cost_per_kg)}/kg"},
                    {"label": "Keuntungan per kg", "value": format_rupiah(profit_per_kg)},
                    {"label": f"Estimasi Total ({qty:.0f} kg)", "value": format_rupiah(net_profit)},
                    {"label": "Margin Keuntungan", "value": f"{margin_pct:.1f}%"},
                    {"label": "Rata-rata Harga Pasar", "value": f"{format_rupiah(market_avg)}/kg ({mkt_data.get('data_type', 'SAMPLE')})"},
                ],
                "recommendation": (
                    f"Penawaran {po_number} berpotensi menguntungkan dengan estimasi laba bersih {format_rupiah(net_profit)}."
                    if net_profit > 0
                    else f"Penawaran {po_number} berada di bawah biaya produksi — pertimbangkan negosiasi harga minimal di atas {format_rupiah(cost_per_kg)}/kg."
                ),
                "risks": risks,
                "assumptions": [
                    f"Biaya operasional dihitung dari catatan database sebesar {format_rupiah(total_costs)}.",
                    f"Sumber harga pasar: {mkt_data.get('source', 'Data Contoh')}.",
                ],
            }

            reply_text = (
                f"**Analisis Purchase Order {po_number}**\n\n"
                f"- Harga yang ditawarkan: **{format_rupiah(offered)}/kg** ({qty:.0f} kg)\n"
                f"- Estimasi biaya produksi (BEP): **{format_rupiah(cost_per_kg)}/kg**\n"
                f"- Estimasi keuntungan kotor per kg: **{format_rupiah(profit_per_kg)}**\n"
                f"- Estimasi total keuntungan bersih: **{format_rupiah(net_profit)}** (margin **{margin_pct:.1f}%**)\n"
                f"- Rata-rata harga pasar ({mkt_data.get('data_type', 'SAMPLE')}): **{format_rupiah(market_avg)}/kg**\n\n"
                f"{structured_card['recommendation']}"
            )
            if created_approval:
                reply_text += "\n\nPermintaan persetujuan telah disiapkan pada panel di bawah. Silakan tinjau lalu klik **Setujui** atau **Tolak**."

    elif intent == "COMPARE_PROJECTS":
        proj_list = _run_logged_tool(db, user, conv.id, user_msg.id, step, "Mengambil seluruh proyek budidaya", "get_cultivation_project", {}, logs_out)
        step += 1
        comparisons = []
        for p in proj_list.get("projects", []):
            fin = _run_logged_tool(db, user, conv.id, user_msg.id, step, f"Menghitung proyeksi {p['name']}", "generate_financial_projection", {"project_id": p["id"]}, logs_out)
            step += 1
            comparisons.append(fin)
        comparisons.sort(key=lambda x: x.get("net_profit", 0), reverse=True)
        tool_bag["comparisons"] = comparisons
        structured_card = {
            "type": "comparison",
            "title": "Perbandingan Estimasi Keuntungan Proyek",
            "metrics": [
                {"label": c["project_name"], "value": f"{format_rupiah(c['net_profit'])} ({c['profit_margin_pct']:.1f}%)"}
                for c in comparisons
            ],
            "recommendation": (
                f"Proyek dengan proyeksi laba tertinggi adalah **{comparisons[0]['project_name']}** ({format_rupiah(comparisons[0]['net_profit'])})."
                if comparisons else "Belum ada proyek yang dapat dibandingkan."
            ),
            "risks": ["Perbandingan menggabungkan proyek aktif (estimasi) dan proyek selesai (aktual)."],
            "assumptions": ["Angka diambil langsung dari database biaya dan target/realisasi panen."],
        }
        lines = [
            f"- **{c['project_name']}**: Biaya {format_rupiah(c['total_costs'])} → Laba **{format_rupiah(c['net_profit'])}** (margin {c['profit_margin_pct']:.1f}%)"
            for c in comparisons
        ]
        reply_text = "**Perbandingan Keuntungan Seluruh Proyek Anda**\n\n" + ("\n".join(lines) if lines else "Belum ada data proyek.")

    elif intent == "SCHEDULE_AND_DELAY":
        delay_days = 7
        m_days = re.search(r"(\d+)\s*hari", message.lower())
        if m_days:
            delay_days = int(m_days.group(1))
        est = _run_logged_tool(
            db, user, conv.id, user_msg.id, step,
            "Menghitung jadwal panen & dampak terhadap PO",
            "estimate_harvest_period",
            {"project_id": active_project.id if active_project else None, "delay_days": delay_days},
            logs_out,
        )
        step += 1
        tool_bag["schedule"] = est
        impacts = est.get("po_impacts", [])
        structured_card = {
            "type": "schedule",
            "title": f"Analisis Jadwal & Dampak Keterlambatan ({delay_days} Hari)",
            "metrics": [
                {"label": "Proyek", "value": est.get("project_name", "-")},
                {"label": "Estimasi Panen Awal", "value": est.get("original_estimated_harvest_date") or "-"},
                {"label": f"Jika Mundur {delay_days} Hari", "value": est.get("adjusted_estimated_harvest_date") or "-"},
            ],
            "recommendation": "Komunikasikan segera perubahan jadwal panen kepada pembeli jika selisih hari pengiriman kurang dari 3 hari.",
            "risks": [f"{i['po_number']}: sisa waktu {i['buffer_days']} hari (Risiko {i['risk']})" for i in impacts] or ["Belum ada PO aktif tertaut pada proyek ini."],
            "assumptions": ["Simulasi berdasarkan tanggal estimasi panen tersimpan."],
        }
        reply_text = (
            f"**Dampak Jadwal Panen — {est.get('project_name', '-')}**\n\n"
            f"- Estimasi panen awal: **{est.get('original_estimated_harvest_date', '-')}**\n"
            f"- Jika terlambat **{delay_days} hari**: **{est.get('adjusted_estimated_harvest_date', '-')}**\n\n"
            + ("**Dampak ke PO:**\n" + "\n".join(f"- {i['po_number']}: selisih {i['buffer_days']} hari (Risiko **{i['risk']}**)" for i in impacts) if impacts else "Belum ada PO terkait yang terdampak.")
        )

    elif intent == "MONITORING_ANALYSIS":
        mon = _run_logged_tool(
            db, user, conv.id, user_msg.id, step,
            "Mengambil riwayat monitoring tanaman terbaru",
            "get_monitoring_history",
            {"project_id": active_project.id if active_project else None},
            logs_out,
        )
        step += 1
        est = _run_logged_tool(
            db, user, conv.id, user_msg.id, step,
            "Mengecek estimasi panen terkini",
            "estimate_harvest_period",
            {"project_id": active_project.id if active_project else None},
            logs_out,
        )
        step += 1
        tool_bag.update({"monitoring": mon, "schedule": est})
        records = mon.get("records", [])
        latest = records[0] if records else None
        structured_card = {
            "type": "monitoring",
            "title": f"Analisis Monitoring — {mon.get('project_name', '-')}",
            "metrics": [
                {"label": "Total Catatan", "value": str(mon.get("count", 0))},
                {"label": "Kondisi Terbaru", "value": latest["plant_condition"] if latest else "-"},
                {"label": "Kelembapan", "value": f"{latest['humidity_pct']}%" if latest and latest.get("humidity_pct") is not None else "-"},
                {"label": "Dampak Estimasi Panen", "value": f"{latest['yield_impact_pct']}%" if latest else "0%"},
            ],
            "recommendation": latest["recommended_action"] if latest else "Tambahkan catatan monitoring berkala untuk memulai analisis.",
            "risks": [latest["pest_or_disease"]] if latest and latest.get("pest_or_disease") else ["Tidak ada indikasi risiko mendesak tercatat."],
            "assumptions": ["Informasi ini bersifat panduan awal berdasarkan catatan petani, bukan diagnosis laboratorium resmi."],
        }
        reply_text = (
            f"**Ringkasan Monitoring — {mon.get('project_name', '-')}**\n\n"
            + (
                f"- Tanggal terbaru: **{latest['recorded_date']}** (Fase: {latest['growth_stage']})\n"
                f"- Status: **{latest['plant_condition']}**\n"
                f"- Observasi: {latest.get('pest_or_disease') or latest.get('notes') or '-'}\n"
                f"- Saran awal: {latest.get('recommended_action')}\n\n"
                f"*Catatan: ini bukan diagnosis penyakit terkonfirmasi.*"
                if latest else "Belum ada catatan monitoring pada proyek ini."
            )
        )

    elif intent == "FINANCIAL_REPORT":
        rep = _run_logged_tool(
            db, user, conv.id, user_msg.id, step,
            "Menyusun & menyimpan snapshot laporan keuangan",
            "generate_financial_report",
            {"project_id": active_project.id if active_project else None},
            logs_out,
        )
        step += 1
        tool_bag["report"] = rep
        structured_card = {
            "type": "financial_report",
            "title": f"Laporan Keuangan Tersimpan — {rep.get('project_name', '-')}",
            "metrics": [
                {"label": "Total Biaya", "value": format_rupiah(rep.get("total_costs", 0))},
                {"label": "Estimasi Pendapatan", "value": format_rupiah(rep.get("gross_revenue", 0))},
                {"label": "Estimasi Laba Bersih", "value": format_rupiah(rep.get("net_profit", 0))},
                {"label": "Harga Impas (BEP)", "value": f"{format_rupiah(rep.get('break_even_price', 0))}/kg"},
            ],
            "recommendation": "Anda dapat mengunduh laporan lengkap dalam format CSV melalui halaman Laporan.",
            "risks": [],
            "assumptions": ["Snapshot laporan telah disimpan ke tabel financial_reports."],
        }
        reply_text = (
            f"**Snapshot Laporan Keuangan Berhasil Dibuat**\n\n"
            f"- Proyek: **{rep.get('project_name', '-')}**\n"
            f"- Total biaya: **{format_rupiah(rep.get('total_costs', 0))}**\n"
            f"- Estimasi pendapatan: **{format_rupiah(rep.get('gross_revenue', 0))}**\n"
            f"- Estimasi laba bersih: **{format_rupiah(rep.get('net_profit', 0))}** (margin **{rep.get('profit_margin_pct', 0):.1f}%**)\n"
            f"- Break-even price: **{format_rupiah(rep.get('break_even_price', 0))}/kg**"
        )

    elif intent == "GENERAL_AGRICULTURE":
        commodity = (
            mentioned_commodities[0]
            if mentioned_commodities
            else (active_project.commodity if active_project else "bahan pangan")
        )
        market = _run_logged_tool(
            db, user, conv.id, user_msg.id, step,
            "Mencocokkan referensi harga pasar internal",
            "get_market_prices",
            {"commodity": commodity},
            logs_out,
        )
        step += 1
        weather = _run_logged_tool(
            db, user, conv.id, user_msg.id, step,
            "Mengambil konteks cuaca BMKG",
            "get_weather_context",
            {"project_id": active_project.id if active_project else None},
            logs_out,
        )
        step += 1
        news = _run_logged_tool(
            db, user, conv.id, user_msg.id, step,
            "Mencari berita pertanian dan pangan terkini",
            "search_agriculture_news",
            {"query": message, "commodity": commodity},
            logs_out,
        )
        step += 1
        tool_bag.update({"market": market, "weather": weather, "external_news": news})

        market_avg = float(market.get("average_price_per_kg", 0) or 0)
        market_records = market.get("records", [])
        market_label = (
            f"{format_rupiah(market_avg)}/kg"
            if market_avg > 0
            else "Belum ada referensi harga terdaftar"
        )
        market_label_with_status = (
            f"{market_label} ({market.get('data_type', 'SAMPLE')})"
            if market_avg > 0
            else market_label
        )
        news_articles = news.get("articles", [])

        structured_card = {
            "type": "agriculture_advisory",
            "title": f"Informasi Pertanian — {commodity}",
            "metrics": [
                {"label": "Referensi Harga Pasar", "value": market_label_with_status},
                {"label": "Cuaca Lokasi", "value": weather.get("condition", "-")},
                {"label": "Suhu", "value": f"{weather.get('temperature_c', '-')}°C"},
                {"label": "Risiko Hujan", "value": weather.get("rainfall_risk", "-")},
            ],
            "recommendation": weather.get("advisory", "Pantau kondisi tanaman dan cuaca secara berkala."),
            "risks": (
                ["Sumber berita eksternal sementara tidak tersedia."]
                if news.get("data_type") == "UNAVAILABLE"
                else ["Berita eksternal harus dikonfirmasi ke sumber resmi sebelum keputusan pembelian atau penjualan."]
            ),
            "assumptions": [
                f"Referensi pasar: {market.get('source', 'Tidak tersedia')} ({market.get('data_type', 'SAMPLE')}).",
                f"Cuaca: {weather.get('source', 'Tidak tersedia')} ({weather.get('data_type', 'SAMPLE')}).",
                f"Berita: {news.get('source', 'Tidak tersedia')} ({news.get('data_type', 'UNAVAILABLE')}).",
            ],
            "external_news": news_articles[:3],
        }
        reply_text = (
            f"**Asisten Pertanian — {commodity}**\n\n"
            f"- Referensi harga pasar internal: **{market_label}**\n"
            f"- Sumber referensi: {market.get('source', 'Belum tersedia')} ({market.get('data_type', 'SAMPLE')})\n"
            f"- Cuaca di lokasi: **{weather.get('condition', '-')}**, suhu **{weather.get('temperature_c', '-')}°C**, kelembapan **{weather.get('humidity_pct', '-')}%**\n"
            f"- Saran: {weather.get('advisory', '-')}\n"
        )
        if news_articles:
            reply_text += f"\n**Berita terkini:** {len(news_articles)} pembaruan terkait tersedia.\nSumber: Google News"
        elif news.get("error"):
            reply_text += f"\n**Berita eksternal:** {news['error']}"

    else:  # PROFIT_ANALYSIS
        fin = _run_logged_tool(
            db, user, conv.id, user_msg.id, step,
            "Menghitung proyeksi finansial proyek aktif",
            "generate_financial_projection",
            {"project_id": active_project.id if active_project else None},
            logs_out,
        )
        step += 1
        mkt = _run_logged_tool(
            db, user, conv.id, user_msg.id, step,
            "Mengambil referensi harga pasar",
            "get_market_prices",
            {"commodity": fin.get("commodity", "Cabai Merah Keriting")},
            logs_out,
        )
        step += 1
        tool_bag.update({"finance": fin, "market": mkt})
        structured_card = {
            "type": "profit_analysis",
            "title": f"Analisis Keuntungan — {fin.get('project_name', '-')}",
            "metrics": [
                {"label": "Total Biaya Operasional", "value": format_rupiah(fin.get("total_costs", 0))},
                {"label": "Estimasi Hasil Panen", "value": f"{fin.get('expected_yield_kg', 0):.0f} kg"},
                {"label": "Harga Impas (BEP)", "value": f"{format_rupiah(fin.get('break_even_price', 0))}/kg"},
                {"label": "Estimasi Pendapatan", "value": format_rupiah(fin.get("gross_revenue", 0))},
                {"label": "Estimasi Laba Bersih", "value": format_rupiah(fin.get("net_profit", 0))},
                {"label": "Margin Keuntungan", "value": f"{fin.get('profit_margin_pct', 0):.1f}%"},
            ],
            "recommendation": (
                f"Rata-rata harga pasar saat ini sekitar {format_rupiah(mkt.get('average_price_per_kg', 0))}/kg ({mkt.get('data_type', 'SAMPLE')}). "
                f"Pastikan harga jual kesepakatan PO selalu di atas {format_rupiah(fin.get('break_even_price', 0))}/kg."
            ),
            "risks": ["Perhitungan berdasarkan biaya yang sudah tercatat; perbarui biaya panen/transportasi bila ada tambahan."],
            "assumptions": [f"Sumber harga pasar: {mkt.get('source', 'Data Contoh')}"],
        }
        reply_text = (
            f"**Analisis Keuntungan — {fin.get('project_name', '-')}**\n\n"
            f"- Total biaya operasional: **{format_rupiah(fin.get('total_costs', 0))}**\n"
            f"- Estimasi hasil panen: **{fin.get('expected_yield_kg', 0):.0f} kg**\n"
            f"- Harga impas (Break-even): **{format_rupiah(fin.get('break_even_price', 0))}/kg**\n"
            f"- Estimasi pendapatan: **{format_rupiah(fin.get('gross_revenue', 0))}**\n"
            f"- Estimasi keuntungan bersih: **{format_rupiah(fin.get('net_profit', 0))}** (margin **{fin.get('profit_margin_pct', 0):.1f}%**)\n\n"
            f"{structured_card['recommendation']}"
        )

    # Optional Gemini polish (real tool numbers stay preserved in structured_card)
    gemini_text, gemini_model_used, gemini_error = (
        _try_gemini_synthesis(message, tool_bag, user_role=user.role)
        if intent != "NO_MATCHING_PROJECT"
        else (None, None, None)
    )
    if gemini_text:
        reply_text = gemini_text
        engine_used = "gemini"
        structured_card["gemini_model"] = gemini_model_used
        _log_step(
            step,
            f"Menyusun analisis dengan Gemini API ({gemini_model_used})",
            status_val="COMPLETED",
            tool_name="gemini_synthesis",
            output={"model": gemini_model_used},
        )
    else:
        engine_used = "deterministic_local"
        if gemini_error:
            _log_step(
                step,
                "Fallback ke Orkestrator Deterministik Lokal (Gemini API gagal)",
                status_val="FAILED",
                tool_name="gemini_synthesis",
                output={"error": gemini_error},
            )

    structured_card["engine_mode"] = engine_used

    assistant_msg = AgentMessage(
        conversation_id=conv.id,
        role="ASSISTANT",
        content=reply_text,
        structured_data=structured_card,
    )
    db.add(assistant_msg)
    db.commit()

    return {
        "conversation_id": conv.id,
        "engine_mode": engine_used,
        "user_message": {"id": user_msg.id, "role": "USER", "content": message, "created_at": user_msg.created_at.isoformat()},
        "assistant_message": {
            "id": assistant_msg.id,
            "role": "ASSISTANT",
            "content": assistant_msg.content,
            "structured_data": structured_card,
            "created_at": assistant_msg.created_at.isoformat(),
        },
        "execution_logs": logs_out,
        "approval_request": created_approval,
        "available_tools_count": len(list_tool_schemas()),
    }
