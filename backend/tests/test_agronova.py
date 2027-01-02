"""Automated backend QA tests for PANGANKU."""
import os
from datetime import date, datetime, timedelta, timezone
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile
os.environ["DATABASE_URL"] = "sqlite:///./test_panganku.db"
os.environ["SEED_DEMO_ON_STARTUP"] = "true"

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api.v1.harvest import _datetime_utc_iso, _estimate_route
from app.core.database import SessionLocal
from app.integrations import market_prices
from app.models.entities import Farm, MarketPriceRecord
from app.services.finance_service import compute_financial_metrics
from app.utils.formatters import utc_now


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        c.post("/api/v1/demo/reset")
        yield c


def _login_demo(client: TestClient, role: str) -> str:
    res = client.post("/api/v1/auth/demo-login", json={"role": role})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_health_endpoint(client: TestClient):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "healthy"
    assert body["database_connected"] is True


def test_financial_calculation_accuracy():
    m = compute_financial_metrics(
        total_costs=10_500_000,
        expected_yield_kg=500,
        selling_price_per_kg=25_000,
    )
    assert m["cost_per_kg"] == 21_000.0
    assert m["break_even_price"] == 21_000.0
    assert m["profit_per_kg"] == 4_000.0
    assert m["gross_revenue"] == 12_500_000.0
    assert m["net_profit"] == 2_000_000.0
    assert m["profit_margin_pct"] == 16.0
    assert m["profitability_status"] == "PROFITABLE"


def test_delivery_eta_is_utc_and_sqlite_timestamps_are_normalized():
    dispatch_date = datetime.now(timezone.utc).date() + timedelta(days=1)
    distance_km, arrival = _estimate_route(-6.2, 106.8, -6.3, 106.9, dispatch_date)

    assert distance_km > 0
    assert arrival.tzinfo == timezone.utc
    assert _datetime_utc_iso(datetime(2026, 1, 1, 8, 0)).endswith("+00:00")


def test_auth_protection(client: TestClient):
    res = client.get("/api/v1/dashboard/summary")
    assert res.status_code == 401


def test_farmer_full_ai_agent_and_hitl_approval_flow(client: TestClient):
    token = _login_demo(client, "FARMER")
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Dashboard returns real persisted data
    dash = client.get("/api/v1/dashboard/summary", headers=headers)
    assert dash.status_code == 200
    assert dash.json()["kpis"]["active_projects_count"] >= 2

    # 2. Ask AI Agent to analyze flagship PO-2026-004
    chat_res = client.post(
        "/api/v1/agent/chat",
        headers=headers,
        json={"message": "Apakah harga PO-2026-004 menguntungkan dan sebaiknya saya terima?"},
    )
    assert chat_res.status_code == 200, chat_res.text
    chat_data = chat_res.json()
    assert len(chat_data["execution_logs"]) >= 5
    assert chat_data["approval_request"] is not None
    approval_id = chat_data["approval_request"]["id"]

    # 3. Verify PO is NOT auto-accepted before human approval
    pos = client.get("/api/v1/purchase-orders", headers=headers).json()
    po_004 = next(p for p in pos if p["po_number"] == "PO-2026-004")
    assert po_004["status"] == "OFFERED"

    # 4. Human approves via server-side gate
    decide = client.post(
        f"/api/v1/agent/approvals/{approval_id}/decide",
        headers=headers,
        json={"decision": "APPROVE", "decision_note": "Margin 16% sesuai target."},
    )
    assert decide.status_code == 200, decide.text
    dec_body = decide.json()
    assert dec_body["status"] == "EXECUTED"
    assert dec_body["verification_result"]["verified"] is True

    # 5. Duplicate approval MUST be rejected (409)
    dup = client.post(
        f"/api/v1/agent/approvals/{approval_id}/decide",
        headers=headers,
        json={"decision": "APPROVE"},
    )
    assert dup.status_code == 409

    # 6. Verify DB state updated
    pos_after = client.get("/api/v1/purchase-orders", headers=headers).json()
    po_004_after = next(p for p in pos_after if p["po_number"] == "PO-2026-004")
    assert po_004_after["status"] == "ACCEPTED"


