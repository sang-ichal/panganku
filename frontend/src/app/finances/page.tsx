"use client";

import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Cell, Pie, PieChart, ResponsiveContainer, Tooltip } from "recharts";
import Link from "next/link";
import { Bot, Calculator, Plus, SlidersHorizontal, Trash2, Wallet } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import {
  Badge,
  Button,
  Card,
  Input,
  Modal,
  Select,
  Textarea,
  TooltipInfo,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { formatDateID, formatRupiah } from "@/lib/utils";

const PIE_COLORS = ["#174B35", "#2E8B57", "#A8C96A", "#4A7C59", "#8FB339", "#C5D86D", "#5E7361"];

const CATEGORIES = [
  { key: "SEEDS", label: "Benih & Bibit" },
  { key: "FERTILIZERS", label: "Pupuk & Nutrisi" },
  { key: "LABOR", label: "Tenaga Kerja" },
  { key: "IRRIGATION", label: "Irigasi & Air" },
  { key: "LAND_PREP", label: "Pengolahan Lahan" },
  { key: "PESTICIDES", label: "Pestisida & Pengendalian Hama" },
  { key: "TRANSPORTATION", label: "Transportasi & Logistik" },
  { key: "OTHER", label: "Biaya Lainnya" },
];

export default function FinancesPage() {
  const qc = useQueryClient();
  const [tab, setTab] = useState<"COSTS" | "PROJECTION" | "SIMULATOR">("PROJECTION");
  const [selectedProjectId, setSelectedProjectId] = useState<string>("");
  const [openAdd, setOpenAdd] = useState(false);

  const [costForm, setCostForm] = useState({
    category: "FERTILIZERS",
    description: "",
    amount: "",
    expense_date: new Date().toISOString().slice(0, 10),
    notes: "",
  });

  const [sim, setSim] = useState({ total_costs: 10500000, expected_yield_kg: 500, selling_price_per_kg: 26000 });
  const [simResult, setSimResult] = useState<any>(null);

  const { data: projects = [] } = useQuery<any[]>({
    queryKey: ["cultivation-projects-all"],
    queryFn: () => apiRequest("/cultivation/projects?status=ALL"),
    refetchInterval: 15_000,
  });

  useEffect(() => {
    if (!selectedProjectId && projects.length > 0) {
      const active = projects.find((p) => p.status !== "COMPLETED") || projects[0];
      setSelectedProjectId(active.id);
    }
  }, [projects, selectedProjectId]);

  const { data: projection } = useQuery<any>({
    queryKey: ["finance-projection", selectedProjectId],
    queryFn: () => apiRequest(`/finances/projection/${selectedProjectId}`),
    enabled: !!selectedProjectId,
    refetchInterval: 15_000,
  });

  const { data: costList } = useQuery<any>({
    queryKey: ["finance-costs", selectedProjectId],
    queryFn: () => apiRequest(`/finances/costs?project_id=${selectedProjectId}`),
    enabled: !!selectedProjectId,
  });

  useEffect(() => {
    if (projection) {
      setSim({
        total_costs: Math.round(projection.total_costs || 0),
        expected_yield_kg: Math.round(projection.expected_yield_kg || 500),
        selling_price_per_kg: Math.round((projection.selling_price_per_kg || 26000) / 1000) * 1000,
      });
    }
  }, [projection]);

  useEffect(() => {
    if (tab !== "SIMULATOR") return;
    const timer = setTimeout(async () => {
      try {
        const res = await apiRequest("/finances/simulate", {
          method: "POST",
          body: JSON.stringify({
            project_id: selectedProjectId || undefined,
            ...sim,
          }),
        });
        setSimResult(res);
      } catch {
        // ignore transient errors
      }
    }, 180);
    return () => clearTimeout(timer);
  }, [sim, tab, selectedProjectId]);

  const addCostMutation = useMutation({
    mutationFn: (payload: any) =>
      apiRequest("/finances/costs", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      toast.success("Biaya operasional berhasil dicatat!");
      qc.invalidateQueries({ queryKey: ["finance-costs", selectedProjectId] });
      qc.invalidateQueries({ queryKey: ["finance-projection", selectedProjectId] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      setOpenAdd(false);
      setCostForm({ ...costForm, description: "", amount: "", notes: "" });
    },
    onError: (err: any) => toast.error(err?.message || "Gagal mencatat biaya."),
  });

  const deleteCostMutation = useMutation({
    mutationFn: (id: string) => apiRequest(`/finances/costs/${id}`, { method: "DELETE" }),
    onSuccess: () => {
      toast.success("Catatan biaya dihapus.");
      qc.invalidateQueries({ queryKey: ["finance-costs", selectedProjectId] });
      qc.invalidateQueries({ queryKey: ["finance-projection", selectedProjectId] });
    },
  });

  return (
    <AppShell
      title="Manajemen Keuangan"
      subtitle="Catat biaya operasional, pantau harga impas (break-even), dan simulasi keuntungan."
    >
      <div className="space-y-5">
        <div className="flex justify-end">
          <Link
            href={`/ai-assistant${selectedProjectId ? `?project_id=${selectedProjectId}&` : "?"}prompt=${encodeURIComponent(
              `Analisis biaya, laba bersih, harga impas, dan dampak risiko panen untuk proyek ${projects.find((project) => project.id === selectedProjectId)?.name || "saya"}.`
            )}`}
          >
            <Button variant="outline" size="sm">
              <Bot className="w-4 h-4" /> Tanya AI tentang Keuangan
            </Button>
          </Link>
        </div>
        {/* Project Selector + Tabs */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            {[
              { key: "PROJECTION", label: "Proyeksi & Rincian", icon: Wallet },
              { key: "COSTS", label: "Biaya Operasional", icon: Calculator },
              { key: "SIMULATOR", label: "Simulator Skenario", icon: SlidersHorizontal },
            ].map((t) => {
              const Icon = t.icon;
              return (
                <button
                  key={t.key}
                  onClick={() => setTab(t.key as any)}
                  className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold border transition ${
                    tab === t.key
                      ? "bg-forest text-white border-forest"
                      : "bg-white text-charcoal border-[#d6ddd3] hover:bg-mutedbg/60"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {t.label}
                </button>
              );
            })}
          </div>
          <div className="flex items-center gap-2">
            <Select
              className="w-auto max-w-xs py-2 text-xs font-semibold"
              value={selectedProjectId}
              onChange={(e) => setSelectedProjectId(e.target.value)}
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
            <Button variant="primary" size="sm" onClick={() => setOpenAdd(true)}>
              <Plus className="w-4 h-4" /> Tambah Biaya
            </Button>
          </div>
        </div>

        {/* Projection Tab */}
        {tab === "PROJECTION" && projection && (
          <div className="space-y-5">
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
              <Card className="p-5">
                <div className="text-xs text-[#637064]">Total Biaya Operasional</div>
                <div className="text-2xl font-extrabold text-charcoal tabular-nums mt-1">
                  {formatRupiah(projection.total_costs)}
                </div>
                <div className="text-[11px] text-[#758476] mt-1">
                  {projection.cost_item_count} transaksi tercatat
                </div>
              </Card>
              <Card className="p-5">
                <div className="text-xs text-[#637064] flex items-center">
                  Harga Impas (Break-even)
                  <TooltipInfo text="Harga jual minimum per kg yang diperlukan untuk menutup seluruh biaya produksi." />
                </div>
                <div className="text-2xl font-extrabold text-charcoal tabular-nums mt-1">
                  {formatRupiah(projection.break_even_price)}/kg
                </div>
                <div className="text-[11px] text-[#758476] mt-1">
                  Untuk target {projection.expected_yield_kg} kg
                </div>
              </Card>
              <Card className="p-5">
                <div className="text-xs text-[#637064]">Estimasi Pendapatan Kotor</div>
                <div className="text-2xl font-extrabold text-charcoal tabular-nums mt-1">
                  {formatRupiah(projection.gross_revenue)}
                </div>
                <div className="text-[11px] text-[#758476] mt-1">
                  @ {formatRupiah(projection.selling_price_per_kg)}/kg
                </div>
              </Card>
              <Card className="p-5 bg-forest text-white border-forest-700">
                <div className="text-xs text-white/75 flex items-center">
                  Estimasi Keuntungan Bersih
                  <TooltipInfo text="Perkiraan pendapatan kotor setelah dikurangi seluruh biaya operasional." />
                </div>
                <div className="text-2xl font-extrabold text-limefresh tabular-nums mt-1">
                  {formatRupiah(projection.net_profit)}
                </div>
                <div className="text-[11px] text-white/70 mt-1">
                  Margin {projection.profit_margin_pct}% • ROI {projection.roi_pct}%
                </div>
              </Card>
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              <Card className="lg:col-span-5 p-6">
                <h3 className="text-sm font-bold text-charcoal mb-3">
                  Proporsi Biaya per Kategori
                </h3>
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={projection.breakdown || []}
                        dataKey="amount"
                        nameKey="label"
                        cx="50%"
                        cy="50%"
                        innerRadius={55}
                        outerRadius={90}
                        paddingAngle={2}
                      >
                        {(projection.breakdown || []).map((_: any, idx: number) => (
                          <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                        ))}
                      </Pie>
                      <Tooltip formatter={(v: any) => formatRupiah(Number(v))} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              </Card>

              <Card className="lg:col-span-7 p-6">
                <h3 className="text-sm font-bold text-charcoal mb-4">
                  Rincian Biaya Berdasarkan Kategori
                </h3>
                <div className="space-y-3">
                  {(projection.breakdown || []).map((b: any, idx: number) => (
                    <div key={b.category}>
                      <div className="flex justify-between text-xs mb-1">
                        <span className="font-semibold text-charcoal flex items-center gap-2">
                          <span
                            className="w-2.5 h-2.5 rounded-full inline-block"
                            style={{ backgroundColor: PIE_COLORS[idx % PIE_COLORS.length] }}
                          />
                          {b.label}
                        </span>
                        <span className="font-mono font-semibold text-forest tabular-nums">
                          {formatRupiah(b.amount)} ({b.percentage}%)
                        </span>
                      </div>
                      <div className="h-2 bg-mutedbg rounded-full overflow-hidden">
                        <div
                          className="h-full rounded-full"
                          style={{
                            width: `${b.percentage}%`,
                            backgroundColor: PIE_COLORS[idx % PIE_COLORS.length],
                          }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </Card>
            </div>
          </div>
        )}

        {/* Costs Table Tab */}
        {tab === "COSTS" && (
          <Card className="overflow-hidden">
            <div className="p-5 border-b border-[#e8ece5] flex items-center justify-between">
              <div>
                <h3 className="text-sm font-bold">Daftar Pengeluaran Tercatat</h3>
                <p className="text-xs text-[#5d6b5e]">
                  Total: <strong className="text-forest">{formatRupiah(costList?.total_amount)}</strong> ({costList?.count || 0} item)
                </p>
              </div>
              <Button variant="primary" size="sm" onClick={() => setOpenAdd(true)}>
                <Plus className="w-4 h-4" /> Tambah Pengeluaran
              </Button>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-warmbg text-[#5d6b5e] border-b border-[#e3e8e0]">
                  <tr>
                    <th className="py-3 px-5 font-semibold">Tanggal</th>
                    <th className="py-3 px-5 font-semibold">Kategori</th>
                    <th className="py-3 px-5 font-semibold">Deskripsi</th>
                    <th className="py-3 px-5 font-semibold text-right">Jumlah</th>
                    <th className="py-3 px-5 font-semibold text-right">Aksi</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#edf0ea]">
                  {(costList?.items || []).map((c: any) => (
                    <tr key={c.id} className="hover:bg-warmbg/60">
                      <td className="py-3 px-5 whitespace-nowrap">{formatDateID(c.expense_date)}</td>
                      <td className="py-3 px-5">
                        <Badge className="bg-forest-50 text-forest border-forest-100">
                          {c.category_label}
                        </Badge>
                      </td>
                      <td className="py-3 px-5 font-medium text-charcoal">{c.description}</td>
                      <td className="py-3 px-5 text-right font-mono font-bold tabular-nums">
                        {formatRupiah(c.amount)}
                      </td>
                      <td className="py-3 px-5 text-right">
                        <button
                          onClick={() => deleteCostMutation.mutate(c.id)}
                          className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 transition"
                          title="Hapus"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        )}

        {/* Simulator Tab */}
        {tab === "SIMULATOR" && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            <Card className="lg:col-span-6 p-6 space-y-5">
              <div className="flex items-center justify-between">
                <div>
                  <h3 className="text-sm font-bold text-charcoal">
                    Simulator Skenario Bisnis
                  </h3>
                  <p className="text-xs text-[#5d6b5e]">
                    Geser nilai untuk melihat dampak instan ke keuntungan & harga impas.
                  </p>
                </div>
                <Badge className="bg-amber-50 text-amber-800 border-amber-200">
                  Simulasi — Belum Disimpan
                </Badge>
              </div>

              <div className="space-y-4">
                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="font-semibold">Total Biaya Operasional</span>
                    <span className="font-mono font-bold text-forest">{formatRupiah(sim.total_costs)}</span>
                  </div>
                  <input
                    type="range"
                    min={2000000}
                    max={30000000}
                    step={250000}
                    className="w-full accent-forest"
                    value={sim.total_costs}
                    onChange={(e) => setSim({ ...sim, total_costs: Number(e.target.value) })}
                  />
                </div>
                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="font-semibold">Estimasi Hasil Panen</span>
                    <span className="font-mono font-bold text-forest">{sim.expected_yield_kg} kg</span>
                  </div>
                  <input
                    type="range"
                    min={100}
                    max={2000}
                    step={25}
                    className="w-full accent-forest"
                    value={sim.expected_yield_kg}
                    onChange={(e) => setSim({ ...sim, expected_yield_kg: Number(e.target.value) })}
                  />
                </div>
                <div>
                  <div className="flex justify-between text-xs mb-1">
                    <span className="font-semibold">Harga Jual per kg</span>
                    <span className="font-mono font-bold text-forest">{formatRupiah(sim.selling_price_per_kg)}/kg</span>
                  </div>
                  <input
                    type="range"
                    min={12000}
                    max={60000}
                    step={1000}
                    className="w-full accent-agro"
                    value={sim.selling_price_per_kg}
                    onChange={(e) => setSim({ ...sim, selling_price_per_kg: Number(e.target.value) })}
                  />
                </div>
              </div>
            </Card>

            <Card className="lg:col-span-6 p-6 bg-forest text-white border-forest-700 space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-bold">Hasil Kalkulasi Deterministik Backend</h3>
                <Badge className="bg-limefresh text-forest-800 border-limefresh">
                  {simResult?.net_profit >= 0 ? "Berpotensi Untung" : "Potensi Rugi"}
                </Badge>
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-xl bg-white/10 p-3.5">
                  <div className="text-[11px] text-white/70">Harga Impas (BEP)</div>
                  <div className="text-xl font-bold tabular-nums mt-0.5">
                    {formatRupiah(simResult?.break_even_price)}/kg
                  </div>
                </div>
                <div className="rounded-xl bg-white/10 p-3.5">
                  <div className="text-[11px] text-white/70">Laba per kg</div>
                  <div className="text-xl font-bold tabular-nums mt-0.5">
                    {formatRupiah(simResult?.profit_per_kg)}
                  </div>
                </div>
                <div className="rounded-xl bg-white/10 p-3.5">
                  <div className="text-[11px] text-white/70">Pendapatan Kotor</div>
                  <div className="text-xl font-bold tabular-nums mt-0.5">
                    {formatRupiah(simResult?.gross_revenue)}
                  </div>
                </div>
                <div className="rounded-xl bg-white/10 p-3.5">
                  <div className="text-[11px] text-white/70">Estimasi Laba Bersih</div>
                  <div className="text-xl font-bold text-limefresh tabular-nums mt-0.5">
                    {formatRupiah(simResult?.net_profit)}
                  </div>
                </div>
              </div>
              <p className="text-[11px] text-white/65">
                Margin keuntungan: <strong>{simResult?.profit_margin_pct ?? 0}%</strong> • Nilai ini
                hanya simulasi dan tidak mengubah catatan keuangan tersimpan.
              </p>
            </Card>
          </div>
        )}
      </div>

      {/* Add Cost Modal */}
      <Modal
        open={openAdd}
        onClose={() => setOpenAdd(false)}
        title="Tambah Biaya Operasional"
        subtitle="Biaya akan otomatis memengaruhi perhitungan harga pokok/kg dan proyeksi laba."
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            addCostMutation.mutate({
              project_id: selectedProjectId,
              category: costForm.category,
              description: costForm.description,
              amount: Number(costForm.amount),
              expense_date: costForm.expense_date,
              notes: costForm.notes,
            });
          }}
          className="space-y-4"
        >
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Kategori Biaya</label>
              <Select
                value={costForm.category}
                onChange={(e) => setCostForm({ ...costForm, category: e.target.value })}
              >
                {CATEGORIES.map((c) => (
                  <option key={c.key} value={c.key}>
                    {c.label}
                  </option>
                ))}
              </Select>
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Tanggal</label>
              <Input
                type="date"
                required
                value={costForm.expense_date}
                onChange={(e) => setCostForm({ ...costForm, expense_date: e.target.value })}
              />
            </div>
          </div>
          <div>
            <label className="text-xs font-semibold block mb-1">Deskripsi Pengeluaran</label>
            <Input
              required
              placeholder="Contoh: Pupuk NPK susulan 2 karung"
              value={costForm.description}
              onChange={(e) => setCostForm({ ...costForm, description: e.target.value })}
            />
          </div>
          <div>
            <label className="text-xs font-semibold block mb-1">Jumlah (Rp)</label>
            <Input
              type="number"
              min="1000"
              step="1000"
              required
              placeholder="250000"
              value={costForm.amount}
              onChange={(e) => setCostForm({ ...costForm, amount: e.target.value })}
            />
          </div>
          <div>
            <label className="text-xs font-semibold block mb-1">Catatan (Opsional)</label>
            <Textarea
              rows={2}
              value={costForm.notes}
              onChange={(e) => setCostForm({ ...costForm, notes: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpenAdd(false)}>
              Batal
            </Button>
            <Button type="submit" disabled={addCostMutation.isPending}>
              {addCostMutation.isPending ? "Menyimpan..." : "Simpan Biaya"}
            </Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
