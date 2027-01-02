"use client";

import { useState } from "react";
import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Download, FileBarChart, Plus } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { Badge, Button, Card, Select } from "@/components/ui/primitives";
import { API_BASE_URL, apiRequest, getStoredToken } from "@/lib/api";
import { formatDateID, formatRupiah } from "@/lib/utils";
import { useAuthStore } from "@/stores/auth-store";

export default function ReportsPage() {
  const user = useAuthStore((s) => s.user);
  const qc = useQueryClient();
  const [projectFilter, setProjectFilter] = useState("ALL");

  const { data: projects = [] } = useQuery<any[]>({
    queryKey: ["cultivation-projects-all"],
    queryFn: () => apiRequest("/cultivation/projects?status=ALL"),
    enabled: user?.role === "FARMER",
  });

  const { data: analytics } = useQuery<any>({
    queryKey: ["reports-analytics", projectFilter],
    queryFn: () => apiRequest(`/reports/analytics?project_id=${projectFilter}`),
  });

  const snapshotMutation = useMutation({
    mutationFn: () =>
      apiRequest("/reports/generate", {
        method: "POST",
        body: JSON.stringify({
          project_id: projectFilter === "ALL" ? null : projectFilter,
          period_label: `Rekap PANGANKU — ${new Date().toLocaleDateString("id-ID")}`,
        }),
      }),
    onSuccess: () => {
      toast.success("Snapshot laporan keuangan berhasil disimpan!");
      qc.invalidateQueries({ queryKey: ["reports-analytics"] });
    },
    onError: (err: any) => toast.error(err?.message || "Gagal membuat snapshot."),
  });

  const handleDownload = async (format: "csv" | "xlsx" | "pdf") => {
    try {
      const token = getStoredToken();
      const projectQuery = projectFilter === "ALL" ? "" : `?project_id=${encodeURIComponent(projectFilter)}`;
      const res = await fetch(`${API_BASE_URL}/reports/export/${format}${projectQuery}`, {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!res.ok) throw new Error(`Gagal mengunduh laporan ${format.toUpperCase()}.`);
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `laporan-panganku.${format}`;
      a.click();
      window.URL.revokeObjectURL(url);
      toast.success(`Laporan ${format.toUpperCase()} berhasil diunduh.`);
    } catch (err: any) {
      toast.error(err?.message || "Gagal mengekspor laporan.");
    }
  };
  const buyerRole = user?.role === "BUYER";

  return (
    <AppShell
      title="Laporan & Analitik Bisnis"
      subtitle={buyerRole
        ? "Pantau nilai pesanan, penjual, target pengiriman, dan status penerimaan."
        : "Evaluasi biaya, laba, estimasi panen, dan pemenuhan Purchase Order."}
    >
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          {buyerRole ? (
            <div className="text-xs text-[#354F58]">Ringkasan khusus transaksi pembelian dan pengiriman Anda.</div>
          ) : (
            <Select
              className="w-auto py-2 text-xs font-semibold"
              value={projectFilter}
              onChange={(e) => setProjectFilter(e.target.value)}
            >
              <option value="ALL">Semua Proyek Budidaya</option>
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </Select>
          )}

          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={() => handleDownload("xlsx")}>
              <Download className="w-4 h-4" /> XLSX
            </Button>
            <Button variant="outline" size="sm" onClick={() => handleDownload("pdf")}>
              <Download className="w-4 h-4" /> PDF
            </Button>
            <Button variant="outline" size="sm" onClick={() => handleDownload("csv")}>
              <Download className="w-4 h-4" /> CSV
            </Button>
            {!buyerRole && (
              <Button
                variant="primary"
                size="sm"
                onClick={() => snapshotMutation.mutate()}
                disabled={snapshotMutation.isPending}
              >
                <Plus className="w-4 h-4" /> Simpan Snapshot Laporan
              </Button>
            )}
          </div>
        </div>
        <div className="flex justify-end">
          <Link
            href={`/ai-assistant${!buyerRole && projectFilter !== "ALL" ? `?project_id=${projectFilter}&` : "?"}prompt=${encodeURIComponent(
              buyerRole
                ? "Analisis nilai pembelian, pemenuhan pesanan, dan status pengiriman saya."
                : "Analisis performa biaya, laba, panen, dan pemenuhan PO dari laporan saya."
            )}`}
          >
            <Button variant="outline" size="sm">
              <FileBarChart className="w-4 h-4" /> Diskusikan laporan dengan AI
            </Button>
          </Link>
        </div>

        {/* Summary KPI Strip */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <Card className="p-5">
            <div className="text-xs text-[#354F58]">{buyerRole ? "PO Selesai" : "Tingkat Pemenuhan PO"}</div>
            <div className="text-3xl font-extrabold text-forest tabular-nums mt-1">
              {buyerRole
                ? `${analytics?.po_fulfillment?.completed_pos ?? 0}/${analytics?.po_fulfillment?.total_pos ?? 0}`
                : `${analytics?.po_fulfillment?.fulfillment_rate_pct ?? 0}%`}
            </div>
            <div className="text-xs text-[#354F58] mt-1">
              {analytics?.po_fulfillment?.completed_pos ?? 0} dari{" "}
              {analytics?.po_fulfillment?.total_pos ?? 0} PO selesai
            </div>
          </Card>
          <Card className="p-5">
            <div className="text-xs text-[#354F58]">{buyerRole ? "Transaksi Dianalisis" : "Proyek Dianalisis"}</div>
            <div className="text-3xl font-extrabold text-charcoal tabular-nums mt-1">
              {buyerRole ? analytics?.buyer_orders?.length ?? 0 : analytics?.project_performance?.length ?? 0}
            </div>
            <div className="text-xs text-[#354F58] mt-1">{buyerRole ? "Seluruh PO akun pembeli" : "Aktif & historis tercatat"}</div>
          </Card>
          <Card className="p-5">
            <div className="text-xs text-[#354F58]">{buyerRole ? "Pengiriman Dipantau" : "Snapshot Tersimpan"}</div>
            <div className="text-3xl font-extrabold text-charcoal tabular-nums mt-1">
              {buyerRole ? analytics?.buyer_deliveries?.length ?? 0 : analytics?.snapshots?.length ?? 0}
            </div>
            <div className="text-xs text-[#354F58] mt-1">{buyerRole ? "Pengiriman tertaut dengan akun Anda" : "Riwayat laporan di database"}</div>
          </Card>
        </div>

        {/* Charts */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <Card className="p-6">
            <h3 className="text-sm font-bold text-charcoal mb-4">
              {buyerRole ? "Nilai PO per Transaksi" : "Performa Keuangan per Proyek"}
            </h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={buyerRole ? analytics?.buyer_orders || [] : analytics?.project_performance || []}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#DCE8D3" />
                  <XAxis dataKey={buyerRole ? "po_number" : "short_name"} tick={{ fontSize: 11 }} />
                  <YAxis tickFormatter={(v) => `${Math.round(v / 1_000_000)}jt`} tick={{ fontSize: 11 }} />
                  <Tooltip formatter={(v: any) => formatRupiah(Number(v))} />
                  {buyerRole ? (
                    <Bar dataKey="total_value" name="Nilai PO" fill="#CAFFA6" radius={[6, 6, 0, 0]} />
                  ) : (
                    <>
                      <Bar dataKey="total_costs" name="Biaya" fill="#CAFFA6" radius={[6, 6, 0, 0]} />
                      <Bar dataKey="gross_revenue" name="Pendapatan" fill="#A9E0F1" radius={[6, 6, 0, 0]} />
                      <Bar dataKey="net_profit" name="Laba Bersih" fill="#204654" radius={[6, 6, 0, 0]} />
                    </>
                  )}
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>

          <Card className="p-6">
            <h3 className="text-sm font-bold text-charcoal mb-4">
              {buyerRole ? "Status Pengiriman" : "Estimasi vs Realisasi Panen (kg)"}
            </h3>
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={buyerRole
                    ? Object.entries((analytics?.buyer_deliveries || []).reduce((counts: Record<string, number>, delivery: any) => {
                        counts[delivery.status] = (counts[delivery.status] || 0) + 1;
                        return counts;
                      }, {})).map(([status, count]) => ({ name: status, count }))
                    : analytics?.yield_comparison || []}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#DCE8D3" />
                  <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  {buyerRole ? (
                    <Bar dataKey="count" name="Jumlah pesanan" fill="#A9E0F1" radius={[6, 6, 0, 0]} />
                  ) : (
                    <>
                      <Bar dataKey="estimasi_kg" name="Estimasi (kg)" fill="#A9E0F1" radius={[6, 6, 0, 0]} />
                      <Bar dataKey="aktual_kg" name="Aktual (kg)" fill="#204654" radius={[6, 6, 0, 0]} />
                    </>
                  )}
                </BarChart>
              </ResponsiveContainer>
            </div>
          </Card>
        </div>

        {/* Snapshots / buyer transactions table */}
        <Card className="overflow-hidden">
          <div className="p-5 border-b border-[#DCE8D3] flex items-center gap-2">
            <FileBarChart className="w-4 h-4 text-forest" />
            <h3 className="text-sm font-bold">{buyerRole ? "Riwayat Pembelian Anda" : "Riwayat Snapshot Laporan Keuangan"}</h3>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-warmbg text-[#354F58] border-b border-[#DCE8D3]">
                {buyerRole ? (
                  <tr>
                    <th className="py-3 px-5 font-semibold">PO</th>
                    <th className="py-3 px-5 font-semibold">Komoditas</th>
                    <th className="py-3 px-5 font-semibold">Penjual</th>
                    <th className="py-3 px-5 font-semibold text-right">Jumlah / Harga</th>
                    <th className="py-3 px-5 font-semibold text-right">Nilai</th>
                    <th className="py-3 px-5 font-semibold">Status</th>
                    <th className="py-3 px-5 font-semibold">Target Kirim</th>
                  </tr>
                ) : (
                  <tr>
                  <th className="py-3 px-5 font-semibold">Periode</th>
                  <th className="py-3 px-5 font-semibold">Tipe</th>
                  <th className="py-3 px-5 font-semibold text-right">Biaya</th>
                  <th className="py-3 px-5 font-semibold text-right">Pendapatan</th>
                  <th className="py-3 px-5 font-semibold text-right">Laba Bersih</th>
                  <th className="py-3 px-5 font-semibold text-right">Margin</th>
                  <th className="py-3 px-5 font-semibold">Tanggal</th>
                  </tr>
                )}
              </thead>
              <tbody className="divide-y divide-[#E8F0E1]">
                {buyerRole ? (analytics?.buyer_orders || []).map((po: any) => (
                  <tr key={po.id}>
                    <td className="py-3 px-5 font-mono font-semibold">{po.po_number}</td>
                    <td className="py-3 px-5">{po.commodity}</td>
                    <td className="py-3 px-5">{po.farmer_name}</td>
                    <td className="py-3 px-5 text-right">{po.quantity_kg} kg @ {formatRupiah(po.price_per_kg)}/kg</td>
                    <td className="py-3 px-5 text-right font-mono font-bold">{formatRupiah(po.total_value)}</td>
                    <td className="py-3 px-5"><Badge>{po.status}</Badge></td>
                    <td className="py-3 px-5">{formatDateID(po.expected_delivery_date)}</td>
                  </tr>
                )) : (analytics?.snapshots || []).map((s: any) => (
                  <tr key={s.id}>
                    <td className="py-3 px-5 font-semibold text-charcoal">{s.period_label}</td>
                    <td className="py-3 px-5">
                      <Badge className="bg-forest-50 text-forest border-forest-100">
                        {s.report_type}
                      </Badge>
                    </td>
                    <td className="py-3 px-5 text-right font-mono">{formatRupiah(s.total_costs)}</td>
                    <td className="py-3 px-5 text-right font-mono">{formatRupiah(s.gross_revenue)}</td>
                    <td className="py-3 px-5 text-right font-mono font-bold text-forest">
                      {formatRupiah(s.net_profit)}
                    </td>
                    <td className="py-3 px-5 text-right font-mono">{s.profit_margin_pct}%</td>
                    <td className="py-3 px-5">{formatDateID(s.generated_at)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </AppShell>
  );
}