def test_role_authorization_blocks_buyer_from_creating_farm(client: TestClient):
    buyer_token = _login_demo(client, "BUYER")
    res = client.post(
        "/api/v1/farms",
        headers={"Authorization": f"Bearer {buyer_token}"},
        json={"name": "Invalid", "location_label": "Jakarta", "area_hectares": 1.0},
    )
    assert res.status_code == 403


def test_periodic_market_monitor_recalculates_project_and_notifies_farmer(client: TestClient):
    token = _login_demo(client, "FARMER")
    headers = {"Authorization": f"Bearer {token}"}
    projects = client.get("/api/v1/cultivation/projects?status=ALL", headers=headers).json()
    project = next(p for p in projects if p["status"] != "COMPLETED")

    change = {
        "record_id": "test-live-price-change",
        "commodity": project["commodity"],
        "location": "Pasar Uji",
        "old_price_per_kg": 10_000,
        "new_price_per_kg": 11_000,
        "change_pct": 10.0,
        "source": "Test feed",
    }
    with patch("app.api.v1.market.settings.MARKET_PRICE_API_URL", "https://market.example/prices"), patch(
        "app.api.v1.market.refresh_live_market_prices", return_value=[change]
    ):
        checked = client.post("/api/v1/market/monitor", headers=headers)

    assert checked.status_code == 200, checked.text
    assert checked.json()["changed_prices"] == 1
    notifications = client.get("/api/v1/notifications", headers=headers).json()
    alert = next(n for n in notifications if n["category"] == "MARKET_PRICE")
    assert "Risiko gagal panen" in alert["message"]
    assert "laba bersih dihitung ulang" in alert["message"]
    assert "Pengecekan ulang" in alert["message"]


def test_commodity_catalog_includes_common_rice_and_vegetables(client: TestClient):
    names = {item["name"] for item in client.get("/api/v1/cultivation/commodities").json()}
    assert {"Padi (Inpari 32)", "Kangkung", "Wortel", "Pakcoy", "Brokoli"}.issubset(names)


def test_live_market_feed_records_changes_only_when_price_changes():
    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return [{"commodity": "Komoditas Uji", "location": "Pasar Uji", "price_per_kg": 12_000}]

    class FakeClient:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return None

        def get(self, _url):
            return FakeResponse()

    with SessionLocal() as db:
        db.query(MarketPriceRecord).filter(MarketPriceRecord.commodity == "Komoditas Uji").delete()
        db.add(
            MarketPriceRecord(
                commodity="Komoditas Uji",
                location="Pasar Uji",
                price_per_kg=10_000,
                source="Test feed",
                data_type="LIVE",
                recorded_at=utc_now() - timedelta(minutes=1),
            )
        )
        db.commit()

        with patch.object(market_prices.settings, "MARKET_PRICE_API_URL", "https://market.example/prices"), patch(
            "app.integrations.market_prices.httpx.Client", return_value=FakeClient()
        ):
            changes = market_prices.refresh_live_market_prices(db)
            unchanged = market_prices.refresh_live_market_prices(db)

        assert changes[0]["change_pct"] == 20.0
        assert changes[0]["new_price_per_kg"] == 12_000
        assert unchanged == []
        db.query(MarketPriceRecord).filter(MarketPriceRecord.commodity == "Komoditas Uji").delete()
        db.commit()


def test_buyer_cannot_overwrite_delivery_gps(client: TestClient):
    token = _login_demo(client, "BUYER")
    headers = {"Authorization": f"Bearer {token}"}
    deliveries = client.get("/api/v1/harvest/deliveries", headers=headers).json()
    delivery = deliveries[0]

    res = client.post(
        f"/api/v1/harvest/deliveries/{delivery['id']}/tracking",
        headers=headers,
        json={"current_lat": -6.2, "current_lng": 106.8},
    )
    assert res.status_code == 403


