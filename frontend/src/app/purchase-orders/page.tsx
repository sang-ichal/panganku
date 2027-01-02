"use client";

import Link from "next/link";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Bot,
  CheckCircle2,
  ClipboardList,
  Handshake,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Textarea,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/auth-store";
import { formatDateID, formatRupiah, PO_STATUS_STYLES } from "@/lib/utils";

const STATUS_TABS = [
  { key: "ALL", label: "Semua" },
  { key: "OFFERED", label: "Ditawarkan" },
  { key: "NEGOTIATING", label: "Negosiasi" },
  { key: "ACCEPTED", label: "Disepakati" },
  { key: "READY_FOR_HARVEST", label: "Siap Panen" },
  { key: "IN_DELIVERY", label: "Pengiriman" },
  { key: "COMPLETED", label: "Selesai" },
  { key: "REJECTED", label: "Ditolak" },
  { key: "CANCELLED", label: "Dibatalkan" },
];

export default function PurchaseOrdersPage() {
  const user = useAuthStore((s) => s.user);
  const qc = useQueryClient();
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [selectedPoId, setSelectedPoId] = useState<string | null>(null);
  const [openCounter, setOpenCounter] = useState(false);
  const [hitlModal, setHitlModal] = useState<{
    po: any;
    actionType: "accept_purchase_order" | "reject_purchase_order" | "cancel_purchase_order";
    title: string;
    note: string;
  } | null>(null);
  const [counterForm, setCounterForm] = useState({
    proposed_price_per_kg: "",
    proposed_quantity_kg: "",
    proposed_delivery_date: "",
    message: "",
  });

  const { data: pos = [], isLoading } = useQuery<any[]>({
    queryKey: ["purchase-orders", statusFilter],
    queryFn: () => apiRequest(`/purchase-orders?status=${statusFilter}`),
  });

  const { data: poDetail } = useQuery<any>({
    queryKey: ["purchase-order-detail", selectedPoId],
    queryFn: () => apiRequest(`/purchase-orders/${selectedPoId}`),
    enabled: !!selectedPoId,
  });

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ["purchase-orders"] });
    qc.invalidateQueries({ queryKey: ["purchase-order-detail"] });
    qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    qc.invalidateQueries({ queryKey: ["marketplace-offers"] });
  };

  const hitlSubmitMutation = useMutation({
    mutationFn: async ({
      po,
      actionType,
      note,
      decision,
    }: {
      po: any;
      actionType: "accept_purchase_order" | "reject_purchase_order" | "cancel_purchase_order";
      note: string;
      decision: "APPROVE" | "QUEUE";
    }) => {
      const req: any = await apiRequest("/agent/approvals/request", {
        method: "POST",
        body: JSON.stringify({
          action_type: actionType,
          target_entity_type: "purchase_order",
          target_entity_id: po.id,
          proposed_payload: {
            po_number: po.po_number,
            project_id: po.project_id,
            agreed_price_per_kg: po.agreed_price_per_kg || po.offered_price_per_kg,
            reason: note || `Keputusan pengguna melalui Human-in-the-Loop untuk ${po.po_number}.`,
          },
          reasoning_summary: `Permintaan persetujuan manusia untuk ${
            actionType === "accept_purchase_order"
              ? "MENERIMA"
              : actionType === "reject_purchase_order"
              ? "MENOLAK"
              : "MEMBATALKAN"
          } ${po.po_number} (${po.commodity}, ${po.quantity_kg} kg).`,
        }),
      });
      if (decision === "APPROVE") {
        return apiRequest(`/agent/approvals/${req.id}/decide`, {
          method: "POST",
          body: JSON.stringify({ decision: "APPROVE", decision_note: note || "Disetujui langsung oleh pengguna." }),
        });
      }
      return req;
    },
    onSuccess: (_res: any, vars) => {
      toast.success(
        vars.decision === "APPROVE"
          ? `Keputusan Human-in-the-Loop diverifikasi & dieksekusi untuk ${vars.po.po_number}!`
          : `Permintaan persetujuan untuk ${vars.po.po_number} disimpan ke antrean Asisten AI.`
      );
      setHitlModal(null);
      qc.invalidateQueries({ queryKey: ["agent-approvals"] });
      qc.invalidateQueries({ queryKey: ["notifications"] });
      invalidate();
    },
    onError: (err: any) => toast.error(err?.message || "Gagal memproses persetujuan HITL."),
  });

  const negotiateMutation = useMutation({
    mutationFn: ({ id, payload }: { id: string; payload: any }) =>
      apiRequest(`/purchase-orders/${id}/negotiate`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      toast.success("Penawaran balik (counteroffer) berhasil dikirim!");
      setOpenCounter(false);
      invalidate();
    },
    onError: (err: any) => toast.error(err?.message || "Gagal mengirim penawaran balik."),
  });

  return (
    <AppShell
      title="Manajemen Purchase Order (PO)"
      subtitle="Kelola penawaran, riwayat negosiasi, kontrak kesepakatan, dan dampak finansial."
    >
      <div className="space-y-5">
        <div className="flex flex-wrap gap-2">
          {STATUS_TABS.map((t) => (
            <button
              key={t.key}
              onClick={() => setStatusFilter(t.key)}
              className={`px-3.5 py-1.5 rounded-full text-xs font-semibold border transition ${
                statusFilter === t.key
                  ? "bg-forest text-white border-forest"
                  : "bg-white text-charcoal border-[#C9DCBE] hover:bg-mutedbg/60"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        {!isLoading && pos.length === 0 ? (
          <EmptyState
            icon={ClipboardList}
            title="Belum ada Purchase Order pada status ini"
            description="Kunjungi halaman Marketplace untuk meninjau penawaran terbaru."
          />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {pos.map((po) => {
              const st = PO_STATUS_STYLES[po.status] || {
                label: po.status_label,
                className: "bg-slate-100",
              };
              const actionable = ["OFFERED", "NEGOTIATING"].includes(po.status);
              return (
                <Card key={po.id} className="p-5 space-y-4">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold text-forest">
                          {po.po_number}
                        </span>
                        <Badge className={st.className}>{st.label}</Badge>
                      </div>
                      <h3 className="text-base font-bold text-charcoal mt-1">
                        {po.commodity} — {po.quantity_kg} kg
                      </h3>
                      <div className="text-xs text-[#354F58]">
                        Pembeli: {po.buyer_name}
                      </div>
                    </div>
                    <div className="text-right">
                      <div className="text-lg font-extrabold text-forest tabular-nums">
                        {formatRupiah(po.agreed_price_per_kg || po.offered_price_per_kg)}/kg
                      </div>
                      <div className="text-[11px] text-[#354F58] tabular-nums">
                        Nilai: {formatRupiah(po.total_value)}
                      </div>
                    </div>
                  </div>

                  <div className="grid grid-cols-2 gap-2 text-xs text-[#354F58] bg-warmbg p-3 rounded-xl border border-[#DCE8D3]">
                    <div>
                      <span className="block text-[10px] text-[#405B65]">Tujuan Kirim</span>
                      <span className="font-medium text-charcoal">{po.delivery_location}</span>
                    </div>
                    <div>
                      <span className="block text-[10px] text-[#405B65]">Target Kirim</span>
                      <span className="font-medium text-charcoal">
                        {formatDateID(po.expected_delivery_date)}
                      </span>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => setSelectedPoId(po.id)}
                    >
                      Rincian & Riwayat
                    </Button>
                    <div className="flex flex-wrap gap-2">
                      {actionable && (
                        <>
                          <Link
                            href={`/ai-assistant?po_id=${po.id}&prompt=${encodeURIComponent(
                              `Apakah harga ${po.po_number} (${po.commodity} ${po.quantity_kg} kg @ ${formatRupiah(
                                po.agreed_price_per_kg || po.offered_price_per_kg
                              )}/kg) menguntungkan dan haruskah saya menerimanya?`
                            )}`}
                          >
                            <Button variant="ghost" size="sm">
                              <Bot className="w-3.5 h-3.5" /> Tanya AI
                            </Button>
                          </Link>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => {
                              setSelectedPoId(po.id);
                              setCounterForm({
                                proposed_price_per_kg: String(
                                  Math.ceil(po.offered_price_per_kg / 1000) * 1000 + 1000
                                ),
                                proposed_quantity_kg: String(po.quantity_kg),
                                proposed_delivery_date: po.expected_delivery_date || "",
                                message: "",
                              });
                              setOpenCounter(true);
                            }}
                          >
                            <Handshake className="w-3.5 h-3.5" /> Nego
                          </Button>
                          {["FARMER", "ADMIN"].includes(user?.role || "") && (
                            <>
                              <Button
                                variant="primary"
                                size="sm"
                                onClick={() =>
                                  setHitlModal({
                                    po,
                                    actionType: "accept_purchase_order",
                                    title: `Konfirmasi Persetujuan — Terima ${po.po_number}`,
                                    note: "",
                                  })
                                }
                              >
                                <CheckCircle2 className="w-3.5 h-3.5" /> Terima
                              </Button>
                              <Button
                                variant="danger"
                                size="sm"
                                onClick={() =>
                                  setHitlModal({
                                    po,
                                    actionType: "reject_purchase_order",
                                    title: `Konfirmasi Persetujuan — Tolak ${po.po_number}`,
                                    note: "Harga belum sesuai target biaya produksi.",
                                  })
                                }
                              >
                                <XCircle className="w-3.5 h-3.5" /> Tolak
                              </Button>
                            </>
                          )}
                        </>
                      )}
                      {["FARMER", "ADMIN"].includes(user?.role || "") &&
                        ["ACCEPTED", "IN_CULTIVATION", "READY_FOR_HARVEST"].includes(po.status) && (
                        <Button
                          variant="outline"
                          size="sm"
                          className="text-rose-700 border-rose-200 hover:bg-rose-50"
                          onClick={() =>
                            setHitlModal({
                              po,
                              actionType: "cancel_purchase_order",
                              title: `Ajukan Pembatalan — ${po.po_number}`,
                              note: "Kendala produksi / risiko gagal panen di lokasi lahan.",
                            })
                          }
                        >
                          <XCircle className="w-3.5 h-3.5" /> Batalkan (HITL)
                        </Button>
                      )}
                    </div>
                  </div>
                </Card>
              );
            })}
          </div>
        )}
      </div>

      {/* PO Detail Modal */}
      <Modal
        open={!!selectedPoId && !openCounter}
        onClose={() => setSelectedPoId(null)}
        title={poDetail ? `Detail ${poDetail.po_number}` : "Memuat..."}
        subtitle={poDetail?.buyer_name}
        maxWidth="max-w-2xl"
      >
        {poDetail && (
          <div className="space-y-5 text-xs">
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              <div className="p-3 rounded-xl bg-warmbg border border-[#DCE8D3]">
                <span className="text-[#354F58] block">Kuantitas</span>
                <span className="font-bold text-sm">{poDetail.quantity_kg} kg</span>
              </div>
              <div className="p-3 rounded-xl bg-warmbg border border-[#DCE8D3]">
                <span className="text-[#354F58] block">Harga Penawaran</span>
                <span className="font-bold text-sm">
                  {formatRupiah(poDetail.offered_price_per_kg)}/kg
                </span>
              </div>
              <div className="p-3 rounded-xl bg-forest-50 border border-forest-100">
                <span className="text-forest block">Total Nilai</span>
                <span className="font-bold text-sm text-forest">
                  {formatRupiah(poDetail.total_value)}
                </span>
              </div>
            </div>

            {poDetail.financial_impact && (
              <div className="p-4 rounded-xl bg-forest text-white space-y-2">
                <div className="font-bold text-sm">Dampak Finansial ke Proyek Tertaut</div>
                <div className="grid grid-cols-3 gap-3">
                  <div>
                    <span className="text-white/70 block">Biaya Tercatat</span>
                    <span className="font-bold">
                      {formatRupiah(poDetail.financial_impact.total_costs)}
                    </span>
                  </div>
                  <div>
                    <span className="text-white/70 block">Harga Impas</span>
                    <span className="font-bold">
                      {formatRupiah(poDetail.financial_impact.break_even_price)}/kg
                    </span>
                  </div>
                  <div>
                    <span className="text-white/70 block">Est. Laba Bersih</span>
                    <span className="font-bold text-limefresh">
                      {formatRupiah(poDetail.financial_impact.net_profit)}
                    </span>
                  </div>
                </div>
              </div>
            )}

            {poDetail.agreement && (
              <div className="p-4 rounded-xl bg-emerald-50 border border-emerald-200 space-y-1">
                <div className="flex items-center gap-1.5 font-bold text-emerald-900">
                  <ShieldCheck className="w-4 h-4" /> Kontrak Kesepakatan Tercatat
                </div>
                <div className="font-mono text-[11px] text-emerald-800">
                  Hash Verifikasi: {poDetail.agreement.agreement_hash}
                </div>
                <div className="text-emerald-800">
                  Disepakati pada {formatDateID(poDetail.agreement.signed_at)}
                </div>
              </div>
            )}

            <div>
              <h4 className="font-bold text-charcoal mb-2">Riwayat Negosiasi</h4>
              {(poDetail.negotiations || []).length === 0 ? (
                <p className="text-[#354F58]">Belum ada riwayat negosiasi.</p>
              ) : (
                <div className="space-y-2">
                  {poDetail.negotiations.map((n: any) => (
                    <div key={n.id} className="p-3 rounded-xl border border-[#DCE8D3] bg-warmbg/60">
                      <div className="flex justify-between font-bold">
                        <span>{n.sender_role === "FARMER" ? "Petani" : "Pembeli"}</span>
                        <span className="text-forest">
                          {formatRupiah(n.proposed_price_per_kg)}/kg • {n.proposed_quantity_kg} kg
                        </span>
                      </div>
                      <p className="text-[#2B4650] mt-1">{n.message}</p>
                      {n.proposed_delivery_date && (
                        <p className="text-[11px] text-[#354F58] mt-1">
                          Usulan target kirim: {formatDateID(n.proposed_delivery_date)}
                        </p>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </Modal>

      {/* Counteroffer Modal */}
      <Modal
        open={openCounter && !!selectedPoId}
        onClose={() => setOpenCounter(false)}
        title="Ajukan Penawaran Balik (Counteroffer)"
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!selectedPoId) return;
            negotiateMutation.mutate({
              id: selectedPoId,
              payload: {
                proposed_price_per_kg: Number(counterForm.proposed_price_per_kg),
                proposed_quantity_kg: Number(counterForm.proposed_quantity_kg),
                proposed_delivery_date: counterForm.proposed_delivery_date || null,
                message: counterForm.message,
              },
            });
          }}
          className="space-y-4"
        >
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Harga Baru (Rp/kg)</label>
              <Input
                type="number"
                required
                min="5000"
                step="1000"
                value={counterForm.proposed_price_per_kg}
                onChange={(e) =>
                  setCounterForm({ ...counterForm, proposed_price_per_kg: e.target.value })
                }
              />
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Jumlah (kg)</label>
              <Input
                type="number"
                required
                min="10"
                value={counterForm.proposed_quantity_kg}
                onChange={(e) =>
                  setCounterForm({ ...counterForm, proposed_quantity_kg: e.target.value })
                }
              />
            </div>
          </div>
          <div>
            <label className="text-xs font-semibold block mb-1">Usulan Target Tanggal Kirim</label>
            <Input
              type="date"
              value={counterForm.proposed_delivery_date}
              onChange={(e) =>
                setCounterForm({ ...counterForm, proposed_delivery_date: e.target.value })
              }
            />
            <p className="text-[10px] text-slate-600 mt-1">Tanggal menjadi target PO setelah disepakati kedua pihak.</p>
          </div>
          <div>
            <label className="text-xs font-semibold block mb-1">Pesan Negosiasi</label>
            <Textarea
              rows={3}
              placeholder="Jelaskan alasan penyesuaian harga berdasarkan biaya atau harga pasar..."
              value={counterForm.message}
              onChange={(e) => setCounterForm({ ...counterForm, message: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpenCounter(false)}>
              Batal
            </Button>
            <Button type="submit" disabled={negotiateMutation.isPending}>
              {negotiateMutation.isPending ? "Mengirim..." : "Kirim Counteroffer"}
            </Button>
          </div>
        </form>
      </Modal>
      {/* Human-in-the-Loop Styled Approval Modal */}
      <Modal
        open={!!hitlModal}
        onClose={() => setHitlModal(null)}
        title={hitlModal?.title || "Persetujuan Human-in-the-Loop"}
        subtitle="Sistem menegakkan gerbang otorisasi server-side dan audit log sebelum perubahan permanen."
      >
        {hitlModal && (
          <div className="space-y-4 text-xs">
            <div className="p-3.5 rounded-xl bg-amber-50 border border-amber-200 text-amber-900 space-y-1">
              <div className="font-bold flex items-center gap-1.5">
                <ShieldCheck className="w-4 h-4" /> Gerbang Persetujuan Manusia Aktif
              </div>
              <p>
                Tindakan untuk <strong>{hitlModal.po.po_number}</strong> ({hitlModal.po.commodity}{" "}
                {hitlModal.po.quantity_kg} kg @{" "}
                {formatRupiah(hitlModal.po.agreed_price_per_kg || hitlModal.po.offered_price_per_kg)}
                /kg) tidak dijalankan otomatis tanpa konfirmasi Anda.
              </p>
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Alasan / Catatan Keputusan</label>
              <Textarea
                rows={2}
                value={hitlModal.note}
                onChange={(e) => setHitlModal({ ...hitlModal, note: e.target.value })}
                placeholder="Tambahkan catatan persetujuan atau alasan..."
              />
            </div>
            <div className="flex flex-wrap justify-end gap-2 pt-2">
              <Button variant="outline" size="sm" onClick={() => setHitlModal(null)}>
                Batal
              </Button>
              <Button
                variant="outline"
                size="sm"
                disabled={hitlSubmitMutation.isPending}
                onClick={() =>
                  hitlSubmitMutation.mutate({
                    po: hitlModal.po,
                    actionType: hitlModal.actionType,
                    note: hitlModal.note,
                    decision: "QUEUE",
                  })
                }
              >
                Kirim ke Antrean AI
              </Button>
              <Button
                variant={hitlModal.actionType === "accept_purchase_order" ? "primary" : "danger"}
                size="sm"
                disabled={hitlSubmitMutation.isPending}
                onClick={() =>
                  hitlSubmitMutation.mutate({
                    po: hitlModal.po,
                    actionType: hitlModal.actionType,
                    note: hitlModal.note,
                    decision: "APPROVE",
                  })
                }
              >
                {hitlSubmitMutation.isPending ? "Memproses..." : "Setujui & Eksekusi Sekarang"}
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </AppShell>
  );
}
