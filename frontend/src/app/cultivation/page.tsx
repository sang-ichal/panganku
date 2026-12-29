"use client";

import Link from "next/link";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { ArrowRight, Calendar, MapPin, Plus, Sprout } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Select,
  Skeleton,
  Textarea,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/auth-store";
import {
  formatDateID,
  formatRupiah,
  INDONESIAN_COMMODITIES,
  PROJECT_STATUS_STYLES,
} from "@/lib/utils";

const FILTERS = [
  { key: "ALL", label: "Semua" },
  { key: "ACTIVE", label: "Aktif" },
  { key: "PLANNING", label: "Perencanaan" },
  { key: "NEAR_HARVEST", label: "Menjelang Panen" },
  { key: "ISSUE_DETECTED", label: "Perlu Perhatian" },
  { key: "COMPLETED", label: "Selesai" },
];

export default function CultivationPage() {
  const user = useAuthStore((s) => s.user);
  const qc = useQueryClient();
  const [filter, setFilter] = useState("ALL");
  const [openCreate, setOpenCreate] = useState(false);
  const [form, setForm] = useState({
    name: "",
    commodity: "Cabai Merah Keriting",
    variety: "Lado F1",
    area_hectares: "0.5",
    planting_date: new Date().toISOString().slice(0, 10),
    estimated_yield_kg: "400",
    target_price_per_kg: "26000",
    notes: "",
  });

  const { data: projects = [], isLoading, error } = useQuery<any[]>({
    queryKey: ["cultivation-projects", filter],
    queryFn: () => apiRequest(`/cultivation/projects?status=${filter}`),
    enabled: !!user,
  });

  const createMutation = useMutation({
    mutationFn: (payload: any) =>
      apiRequest("/cultivation/projects", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: () => {
      toast.success("Proyek budidaya baru berhasil dibuat beserta 8 tahap jadwal tanam!");
      qc.invalidateQueries({ queryKey: ["cultivation-projects"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      setOpenCreate(false);
      setForm({ ...form, name: "", notes: "" });
    },
    onError: (err: any) => toast.error(err?.message || "Gagal membuat proyek."),
  });

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.name.trim()) {
      toast.error("Nama proyek wajib diisi.");
      return;
    }
    createMutation.mutate({
      ...form,
      area_hectares: Number(form.area_hectares),
      estimated_yield_kg: Number(form.estimated_yield_kg),
      target_price_per_kg: Number(form.target_price_per_kg),
    });
  };

  return (
    <AppShell
      title="Manajemen Budidaya"
      subtitle="Pantau progres tanam, jadwal panen, monitoring tanaman, dan keterkaitan Purchase Order."
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-2">
            {FILTERS.map((f) => (
              <button
                key={f.key}
                onClick={() => setFilter(f.key)}
                className={`px-3.5 py-1.5 rounded-full text-xs font-semibold border transition ${
                  filter === f.key
                    ? "bg-forest text-white border-forest"
                    : "bg-white text-charcoal border-[#d6ddd3] hover:bg-mutedbg/60"
                }`}
              >
                {f.label}
              </button>
            ))}
          </div>
          <Button variant="primary" size="sm" onClick={() => setOpenCreate(true)}>
            <Plus className="w-4 h-4" />
            Proyek Baru
          </Button>
        </div>

        {isLoading ? (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            <Skeleton className="h-64" />
            <Skeleton className="h-64" />
            <Skeleton className="h-64" />
          </div>
        ) : error ? (
          <Card className="p-6 text-rose-700 bg-rose-50 border-rose-200 text-sm">
            {(error as Error)?.message || "Gagal memuat data proyek budidaya. Coba muat ulang halaman."}
          </Card>
        ) : projects.length === 0 ? (
          <EmptyState
            icon={Sprout}
            title="Belum ada proyek pada filter ini"
            description="Buat proyek budidaya baru untuk mulai merencanakan biaya, jadwal tanam, dan estimasi panen."
            action={
              <Button variant="primary" onClick={() => setOpenCreate(true)}>
                <Plus className="w-4 h-4" /> Tambah Proyek
              </Button>
            }
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-5">
            {projects.map((p) => {
              const st = PROJECT_STATUS_STYLES[p.status] || {
                label: p.status_label,
                className: "bg-slate-100 text-slate-700",
              };
              return (
                <Card
                  key={p.id}
                  className="overflow-hidden flex flex-col hover:border-agro/60 transition"
                >
                  <div className="bg-gradient-to-br from-forest to-agro p-5 text-white relative">
                    <div className="flex items-start justify-between gap-2">
                      <Badge className="bg-white/15 border-white/25 text-white">
                        {p.commodity}
                      </Badge>
                      <Badge className={st.className}>{st.label}</Badge>
                    </div>
                    <h3 className="text-base font-bold mt-4 leading-snug">{p.name}</h3>
                    <div className="flex items-center gap-1.5 text-xs text-white/80 mt-1">
                      <MapPin className="w-3.5 h-3.5" />
                      <span className="truncate">{p.farm_location}</span>
                    </div>
                  </div>

                  <div className="p-5 flex-1 flex flex-col justify-between space-y-4">
                    <div className="grid grid-cols-2 gap-3 text-xs">
                      <div>
                        <span className="text-[#637064] block">Luas Lahan</span>
                        <span className="font-bold text-charcoal">{p.area_hectares} ha</span>
                      </div>
                      <div>
                        <span className="text-[#637064] block">Est. Hasil Panen</span>
                        <span className="font-bold text-charcoal">
                          {p.actual_yield_kg || p.estimated_yield_kg} kg
                        </span>
                      </div>
                      <div>
                        <span className="text-[#637064] block flex items-center gap-1">
                          <Calendar className="w-3 h-3" /> Tanam
                        </span>
                        <span className="font-semibold text-charcoal">
                          {formatDateID(p.planting_date)}
                        </span>
                      </div>
                      <div>
                        <span className="text-[#637064] block">Est. Panen</span>
                        <span className="font-semibold text-charcoal">
                          {formatDateID(p.estimated_harvest_date)}
                        </span>
                      </div>
                    </div>

                    <div>
                      <div className="flex justify-between text-[11px] mb-1">
                        <span className="text-[#637064] font-medium">Progres Budidaya</span>
                        <span className="font-mono font-bold text-forest">
                          {p.progress_percent}%
                        </span>
                      </div>
                      <div className="h-2 bg-mutedbg rounded-full overflow-hidden">
                        <div
                          className="h-full bg-agro rounded-full transition-all"
                          style={{ width: `${p.progress_percent}%` }}
                        />
                      </div>
                    </div>

                    <div className="flex items-center justify-between pt-3 border-t border-[#e8ece5] text-xs">
                      <div>
                        <span className="text-[#637064] block">Est. Laba Bersih</span>
                        <span className="font-bold text-forest tabular-nums">
                          {formatRupiah(p.estimated_profit)}
                        </span>
                      </div>
                      <Link href={`/cultivation/detail?id=${p.id}`}>
                        <Button variant="outline" size="sm">
                          Detail <ArrowRight className="w-3.5 h-3.5" />
                        </Button>
                      </Link>
                    </div>
                  </div>
                </Card>
              );
            })}
          </div>
        )}
      </div>

      <Modal
        open={openCreate}
        onClose={() => setOpenCreate(false)}
        title="Buat Proyek Budidaya Baru"
        subtitle="Sistem otomatis membuat 8 tahap jadwal tanam berdasarkan tanggal tanam Anda."
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="text-xs font-semibold block mb-1">Nama Proyek</label>
            <Input
              required
              placeholder="Contoh: Cabai Merah Keriting — Blok Cempaka"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Komoditas</label>
              <Select
                value={form.commodity}
                onChange={(e) => setForm({ ...form, commodity: e.target.value })}
              >
                {INDONESIAN_COMMODITIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </Select>
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Varietas</label>
              <Input
                value={form.variety}
                onChange={(e) => setForm({ ...form, variety: e.target.value })}
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Luas Lahan (ha)</label>
              <Input
                type="number"
                step="0.05"
                min="0.05"
                required
                value={form.area_hectares}
                onChange={(e) => setForm({ ...form, area_hectares: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Tanggal Tanam</label>
              <Input
                type="date"
                required
                value={form.planting_date}
                onChange={(e) => setForm({ ...form, planting_date: e.target.value })}
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Estimasi Hasil (kg)</label>
              <Input
                type="number"
                min="10"
                required
                value={form.estimated_yield_kg}
                onChange={(e) => setForm({ ...form, estimated_yield_kg: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Target Harga Jual (Rp/kg)</label>
              <Input
                type="number"
                min="1000"
                step="1000"
                required
                value={form.target_price_per_kg}
                onChange={(e) => setForm({ ...form, target_price_per_kg: e.target.value })}
              />
            </div>
          </div>
          <div>
            <label className="text-xs font-semibold block mb-1">Catatan (Opsional)</label>
            <Textarea
              rows={2}
              value={form.notes}
              onChange={(e) => setForm({ ...form, notes: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button type="button" variant="outline" onClick={() => setOpenCreate(false)}>
              Batal
            </Button>
            <Button type="submit" disabled={createMutation.isPending}>
              {createMutation.isPending ? "Menyimpan..." : "Simpan Proyek"}
            </Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