def test_device_weather_uses_temporary_coordinates_without_moving_farms(client: TestClient):
    token = _login_demo(client, "FARMER")
    headers = {"Authorization": f"Bearer {token}"}
    with SessionLocal() as db:
        original_coordinates = {
            farm.id: (farm.latitude, farm.longitude)
            for farm in db.query(Farm).all()
        }

    weather_data = {
        "location": "Titik BMKG terdekat",
        "latitude": -6.2,
        "longitude": 106.8,
        "data_type": "LIVE",
    }
    with patch(
        "app.api.v1.dashboard.fetch_weather_for_location",
        return_value=weather_data,
    ) as fetch_weather:
        response = client.get(
            "/api/v1/farms/weather?lat=-6.2&lon=106.8",
            headers=headers,
        )
        legacy_response = client.post(
            "/api/v1/farms/gps",
            headers=headers,
            json={"latitude": -6.2, "longitude": 106.8},
        )

    assert response.status_code == 200, response.text
    assert response.json()["weather"] == weather_data
    assert legacy_response.status_code == 200, legacy_response.text
    assert legacy_response.json()["location_saved"] is False
    assert fetch_weather.call_count == 2
    with SessionLocal() as db:
        assert {
            farm.id: (farm.latitude, farm.longitude)
            for farm in db.query(Farm).all()
        } == original_coordinates


def test_cultivation_schedule_requires_previous_stage_and_resets_later_stages(client: TestClient):
    token = _login_demo(client, "FARMER")
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post(
        "/api/v1/cultivation/projects",
        headers=headers,
        json={
            "name": "Uji Tahapan Berurutan",
            "commodity": "Wortel",
            "area_hectares": 0.2,
            "planting_date": (date.today() + timedelta(days=28)).isoformat(),
            "estimated_yield_kg": 500,
            "target_price_per_kg": 15000,
        },
    )
    assert created.status_code == 201, created.text
    detail = client.get(f"/api/v1/cultivation/projects/{created.json()['id']}", headers=headers).json()
    first, second = detail["schedules"][:2]

    assert client.patch(
        f"/api/v1/cultivation/schedules/{second['id']}",
        headers=headers,
        json={"status": "IN_PROGRESS"},
    ).status_code == 409
    assert client.patch(
        f"/api/v1/cultivation/schedules/{first['id']}",
        headers=headers,
        json={"status": "COMPLETED"},
    ).status_code == 409

    assert client.patch(
        f"/api/v1/cultivation/schedules/{first['id']}",
        headers=headers,
        json={"status": "IN_PROGRESS"},
    ).status_code == 200
    assert client.patch(
        f"/api/v1/cultivation/schedules/{first['id']}",
        headers=headers,
        json={"status": "COMPLETED"},
    ).status_code == 200
    assert client.patch(
        f"/api/v1/cultivation/schedules/{second['id']}",
        headers=headers,
        json={"status": "IN_PROGRESS"},
    ).status_code == 200
    client.patch(
        f"/api/v1/cultivation/schedules/{first['id']}",
        headers=headers,
        json={"status": "PENDING"},
    )
    refreshed = client.get(f"/api/v1/cultivation/projects/{created.json()['id']}", headers=headers).json()
    assert [stage["status"] for stage in refreshed["schedules"][:2]] == ["PENDING", "PENDING"]


