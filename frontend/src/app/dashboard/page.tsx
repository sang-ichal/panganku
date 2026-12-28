"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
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
import {
  ArrowUpRight,
  Bot,
  ClipboardList,
  CloudRain,
  LocateFixed,
  MapPin,
  ShieldAlert,
  Sprout,
  TrendingUp,
  Truck,
  Wallet,
} from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { Badge, Button, Card, Skeleton } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/auth-store";
import {
  DATA_TYPE_LABELS,
  formatDateID,
  formatRupiah,
  PO_STATUS_STYLES,
  PROJECT_STATUS_STYLES,
} from "@/lib/utils";

export default function DashboardPage() {
  const user = useAuthStore((s) => s.user);
  const { data, isLoading, error } = useQuery<any>({
    queryKey: ["dashboard-summary"],
    queryFn: () => apiRequest("/dashboard/summary"),
    enabled: !!user,
  });

  return (
    <AppShell
      title={`Selamat datang kembali, ${user?.full_name || "Pengguna"}`}
      subtitle="Berikut perkembangan kegiatan bisnis pertanian Anda hari ini."
    >
      {isLoading ? (
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
            {[...Array(6)].map((_, i) => (
              <Skeleton key={i} className="h-28" />
            ))}
          </div>
          <Skeleton className="h-72" />
        </div>
      ) : error ? (
        <Card className="p-6 text-rose-700 bg-rose-50 border-rose-200 text-sm">
          Gagal memuat data dashboard. Pastikan backend API berjalan dan coba muat ulang.
        </Card>
      ) : data?.role === "BUYER" ? (
        <BuyerDashboard data={data} />
      ) : (
        <FarmerDashboard data={data} />
      )}
    </AppShell>
  );
}

