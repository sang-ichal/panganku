"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  AlertTriangle,
  ArrowLeft,
  Bot,
  Calendar,
  CheckCircle2,
  Clock,
  CloudRain,
  Plus,
} from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import {
  Badge,
  Button,
  Card,
  Input,
  Modal,
  Select,
  Skeleton,
  Textarea,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import {
  CONDITION_STYLES,
  DATA_TYPE_LABELS,
  formatDateID,
  formatRupiah,
  PROJECT_STATUS_STYLES,
} from "@/lib/utils";

export default function CultivationDetailPage() {
  return (
    <Suspense
      fallback={
        <AppShell title="Detail Proyek Budidaya">
          <div className="space-y-4">
            <Skeleton className="h-32" />
            <Skeleton className="h-64" />
          </div>
        </AppShell>
      }
    >
      <CultivationDetailContent />
    </Suspense>
  );
}

function CultivationDetailContent() {
  const searchParams = useSearchParams();
  const projectId = searchParams.get("id") || "";
  const qc = useQueryClient();

  const [openMonitor, setOpenMonitor] = useState(false);
  const [newPlantingDate, setNewPlantingDate] = useState("");
  const [resolutionNotes, setResolutionNotes] = useState<Record<string, string>>({});
  const [monForm, setMonForm] = useState({
    recorded_date: new Date().toISOString().slice(0, 10),
    growth_stage: "Pembungaan",
    plant_condition: "NORMAL",
    weather_condition: "Cerah Berawan",
    temperature_c: "28",
    humidity_pct: "74",
    pest_or_disease: "",
    yield_impact_pct: "0",
    notes: "",
  });

  const { data: project, isLoading, error } = useQuery<any>({
    queryKey: ["cultivation-detail", projectId],
    queryFn: () => apiRequest(`/cultivation/projects/${projectId}`),
    enabled: !!projectId,
  });

  const updateDateMutation = useMutation({
    mutationFn: (planting_date: string) =>
      apiRequest(`/cultivation/projects/${projectId}`, {
        method: "PATCH",
        body: JSON.stringify({ planting_date }),
      }),
    onSuccess: (res: any) => {
      toast.success(`Jadwal diperbarui! Estimasi panen baru: ${formatDateID(res.estimated_harvest_date)}.`);
      qc.invalidateQueries({ queryKey: ["cultivation-detail", projectId] });
      qc.invalidateQueries({ queryKey: ["cultivation-projects"] });
    },
    onError: (err: any) => toast.error(err?.message || "Gagal memperbarui tanggal tanam."),
  });

  const updateStageMutation = useMutation({
    mutationFn: ({ id, status }: { id: string; status: string }) =>
      apiRequest(`/cultivation/schedules/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      }),
    onSuccess: () => {
      toast.success("Status tahapan diperbarui.");
      qc.invalidateQueries({ queryKey: ["cultivation-detail", projectId] });
    },
  });

  const monitorMutation = useMutation({
    mutationFn: (payload: any) =>
      apiRequest(`/cultivation/projects/${projectId}/monitoring`, {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (res: any) => {
      toast.success(
        res.affected_pos && res.affected_pos.length > 0
          ? `Risiko tercatat! Notifikasi harga pasar, pengobatan & peringatan pembatalan PO (${res.affected_pos.join(", ")}) telah dikirim.`
          : res.estimate_updated
          ? "Perubahan monitoring tercatat! Notifikasi perhitungan ulang & saran penanganan dikirim."
          : "Catatan monitoring berhasil disimpan."
      );
      qc.invalidateQueries({ queryKey: ["cultivation-detail", projectId] });
      qc.invalidateQueries({ queryKey: ["notifications"] });
      qc.invalidateQueries({ queryKey: ["agent-approvals"] });
      setOpenMonitor(false);
    },
    onError: (err: any) => toast.error(err?.message || "Gagal menyimpan monitoring."),
  });

  const resolutionMutation = useMutation({
    mutationFn: (payload: { recordId: string; completed_stage: string; notes: string }) =>
      apiRequest(`/cultivation/monitoring/${payload.recordId}/resolution`, {
        method: "POST",
        body: JSON.stringify({
          completed_stage: payload.completed_stage,
          notes: payload.notes,
        }),
      }),
    onSuccess: (res: any) => {
      toast.success(
        res.resolution_stage === "COMPLETED"
          ? "Penanganan selesai; laba dan estimasi hasil diperbarui."
          : "Langkah tersimpan. Anda dapat melanjutkan ke tahap berikutnya."
      );
      qc.invalidateQueries({ queryKey: ["cultivation-detail", projectId] });
      qc.invalidateQueries({ queryKey: ["notifications"] });
      setResolutionNotes({});
    },
    onError: (err: any) => toast.error(err?.message || "Gagal memperbarui prosedur penanganan."),
  });

  if (!projectId) {
    return (
      <AppShell title="Detail Proyek Budidaya">
        <Card className="p-6 space-y-3">
          <p className="text-sm text-[#5d6b5e]">
            ID proyek budidaya tidak ditemukan pada alamat halaman.
          </p>
          <Link href="/cultivation">
            <Button variant="outline" size="sm">
              <ArrowLeft className="w-4 h-4" /> Kembali ke Daftar Budidaya
            </Button>
          </Link>
        </Card>
      </AppShell>
    );
  }

  if (error) {
    return (
      <AppShell title="Detail Proyek Budidaya">
        <Card className="p-6 space-y-3 border-rose-200 bg-rose-50/70">
          <p className="text-sm font-semibold text-rose-800">
            {(error as Error)?.message || "Proyek budidaya tidak ditemukan atau gagal dimuat."}
          </p>
          <Link href="/cultivation">
            <Button variant="outline" size="sm">
              <ArrowLeft className="w-4 h-4" /> Kembali ke Daftar Budidaya
            </Button>
          </Link>
        </Card>
      </AppShell>
    );
  }

  if (isLoading || !project) {
    return (
      <AppShell title="Detail Proyek Budidaya">
        <div className="space-y-4">
          <Skeleton className="h-32" />
          <Skeleton className="h-64" />
        </div>
      </AppShell>
    );
  }

  const st = PROJECT_STATUS_STYLES[project.status] || {
    label: project.status_label,
    className: "bg-slate-100 text-slate-700",
  };
  const weatherBadge = DATA_TYPE_LABELS[project.weather?.data_type || "SAMPLE"];

  return (
    <AppShell title={project.name} subtitle={`${project.farm_name} • ${project.farm_location}`}>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Link href="/cultivation">
            <Button variant="outline" size="sm">
              <ArrowLeft className="w-4 h-4" /> Kembali
            </Button>
          </Link>
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" size="sm" onClick={() => setOpenMonitor(true)}>
              <Plus className="w-4 h-4" /> Catat Monitoring
            </Button>
            <Link
              href={`/ai-assistant?project_id=${project.id}&prompt=${encodeURIComponent(
                `Analisis keuntungan, kondisi monitoring terbaru, dan estimasi panen proyek ${project.name}.`
              )}`}
            >
              <Button variant="primary" size="sm">
                <Bot className="w-4 h-4" /> Analisis AI Proyek Ini
              </Button>
            </Link>
          </div>
        </div>

        {/* Summary KPIs */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <Card className="p-4">
            <div className="text-xs text-[#637064]">Status Proyek</div>
            <div className="mt-2">
              <Badge className={st.className}>{st.label}</Badge>
            </div>
            <div className="text-xs text-[#637064] mt-2">
              Progres: <strong className="text-forest">{project.progress_percent}%</strong>
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-[#637064]">Estimasi Panen</div>
            <div className="text-lg font-extrabold text-charcoal mt-1">
              {formatDateID(project.estimated_harvest_date)}
            </div>
            <div className="text-xs text-[#637064] mt-0.5">
              Target {project.financials?.expected_yield_kg ?? project.estimated_yield_kg} kg
              {project.financials?.active_risk_count > 0 && (
                <span className="block text-amber-700">
                  Terdampak {project.financials.active_risk_count} risiko aktif
                </span>
              )}
            </div>
          </Card>
          <Card className="p-4">
            <div className="text-xs text-[#637064]">Biaya / Harga Impas</div>
            <div className="text-lg font-extrabold text-charcoal tabular-nums mt-1">
              {formatRupiah(project.financials?.break_even_price)}/kg
            </div>
            <div className="text-xs text-[#637064] mt-0.5">
              Total {formatRupiah(project.financials?.total_costs)}
            </div>
          </Card>
          <Card className="p-4 bg-forest text-white border-forest-700">
            <div className="text-xs text-white/75">Estimasi Laba Bersih</div>
            <div className="text-lg font-extrabold text-limefresh tabular-nums mt-1">
              {formatRupiah(project.financials?.net_profit)}
            </div>
            <div className="text-xs text-white/70 mt-0.5">
              Margin {project.financials?.profit_margin_pct}%
            </div>
          </Card>
        </div>

        {/* Interactive Cultivation Timeline + Date Control */}
        <Card className="p-6">
          <div className="flex flex-wrap items-center justify-between gap-4 mb-5">
            <div>
              <h2 className="text-sm font-bold text-charcoal">
                Timeline Budidaya Interaktif (8 Tahap)
              </h2>
              <p className="text-xs text-[#5d6b5e]">
                Ubah tanggal tanam untuk menghitung ulang jadwal dan perkiraan tanggal panen secara otomatis.
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Calendar className="w-4 h-4 text-forest" />
              <Input
                type="date"
                className="w-auto py-1.5 text-xs"
                value={newPlantingDate || project.planting_date || ""}
                onChange={(e) => setNewPlantingDate(e.target.value)}
              />
              <Button
                variant="outline"
                size="sm"
                disabled={!newPlantingDate || updateDateMutation.isPending}
                onClick={() => updateDateMutation.mutate(newPlantingDate)}
              >
                Perbarui Jadwal
              </Button>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
            {(project.schedules || []).map((s: any, index: number) => {
              const isDone = s.status === "COMPLETED";
              const isActive = s.status === "IN_PROGRESS";
              const previousDone = index === 0 || project.schedules
                .slice(0, index)
                .every((stage: any) => stage.status === "COMPLETED");
              const stageLocked = !previousDone && s.status !== "COMPLETED";
              return (
                <div
                  key={s.id}
                  className={`p-4 rounded-xl border transition ${
                    isDone
                      ? "bg-forest-50/70 border-forest-100"
                      : isActive
                      ? "bg-limefresh-100/70 border-limefresh-300"
                      : "bg-warmbg border-[#e3e8e0]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 mb-2">
                    <span className="text-[11px] font-mono font-bold text-forest">
                      0{s.stage_order}
                    </span>
                    {isDone ? (
                      <CheckCircle2 className="w-4 h-4 text-agro" />
                    ) : isActive ? (
                      <Clock className="w-4 h-4 text-amber-600" />
                    ) : null}
                  </div>
                  <div className="text-sm font-bold text-charcoal">{s.stage_name}</div>
                  <div className="text-[11px] text-[#5d6b5e] mt-1">
                    {formatDateID(s.planned_start_date)} – {formatDateID(s.planned_end_date)}
                  </div>
                  <div className="mt-3">
                    <select
                      className="w-full rounded-lg border border-[#d6ddd3] bg-white px-2 py-1 text-[11px] font-medium disabled:cursor-not-allowed disabled:opacity-50"
                      value={s.status}
                      disabled={stageLocked || updateStageMutation.isPending}
                      onChange={(e) =>
                        updateStageMutation.mutate({ id: s.id, status: e.target.value })
                      }
                    >
                      <option value="PENDING">Menunggu</option>
                      <option value="IN_PROGRESS" disabled={!previousDone || isDone}>Berjalan</option>
                      <option value="COMPLETED" disabled={!isActive}>Selesai</option>
                      <option value="DELAYED" disabled={!isActive}>Tertunda</option>
                    </select>
                    {stageLocked && (
                      <p className="text-[10px] text-amber-700 mt-1">Selesaikan tahap sebelumnya dahulu.</p>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </Card>

        {/* Monitoring History & Weather */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          <Card className="lg:col-span-8 p-6">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h2 className="text-sm font-bold text-charcoal">
                  Riwayat Monitoring Kondisi Tanaman
                </h2>
                <p className="text-[11px] text-[#5d6b5e]">
                  Catatan risiko akan menyesuaikan estimasi hasil panen & memberi notifikasi penyesuaian harga.
                </p>
              </div>
              <Button variant="outline" size="sm" onClick={() => setOpenMonitor(true)}>
                <Plus className="w-3.5 h-3.5" /> Tambah
              </Button>
            </div>
            <div className="space-y-3">
              {(project.monitoring_records || []).length === 0 ? (
                <p className="text-xs text-[#637064] py-4">
                  Belum ada laporan monitoring untuk proyek ini.
                </p>
              ) : (
                project.monitoring_records.map((m: any) => {
                  const cs = CONDITION_STYLES[m.plant_condition] || CONDITION_STYLES.NORMAL;
                  return (
                    <div
                      key={m.id}
                      className="p-4 rounded-xl border border-[#e6ebe4] bg-warmbg/50 space-y-2"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <span className="text-xs font-bold text-charcoal">
                            {formatDateID(m.recorded_date)}
                          </span>
                          <span className="text-xs text-[#637064]">• Fase {m.growth_stage}</span>
                        </div>
                        <Badge className={cs.className}>{cs.label}</Badge>
                      </div>
                      {m.pest_or_disease && (
                        <div className="flex items-start gap-2 text-xs text-rose-800 bg-rose-50 border border-rose-200 rounded-lg p-2.5">
                          <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                          <span>{m.pest_or_disease}</span>
                        </div>
                      )}
                      {m.notes && <p className="text-xs text-[#4c5b4e]">{m.notes}</p>}
                      {m.recommended_action && (
                        <p className="text-[11px] text-forest bg-forest-50 border border-forest-100 rounded-lg p-2.5">
                          <strong>Saran awal:</strong> {m.recommended_action}
                        </p>
                      )}
                      {["CHECK", "TREATMENT", "RECHECK"].includes(m.resolution_stage) && (
                        <div className="p-3 rounded-xl border border-amber-200 bg-amber-50/80 space-y-3">
                          <div className="flex items-center justify-between gap-2">
                            <strong className="text-xs text-amber-950">Prosedur penanganan bertahap</strong>
                            <Badge className="bg-white text-amber-900 border-amber-200">
                              {m.resolution_stage === "CHECK" ? "1. Pengecekan" : m.resolution_stage === "TREATMENT" ? "2. Pengobatan" : "3. Cek ulang"}
                            </Badge>
                          </div>
                          <div className="grid grid-cols-3 gap-1.5 text-[10px]">
                            {[
                              ["CHECK", "Pengecekan"],
                              ["TREATMENT", "Pengobatan"],
                              ["RECHECK", "Pengecekan ulang"],
                            ].map(([stage, label]) => {
                              const completed = (m.resolution_history || []).some((item: any) => item.stage === stage);
                              const current = m.resolution_stage === stage;
                              return (
                                <div key={stage} className={`rounded-lg px-2 py-1.5 text-center font-semibold ${completed ? "bg-limefresh text-forest-800" : current ? "bg-white text-amber-900 ring-1 ring-amber-300" : "bg-white/60 text-slate-500"}`}>
                                  {label}
                                </div>
                              );
                            })}
                          </div>
                          <Textarea
                            rows={2}
                            placeholder="Catatan hasil langkah ini wajib diisi..."
                            value={resolutionNotes[m.id] || ""}
                            onChange={(e) => setResolutionNotes({ ...resolutionNotes, [m.id]: e.target.value })}
                          />
                          <Button
                            variant="primary"
                            size="sm"
                            disabled={resolutionMutation.isPending || (resolutionNotes[m.id] || "").trim().length < 2}
                            onClick={() => resolutionMutation.mutate({
                              recordId: m.id,
                              completed_stage: m.resolution_stage,
                              notes: (resolutionNotes[m.id] || "").trim(),
                            })}
                          >
                            Selesaikan langkah aktif
                          </Button>
                        </div>
                      )}
                      {(m.resolution_history || []).length > 0 && (
                        <div className="space-y-1 text-[10px] text-[#5d6b5e]">
                          {(m.resolution_history || []).map((step: any) => (
                            <p key={`${m.id}-${step.stage}`}>
                              <strong>{step.stage === "CHECK" ? "Pengecekan" : step.stage === "TREATMENT" ? "Pengobatan" : "Cek ulang"}:</strong> {step.notes}
                            </p>
                          ))}
                        </div>
                      )}
                    </div>
                  );
                })
              )}
            </div>
          </Card>

          <div className="lg:col-span-4 space-y-5">
            <Card className="p-5 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-sm font-bold flex items-center gap-2">
                  <CloudRain className="w-4 h-4 text-agro" /> Cuaca Terkini
                </span>
                <Badge className={weatherBadge.className}>{weatherBadge.label}</Badge>
              </div>
              <div className="text-3xl font-extrabold text-forest tabular-nums">
                {project.weather?.temperature_c}°C
              </div>
              <div className="text-xs font-semibold">{project.weather?.condition}</div>
              <p className="text-xs text-[#5d6b5e] leading-relaxed">
                {project.weather?.advisory}
              </p>
              <div className="text-[10px] text-[#758476] border-t pt-2">
                {project.weather?.source}
              </div>
            </Card>

            <Card className="p-5 space-y-3">
              <h3 className="text-sm font-bold">Riwayat Estimasi Panen</h3>
              <div className="space-y-2">
                {(project.harvest_estimates || []).slice(0, 4).map((e: any) => (
                  <div key={e.id} className="text-xs p-2.5 rounded-lg bg-warmbg border border-[#e6ebe4]">
                    <div className="flex justify-between font-bold text-charcoal">
                      <span>{e.estimated_yield_kg} kg</span>
                      <span className="text-forest">{formatRupiah(e.estimated_profit)}</span>
                    </div>
                    <div className="text-[11px] text-[#637064] mt-0.5">{e.reason}</div>
                  </div>
                ))}
              </div>
            </Card>
          </div>
        </div>
      </div>

      {/* Monitoring Modal */}
      <Modal
        open={openMonitor}
        onClose={() => setOpenMonitor(false)}
        title="Catat Laporan Monitoring Tanaman"
        subtitle="Untuk mengaktifkan kembali status risiko, buat catatan baru dan pilih 'Perlu Perhatian' atau 'Potensi Risiko'. Catatan lama tetap tersimpan."
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            monitorMutation.mutate({
              ...monForm,
              temperature_c: Number(monForm.temperature_c),
              humidity_pct: Number(monForm.humidity_pct),
              yield_impact_pct:
                monForm.plant_condition === "POTENTIAL_RISK"
                  ? Number(monForm.yield_impact_pct || -10)
                  : Number(monForm.yield_impact_pct || 0),
            });
          }}
          className="space-y-4"
        >
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Tanggal</label>
              <Input
                type="date"
                required
                value={monForm.recorded_date}
                onChange={(e) => setMonForm({ ...monForm, recorded_date: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Fase Pertumbuhan</label>
              <Select
                value={monForm.growth_stage}
                onChange={(e) => setMonForm({ ...monForm, growth_stage: e.target.value })}
              >
                <option value="Vegetatif">Vegetatif</option>
                <option value="Pembungaan">Pembungaan</option>
                <option value="Pembuahan">Pembuahan</option>
                <option value="Menjelang Panen">Menjelang Panen</option>
              </Select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Kondisi Umum</label>
              <Select
                value={monForm.plant_condition}
                onChange={(e) =>
                  setMonForm({
                    ...monForm,
                    plant_condition: e.target.value,
                    yield_impact_pct:
                      e.target.value === "POTENTIAL_RISK"
                        ? "-12"
                        : e.target.value === "NEEDS_ATTENTION"
                        ? "-5"
                        : "0",
                  })
                }
              >
                <option value="NORMAL">Normal</option>
                <option value="NEEDS_ATTENTION">Perlu Perhatian</option>
                <option value="POTENTIAL_RISK">Potensi Risiko</option>
              </Select>
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Dampak Estimasi (%)</label>
              <Input
                type="number"
                value={monForm.yield_impact_pct}
                onChange={(e) => setMonForm({ ...monForm, yield_impact_pct: e.target.value })}
              />
              <p className="text-[10px] text-[#637064] mt-1">
                Nilai negatif mengurangi estimasi hasil. Default: -5% untuk perhatian, -12% untuk potensi risiko.
              </p>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Suhu (°C)</label>
              <Input
                type="number"
                value={monForm.temperature_c}
                onChange={(e) => setMonForm({ ...monForm, temperature_c: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Kelembapan (%)</label>
              <Input
                type="number"
                value={monForm.humidity_pct}
                onChange={(e) => setMonForm({ ...monForm, humidity_pct: e.target.value })}
              />
            </div>
          </div>
          <div>
            <label className="text-xs font-semibold block mb-1">
              Observasi Hama / Hambatan (Opsional)
            </label>
            <Input
              placeholder="Contoh: indikasi bercak daun pada sisi barat lahan"
              value={monForm.pest_or_disease}
              onChange={(e) => setMonForm({ ...monForm, pest_or_disease: e.target.value })}
            />
          </div>
          <div>
            <label className="text-xs font-semibold block mb-1">Catatan Tambahan</label>
            <Textarea
              rows={2}
              value={monForm.notes}
              onChange={(e) => setMonForm({ ...monForm, notes: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpenMonitor(false)}>
              Batal
            </Button>
            <Button type="submit" disabled={monitorMutation.isPending}>
              {monitorMutation.isPending ? "Menyimpan..." : "Simpan Monitoring"}
            </Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