def test_monitoring_resolution_is_sequential_and_recalculates_profit(client: TestClient):
    token = _login_demo(client, "FARMER")
    headers = {"Authorization": f"Bearer {token}"}
    project = next(
        p for p in client.get("/api/v1/cultivation/projects?status=ALL", headers=headers).json()
        if p["status"] != "COMPLETED"
    )
    before = client.get(f"/api/v1/finances/projection/{project['id']}", headers=headers).json()
    monitoring = client.post(
        f"/api/v1/cultivation/projects/{project['id']}/monitoring",
        headers=headers,
        json={
            "recorded_date": date.today().isoformat(),
            "growth_stage": "Vegetatif",
            "plant_condition": "POTENTIAL_RISK",
            "pest_or_disease": "Indikasi ulat daun",
            "yield_impact_pct": -20,
        },
    )
    assert monitoring.status_code == 201, monitoring.text
    record_id = monitoring.json()["id"]
    at_risk = client.get(f"/api/v1/finances/projection/{project['id']}", headers=headers).json()
    assert at_risk["expected_yield_kg"] < before["expected_yield_kg"]
    assert at_risk["net_profit"] < before["net_profit"]

    url = f"/api/v1/cultivation/monitoring/{record_id}/resolution"
    assert client.post(url, headers=headers, json={"completed_stage": "TREATMENT", "notes": "Cek"}).status_code == 409
    for stage in ["CHECK", "TREATMENT", "RECHECK"]:
        response = client.post(url, headers=headers, json={"completed_stage": stage, "notes": f"{stage} selesai"})
        assert response.status_code == 200, response.text
    restored = client.get(f"/api/v1/finances/projection/{project['id']}", headers=headers).json()
    assert restored["expected_yield_kg"] == before["expected_yield_kg"]
    assert restored["net_profit"] == before["net_profit"]


def test_buyer_cannot_accept_purchase_order_but_can_submit_date_counteroffer_and_export(client: TestClient):
    token = _login_demo(client, "BUYER")
    headers = {"Authorization": f"Bearer {token}"}
    target_date = (date.today() + timedelta(days=5)).isoformat()
    created = client.post(
        "/api/v1/purchase-orders",
        headers=headers,
        json={
            "commodity": "Kangkung",
            "quantity_kg": 120,
            "offered_price_per_kg": 12000,
            "delivery_location": "Pasar Uji, Bogor",
            "delivery_latitude": -6.59,
            "delivery_longitude": 106.8,
            "expected_delivery_date": target_date,
        },
    )
    assert created.status_code == 201, created.text
    po_id = created.json()["id"]
    assert client.post(f"/api/v1/purchase-orders/{po_id}/accept", headers=headers, json={}).status_code == 403
    assert client.post(f"/api/v1/purchase-orders/{po_id}/reject", headers=headers, json={}).status_code == 403
    assert client.patch(
        f"/api/v1/purchase-orders/{po_id}/status",
        headers=headers,
        json={"status": "ACCEPTED"},
    ).status_code == 403

    negotiated = client.post(
        f"/api/v1/purchase-orders/{po_id}/negotiate",
        headers=headers,
        json={
            "proposed_price_per_kg": 13000,
            "proposed_quantity_kg": 100,
            "proposed_delivery_date": target_date,
            "message": "Tanggal dapat disesuaikan.",
        },
    )
    assert negotiated.status_code == 200, negotiated.text
    analytics = client.get("/api/v1/reports/analytics", headers=headers).json()
    assert analytics["role"] == "BUYER"
    assert analytics["project_performance"] == []
    assert analytics["cost_by_category"] == []
    assert any(order["id"] == po_id for order in analytics["buyer_orders"])
    farmer_headers = {"Authorization": f"Bearer {_login_demo(client, 'FARMER')}"}
    farmer_projects = client.get("/api/v1/cultivation/projects?status=ALL", headers=farmer_headers).json()
    assert farmer_projects
    private_project_id = farmer_projects[0]["id"]
    farmer_pdf = client.get("/api/v1/reports/export/pdf", headers=farmer_headers)
    assert farmer_pdf.status_code == 200
    assert b"LAPORAN KEUANGAN USAHA TANI" in farmer_pdf.content
    assert b"TOTAL BIAYA OPERASIONAL" in farmer_pdf.content
    assert b"PENDAPATAN KOTOR" in farmer_pdf.content
    assert b"KOMPOSISI BIAYA" in farmer_pdf.content
    assert client.get(
        f"/api/v1/finances/projection/{private_project_id}",
        headers=headers,
    ).status_code == 403

    xlsx = client.get("/api/v1/reports/export/xlsx", headers=headers)
    assert xlsx.status_code == 200
    with ZipFile(BytesIO(xlsx.content)) as workbook:
        assert "xl/charts/chart1.xml" in workbook.namelist()
        assert "PO-" in workbook.read("xl/worksheets/sheet1.xml").decode("utf-8")
    pdf = client.get("/api/v1/reports/export/pdf", headers=headers)
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF-1.4")
    assert b"LAPORAN PEMBELIAN" in pdf.content
    assert b"PERBANDINGAN KEUANGAN" in pdf.content
    assert b"STATUS PURCHASE ORDER" in pdf.content
    assert b"TOTAL PURCHASE ORDER" in pdf.content