function FarmerDashboard({ data }: { data: any }) {
  const qc = useQueryClient();
  const [gpsLoading, setGpsLoading] = useState(false);
  const [gpsTracking, setGpsTracking] = useState(false);
  const gpsWatchId = useRef<number | null>(null);
  const gpsUpdateInFlight = useRef(false);
  const lastGpsSentAt = useRef(0);
  const gpsStartNotified = useRef(false);

  useEffect(
    () => () => {
      if (gpsWatchId.current !== null && navigator.geolocation) {
        navigator.geolocation.clearWatch(gpsWatchId.current);
      }
    },
    []
  );

  const handleToggleGps = () => {
    if (gpsTracking) {
      if (gpsWatchId.current !== null) navigator.geolocation.clearWatch(gpsWatchId.current);
      gpsWatchId.current = null;
      gpsStartNotified.current = false;
      setGpsTracking(false);
      toast.success("Pelacakan GPS dihentikan. Lokasi terakhir tetap tersimpan.");
      return;
    }
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      toast.error("Browser Anda tidak mendukung deteksi GPS.");
      return;
    }
    setGpsLoading(true);
    gpsWatchId.current = navigator.geolocation.watchPosition(
      async (pos) => {
        if (gpsUpdateInFlight.current || Date.now() - lastGpsSentAt.current < 15_000) return;
        gpsUpdateInFlight.current = true;
        lastGpsSentAt.current = Date.now();
        try {
          const { latitude, longitude } = pos.coords;
          const res: any = await apiRequest("/farms/gps", {
            method: "POST",
            body: JSON.stringify({ latitude, longitude }),
          });
          if (!gpsStartNotified.current) {
            toast.success(`GPS aktif untuk ${res.weather?.location || "lokasi lahan"}; posisi diperbarui otomatis.`);
            gpsStartNotified.current = true;
          }
          qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
        } catch (err: any) {
          toast.error(err?.message || "Gagal memperbarui lokasi GPS.");
          if (gpsWatchId.current !== null) navigator.geolocation.clearWatch(gpsWatchId.current);
          gpsWatchId.current = null;
          setGpsTracking(false);
          gpsStartNotified.current = false;
        } finally {
          setGpsLoading(false);
          gpsUpdateInFlight.current = false;
        }
      },
      (error) => {
        setGpsLoading(false);
        if (gpsWatchId.current !== null) navigator.geolocation.clearWatch(gpsWatchId.current);
        gpsWatchId.current = null;
        setGpsTracking(false);
        gpsStartNotified.current = false;
        toast.error(
          error.code === error.PERMISSION_DENIED
            ? "Izin lokasi GPS ditolak. Izinkan akses lokasi di browser Anda."
            : "Gagal membaca lokasi GPS. Pastikan layanan lokasi perangkat aktif."
        );
      },
      { enableHighAccuracy: true, maximumAge: 10_000, timeout: 20_000 }
    );
    setGpsTracking(true);
  };

  const kpis = data.kpis;
  const kpiCards = [
    {
      label: "Total Lahan Aktif",
      value: `${kpis.total_active_land_ha} ha`,
      desc: "Luas lahan produktif terdaftar.",
      href: "/cultivation",
      icon: MapPin,
    },
    {
      label: "Proyek Budidaya Aktif",
      value: String(kpis.active_projects_count),
      desc: "Proyek yang sedang berjalan musim ini.",
      href: "/cultivation",
      icon: Sprout,
    },
    {
      label: "Total Biaya Operasional",
      value: formatRupiah(kpis.total_operational_costs),
      desc: "Akumulasi seluruh pengeluaran tercatat.",
      href: "/finances",
      icon: Wallet,
    },
    {
      label: "Estimasi Pendapatan",
      value: formatRupiah(kpis.estimated_revenue),
      desc: "Proyeksi kotor dari target & hasil panen.",
      href: "/finances",
      icon: TrendingUp,
    },
    {
      label: "Estimasi Keuntungan Bersih",
      value: formatRupiah(kpis.estimated_net_profit),
      desc: "Perkiraan pendapatan dikurangi seluruh biaya.",
      href: "/reports",
      icon: TrendingUp,
      highlight: true,
    },
    {
      label: "Purchase Order Aktif",
      value: String(kpis.active_po_count),
      desc: "Penawaran, negosiasi, dan kontrak berjalan.",
      href: "/purchase-orders",
      icon: ClipboardList,
    },
  ];

  const weatherBadge = DATA_TYPE_LABELS[data.weather?.data_type || "SAMPLE"];

  return (
    <div className="space-y-6">
      {/* Pending Approval Alert */}
      {data.pending_approvals_count > 0 && (
        <Card className="p-4 bg-amber-50 border-amber-200 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <ShieldAlert className="w-5 h-5 text-amber-700 shrink-0" />
            <div className="text-xs sm:text-sm text-amber-900">
              Ada <strong>{data.pending_approvals_count} permintaan persetujuan AI</strong> yang
              menunggu keputusan Anda sebelum dieksekusi ke database.
            </div>
          </div>
          <Link href="/ai-assistant">
            <Button variant="primary" size="sm">Tinjau Sekarang</Button>
          </Link>
        </Card>
      )}

      {/* 6 KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-3 gap-4">
        {kpiCards.map((c) => {
          const Icon = c.icon;
          return (
            <Link key={c.label} href={c.href}>
              <Card
                className={`p-5 h-full transition hover:border-agro/60 hover:-translate-y-0.5 ${
                  c.highlight ? "bg-forest text-white border-forest-700" : ""
                }`}
              >
                <div className="flex items-start justify-between">
                  <div
                    className={`w-10 h-10 rounded-xl flex items-center justify-center ${
                      c.highlight
                        ? "bg-limefresh text-forest-800"
                        : "bg-forest-50 text-forest"
                    }`}
                  >
                    <Icon className="w-5 h-5" />
                  </div>
                  <ArrowUpRight
                    className={`w-4 h-4 ${
                      c.highlight ? "text-white/60" : "text-[#8a988a]"
                    }`}
                  />
                </div>
                <div
                  className={`text-xs font-medium mt-3 ${
                    c.highlight ? "text-white/75" : "text-[#5d6b5e]"
                  }`}
                >
                  {c.label}
                </div>
                <div className="text-2xl font-extrabold tabular-nums mt-0.5 tracking-tight">
                  {c.value}
                </div>
                <div
                  className={`text-[11px] mt-1 ${
                    c.highlight ? "text-white/65" : "text-[#758476]"
                  }`}
                >
                  {c.desc}
                </div>
              </Card>
            </Link>
          );
        })}
      </div>

      {/* Main Chart + Weather Card */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Card className="lg:col-span-8 p-6">
          <div className="flex items-center justify-between mb-4">
            <div>
              <h2 className="text-sm font-bold text-charcoal">
                Perbandingan Biaya vs Pendapatan per Proyek
              </h2>
              <p className="text-xs text-[#5d6b5e]">
                Dihitung langsung dari catatan biaya operasional dan proyeksi panen.
              </p>
            </div>
            <Link href="/finances">
              <Button variant="outline" size="sm">Kelola Biaya</Button>
            </Link>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.finance_chart || []}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e9ede7" />
                <XAxis dataKey="name" tick={{ fontSize: 12, fill: "#4c5b4e" }} />
                <YAxis
                  tick={{ fontSize: 11, fill: "#637064" }}
                  tickFormatter={(v) => `${Math.round(v / 1_000_000)}jt`}
                />
                <Tooltip
                  formatter={(value: any) => formatRupiah(Number(value))}
                  contentStyle={{ borderRadius: 12, borderColor: "#dce3d9", fontSize: 12 }}
                />
                <Bar dataKey="biaya" name="Biaya Operasional" fill="#A8C96A" radius={[6, 6, 0, 0]} />
                <Bar dataKey="pendapatan" name="Estimasi Pendapatan" fill="#174B35" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card className="lg:col-span-4 p-6 flex flex-col justify-between">
          <div>
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <CloudRain className="w-5 h-5 text-agro" />
                <h2 className="text-sm font-bold text-charcoal">Cuaca Lahan</h2>
              </div>
              <Badge className={weatherBadge.className}>{weatherBadge.label}</Badge>
            </div>
            <div className="text-xs text-[#5d6b5e] mt-1">{data.weather?.location}</div>
            <div className="flex items-end gap-3 mt-4">
              <div className="text-4xl font-extrabold text-forest tabular-nums">
                {data.weather?.temperature_c}°C
              </div>
              <div className="text-xs text-[#5d6b5e] pb-1">
                Kelembapan {data.weather?.humidity_pct}%
              </div>
            </div>
            <div className="text-xs font-semibold text-charcoal mt-2">
              {data.weather?.condition}
            </div>
            <p className="text-xs text-[#4f5e50] leading-relaxed mt-2 bg-white/60 p-3 rounded-xl border border-white/80">
              {data.weather?.advisory}
            </p>
            <Button
              variant="outline"
              size="sm"
              className="w-full mt-3"
              onClick={handleToggleGps}
              disabled={gpsLoading && !gpsTracking}
            >
              <LocateFixed className="w-3.5 h-3.5 text-forest" />
              {gpsLoading
                ? "Mendeteksi GPS..."
                : gpsTracking
                ? "Hentikan Pelacakan GPS"
                : "Aktifkan Pelacakan GPS Real-Time"}
            </Button>
          </div>
          <div className="mt-3 pt-2.5 border-t border-[#e0e6dd] space-y-0.5 text-[10px] text-[#6a796b]">
            {data.weather?.latitude && data.weather?.longitude && (
              <div className="font-mono">
                GPS: {Number(data.weather.latitude).toFixed(4)}, {Number(data.weather.longitude).toFixed(4)}
              </div>
            )}
            <div className="truncate">{data.weather?.source}</div>
          </div>
        </Card>
      </div>

      {/* Bottom Row: Active Projects & POs */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-5">
        <Card className="p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-bold text-charcoal">Proyek Budidaya Anda</h2>
            <Link href="/cultivation" className="text-xs font-semibold text-forest hover:underline">
              Lihat Semua
            </Link>
          </div>
          <div className="space-y-3">
            {(data.projects || []).slice(0, 3).map((p: any) => {
              const st = PROJECT_STATUS_STYLES[p.status] || { label: p.status_label, className: "bg-slate-100 text-slate-700" };
              return (
                <Link
                  key={p.id}
                  href={`/cultivation/detail?id=${p.id}`}
                  className="block p-3.5 rounded-xl border border-[#e6ebe4] hover:border-agro/50 transition"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="min-w-0">
                      <div className="text-sm font-bold text-charcoal truncate">{p.name}</div>
                      <div className="text-xs text-[#5d6b5e] mt-0.5">
                        {p.area_hectares} ha • Est. Panen {formatDateID(p.estimated_harvest_date)}
                      </div>
                    </div>
                    <Badge className={st.className}>{st.label}</Badge>
                  </div>
                  <div className="mt-2.5 flex items-center gap-3">
                    <div className="flex-1 h-2 bg-mutedbg rounded-full overflow-hidden">
                      <div
                        className="h-full bg-agro rounded-full transition-all"
                        style={{ width: `${p.progress_percent}%` }}
                      />
                    </div>
                    <span className="text-[11px] font-mono font-semibold text-forest">
                      {p.progress_percent}%
                    </span>
                  </div>
                </Link>
              );
            })}
          </div>
        </Card>

        <Card className="p-6">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-bold text-charcoal">Purchase Order Terbaru</h2>
            <Link href="/purchase-orders" className="text-xs font-semibold text-forest hover:underline">
              Kelola PO
            </Link>
          </div>
          <div className="space-y-3">
            {(data.active_pos || []).map((po: any) => {
              const st = PO_STATUS_STYLES[po.status] || { label: po.status_label, className: "bg-slate-100" };
              return (
                <div
                  key={po.id}
                  className="p-3.5 rounded-xl border border-[#e6ebe4] flex items-center justify-between gap-3"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-forest">{po.po_number}</span>
                      <Badge className={st.className}>{st.label}</Badge>
                    </div>
                    <div className="text-xs text-[#5d6b5e] mt-1 truncate">
                      {po.commodity} • {po.quantity_kg} kg @ {formatRupiah(po.offered_price_per_kg)}/kg
                    </div>
                  </div>
                  <Link
                    href={`/ai-assistant?po_id=${po.id}&prompt=${encodeURIComponent(
                      `Analisis apakah harga ${po.po_number} (${po.commodity} ${po.quantity_kg} kg @ ${formatRupiah(po.offered_price_per_kg)}/kg) menguntungkan dan berikan rekomendasi.`
                    )}`}
                  >
                    <Button variant="outline" size="sm">
                      <Bot className="w-3.5 h-3.5" />
                      Analisis AI
                    </Button>
                  </Link>
                </div>
              );
            })}
          </div>
        </Card>
      </div>
    </div>
  );
}

function BuyerDashboard({ data }: { data: any }) {
  const k = data.kpis;
  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {[
          { label: "Total PO Dibuat", value: k.total_po, icon: ClipboardList },
          { label: "PO Aktif", value: k.active_po_count, icon: TrendingUp },
          { label: "Pengiriman Berjalan", value: k.pending_deliveries, icon: Truck },
          { label: "Nilai Komitmen", value: formatRupiah(k.total_purchase_value), icon: Wallet },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <Card key={item.label} className="p-5">
              <div className="w-9 h-9 rounded-xl bg-forest-50 text-forest flex items-center justify-center">
                <Icon className="w-5 h-5" />
              </div>
              <div className="text-xs text-[#5d6b5e] mt-3">{item.label}</div>
              <div className="text-2xl font-extrabold text-charcoal tabular-nums mt-0.5">
                {item.value}
              </div>
            </Card>
          );
        })}
      </div>

      <Card className="p-6">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-sm font-bold text-charcoal">Daftar Purchase Order Anda</h2>
          <Link href="/marketplace">
            <Button variant="primary" size="sm">Buat PO Baru</Button>
          </Link>
        </div>
        <div className="space-y-3">
          {(data.recent_pos || []).map((po: any) => {
            const st = PO_STATUS_STYLES[po.status] || { label: po.status_label, className: "bg-slate-100" };
            return (
              <div key={po.id} className="p-3.5 rounded-xl border border-[#e6ebe4] flex flex-wrap items-center justify-between gap-2">
                <div>
                  <div className="font-mono text-xs font-bold text-forest">{po.po_number}</div>
                  <div className="text-xs text-[#5d6b5e] mt-0.5">
                    {po.commodity} • {po.quantity_kg} kg @ {formatRupiah(po.offered_price_per_kg)}/kg
                  </div>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm font-bold tabular-nums">{formatRupiah(po.total_value)}</span>
                  <Badge className={st.className}>{st.label}</Badge>
                </div>
              </div>
            );
          })}
        </div>
      </Card>
    </div>
  );
}