def test_ai_uses_explicit_commodity_project_instead_of_oldest_project(client: TestClient):
    token = _login_demo(client, "FARMER")
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post(
        "/api/v1/cultivation/projects",
        headers=headers,
        json={
            "name": "Proyek Wortel AI",
            "commodity": "Wortel",
            "area_hectares": 0.3,
            "estimated_yield_kg": 450,
            "target_price_per_kg": 15000,
        },
    )
    assert created.status_code == 201, created.text
    answer = client.post(
        "/api/v1/agent/chat",
        headers=headers,
        json={"message": "Analisis keuntungan proyek wortel saya."},
    )
    assert answer.status_code == 200, answer.text
    finance_step = next(log for log in answer.json()["execution_logs"] if log["tool_name"] == "generate_financial_projection")
    assert finance_step["tool_input"]["project_id"] == created.json()["id"]


def test_general_agriculture_question_uses_market_weather_and_news_tools(client: TestClient):
    token = _login_demo(client, "FARMER")
    headers = {"Authorization": f"Bearer {token}"}

    answer = client.post(
        "/api/v1/agent/chat",
        headers=headers,
        json={"message": "Berapa tren harga cabai hari ini dan bagaimana cuaca serta musiman tanamnya?"},
    )
    assert answer.status_code == 200, answer.text
    data = answer.json()
    tool_names = {log["tool_name"] for log in data["execution_logs"]}
    assert "get_market_prices" in tool_names
    assert "get_weather_context" in tool_names
    assert "search_agriculture_news" in tool_names
    assert data["assistant_message"]["structured_data"]["type"] == "agriculture_advisory"


def test_export_helpers_generate_xlsx_with_chart_and_pdf():
    from app.services.report_export import build_pdf, build_xlsx

    headers = ["Proyek", "Laba (Rp)"]
    rows = [["Padi", 1200000]]
    workbook = build_xlsx(headers, rows, "Laba Bersih", 1)
    with ZipFile(BytesIO(workbook)) as archive:
        assert "xl/charts/chart1.xml" in archive.namelist()
        assert "Laba Bersih" in archive.read("xl/charts/chart1.xml").decode("utf-8")
    pdf = build_pdf(
        headers,
        rows,
        "Laba Bersih",
        1,
        summary=[("Laba Bersih", "Rp 1.200.000")],
        chart_series=[("Laba", (0.24, 0.49, 0.35))],
        chart_data=[("Padi", [1200000])],
        column_widths=[397, 397],
    )
    assert pdf.startswith(b"%PDF-1.4")
    assert b"RINCIAN DATA KEUANGAN" in pdf
    assert b"Rp 1.200.000" in pdf

    many_rows = [[f"Proyek-{index}", index] for index in range(35)]
    multipage_pdf = build_pdf(
        headers,
        many_rows,
        "Laba Bersih",
        1,
        column_widths=[397, 397],
    )
    assert b"/Count 3" in multipage_pdf
    assert b"Proyek-34" in multipage_pdf
