"use client";

import Link from "next/link";
import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Bot,
  Calendar,
  MapPin,
  Plus,
  Search,
  Store,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import {
  Badge,
  Button,
  Card,
  EmptyState,
  Input,
  Modal,
  Select,
  Textarea,
} from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/auth-store";
import {
  DATA_TYPE_LABELS,
  formatDateID,
  formatRupiah,
  INDONESIAN_COMMODITIES,
  PO_STATUS_STYLES,
} from "@/lib/utils";

export default function MarketplacePage() {
  const user = useAuthStore((s) => s.user);
  const qc = useQueryClient();
  const [search, setSearch] = useState("");
  const [commodity, setCommodity] = useState("ALL");
  const [sort, setSort] = useState("newest");
  const [openCreate, setOpenCreate] = useState(false);

  const [poForm, setPoForm] = useState({
    commodity: "Cabai Merah Keriting",
    variety: "Lado F1",
    quantity_kg: "500",
    offered_price_per_kg: "26000",
    delivery_location: "Pasar Induk Kramat Jati, Jakarta Timur",
    delivery_latitude: "-6.2718",
    delivery_longitude: "106.8660",
    delivery_method: "GoSend Box / Ekspedisi Instan Agro",
    expected_delivery_date: "",
    notes: "",
  });

  const { data: prices = [] } = useQuery<any[]>({
    queryKey: ["market-prices"],
    queryFn: () => apiRequest("/market/prices"),
  });

  const { data: offers = [], isLoading } = useQuery<any[]>({
    queryKey: ["marketplace-offers", search, commodity, sort],
    queryFn: () =>
      apiRequest(
        `/market/offers?search=${encodeURIComponent(search)}&commodity=${encodeURIComponent(
          commodity
        )}&sort=${sort}`
      ),
  });

  const createPoMutation = useMutation({
    mutationFn: (payload: any) =>
      apiRequest(user?.role === "BUYER" ? "/purchase-orders" : "/market/seller-offer", {
        method: "POST",
        body: JSON.stringify(payload),
      }),
    onSuccess: (res: any) => {
      toast.success(
        user?.role === "BUYER"
          ? `Purchase Order ${res.po_number} berhasil diterbitkan!`
          : `Penawaran terbuka ${res.po_number} berhasil tayang untuk seluruh penjual & pembeli!`
      );
      qc.invalidateQueries({ queryKey: ["marketplace-offers"] });
      qc.invalidateQueries({ queryKey: ["purchase-orders"] });
      setOpenCreate(false);
    },
    onError: (err: any) => toast.error(err?.message || "Gagal membuat penawaran."),
  });

  const latestPrices = prices.filter((p) => p.data_type !== "HISTORICAL").slice(0, 12);

  return (
    <AppShell
      title="Marketplace & Harga Pasar"
      subtitle="Pantau referensi harga pasar dan kelola permintaan pembelian langsung dari distributor."
    >
      <div className="space-y-6">
        {/* Market Price Reference Ticker */}
        <section>
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-bold text-charcoal">
              Referensi Harga Pasar Terbaru
            </h2>
            <Badge className="bg-amber-50 text-amber-800 border-amber-200">
              Sumber Demo — Ditandai Jujur
            </Badge>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
            {latestPrices.map((p) => {
              const dt = DATA_TYPE_LABELS[p.data_type] || DATA_TYPE_LABELS.SAMPLE;
              const up = Number(p.trend_pct) >= 0;
              return (
                <Card
                  key={p.id}
                  className="p-4 flex items-center justify-between gap-3 shadow-[0_12px_32px_rgba(34,197,94,0.18)] hover:shadow-[0_16px_38px_rgba(34,197,94,0.26)]"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold text-charcoal truncate">
                        {p.commodity}
                      </span>
                      <Badge className={dt.className}>{dt.label}</Badge>
                    </div>
                    <div className="text-[11px] text-[#354F58] mt-0.5 truncate">
                      {p.location}
                    </div>
                    <div className="text-[10px] text-[#4F6972] mt-1 truncate">
                      {p.source} • {formatDateID(p.recorded_at)}
                    </div>
                  </div>
                  <div className="text-right shrink-0">
                    <div className="text-base font-extrabold text-forest tabular-nums">
                      {formatRupiah(p.price_per_kg)}
                    </div>
                    <div
                      className={`inline-flex items-center gap-0.5 text-[11px] font-semibold ${
                        up ? "text-emerald-700" : "text-rose-600"
                      }`}
                    >
                      {up ? <TrendingUp className="w-3 h-3" /> : <TrendingDown className="w-3 h-3" />}
                      {up ? "+" : ""}
                      {p.trend_pct}%
                    </div>
                  </div>
                </Card>
              );
            })}
          </div>
        </section>

        {/* Search / Filter Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2 flex-1 min-w-[260px]">
            <div className="relative flex-1 max-w-xs">
              <Search className="w-4 h-4 text-[#405B65] absolute left-3 top-1/2 -translate-y-1/2" />
              <Input
                placeholder="Cari PO, komoditas, atau lokasi..."
                className="pl-9 py-2 text-xs"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
              />
            </div>
            <Select
              className="w-auto py-2 text-xs"
              value={commodity}
              onChange={(e) => setCommodity(e.target.value)}
            >
              <option value="ALL">Semua Komoditas</option>
              {INDONESIAN_COMMODITIES.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </Select>
            <Select
              className="w-auto py-2 text-xs"
              value={sort}
              onChange={(e) => setSort(e.target.value)}
            >
              <option value="newest">Terbaru</option>
              <option value="highest_price">Harga Tertinggi</option>
              <option value="largest_qty">Volume Terbesar</option>
            </Select>
          </div>
          <Button variant="primary" size="sm" onClick={() => setOpenCreate(true)}>
            <Plus className="w-4 h-4" />
            {user?.role === "BUYER" ? "Buat Permintaan PO" : "Pasang Penawaran Terbuka"}
          </Button>
        </div>

        {/* Offer Cards */}
        {!isLoading && offers.length === 0 ? (
          <EmptyState
            icon={Store}
            title="Tidak ada penawaran terbuka"
            description="Coba ubah kata kunci pencarian atau filter komoditas Anda."
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {offers.map((o) => {
              const st = PO_STATUS_STYLES[o.status] || { label: o.status_label, className: "bg-slate-100" };
              return (
                <Card
                  key={o.id}
                  className="p-5 space-y-4 hover:border-agro/50 transition shadow-[0_12px_32px_rgba(34,197,94,0.18)] hover:shadow-[0_16px_38px_rgba(34,197,94,0.26)]"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold text-forest">
                          {o.po_number}
                        </span>
                        <Badge className={st.className}>{st.label}</Badge>
                      </div>
                      <h3 className="text-base font-bold text-charcoal mt-1">
                        {o.commodity} ({o.quantity_kg} kg)
                      </h3>
                      <div className="text-xs text-[#354F58] mt-0.5">{o.buyer_name}</div>
                    </div>
                    <div className="text-right">
                      <div className="text-lg font-extrabold text-forest tabular-nums">
                        {formatRupiah(o.offered_price_per_kg)}/kg
                      </div>
                      <div className="text-[11px] text-[#354F58] tabular-nums">
                        Total {formatRupiah(o.total_value)}
                      </div>
                    </div>
                  </div>

                  <div className="text-xs text-[#354F58] space-y-1.5 bg-warmbg p-3 rounded-xl border border-[#DCE8D3]">
                    <div className="flex items-center gap-1.5">
                      <MapPin className="w-3.5 h-3.5 text-forest" />
                      <span>{o.delivery_location}</span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Calendar className="w-3.5 h-3.5 text-forest" />
                      <span>Target kirim: {formatDateID(o.expected_delivery_date)}</span>
                    </div>
                    <div>
                      <strong>Spesifikasi:</strong> {o.quality_spec}
                    </div>
                  </div>

                  <div className="flex items-center justify-end gap-2">
                    <Link
                      href={`/ai-assistant?po_id=${o.id}&prompt=${encodeURIComponent(
                        `Analisis apakah penawaran ${o.po_number} (${o.commodity} ${o.quantity_kg} kg @ ${formatRupiah(o.offered_price_per_kg)}/kg) menguntungkan dibanding biaya dan harga pasar.`
                      )}`}
                    >
                      <Button variant="outline" size="sm">
                        <Bot className="w-3.5 h-3.5" /> Analisis AI
                      </Button>
                    </Link>
                    <Link href="/purchase-orders">
                      <Button variant="primary" size="sm">Tinjau di PO</Button>
                    </Link>
                  </div>
                </Card>
              );
            })}
          </div>
        )}
      </div>

      {/* Create PO Modal (Buyer) */}
      <Modal
        open={openCreate}
        onClose={() => setOpenCreate(false)}
        title="Buat Permintaan Pembelian (PO Baru)"
        subtitle="Penawaran ini akan tampil di marketplace untuk ditinjau dan dinegosiasikan petani."
      >
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createPoMutation.mutate({
              ...poForm,
              quantity_kg: Number(poForm.quantity_kg),
              offered_price_per_kg: Number(poForm.offered_price_per_kg),
              delivery_latitude: Number(poForm.delivery_latitude),
              delivery_longitude: Number(poForm.delivery_longitude),
              expected_delivery_date: poForm.expected_delivery_date || null,
            });
          }}
          className="space-y-4"
        >
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Komoditas</label>
              <Select
                value={poForm.commodity}
                onChange={(e) => setPoForm({ ...poForm, commodity: e.target.value })}
              >
                {INDONESIAN_COMMODITIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </Select>
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Varietas</label>
              <Input
                value={poForm.variety}
                onChange={(e) => setPoForm({ ...poForm, variety: e.target.value })}
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Jumlah Dibutuhkan (kg)</label>
              <Input
                type="number"
                min="10"
                required
                value={poForm.quantity_kg}
                onChange={(e) => setPoForm({ ...poForm, quantity_kg: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Harga Tawaran (Rp/kg)</label>
              <Input
                type="number"
                min="5000"
                step="1000"
                required
                value={poForm.offered_price_per_kg}
                onChange={(e) => setPoForm({ ...poForm, offered_price_per_kg: e.target.value })}
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Koordinat Tujuan (Latitude)</label>
              <Input
                type="number"
                step="any"
                min="-90"
                max="90"
                required
                value={poForm.delivery_latitude}
                onChange={(e) => setPoForm({ ...poForm, delivery_latitude: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Koordinat Tujuan (Longitude)</label>
              <Input
                type="number"
                step="any"
                min="-180"
                max="180"
                required
                value={poForm.delivery_longitude}
                onChange={(e) => setPoForm({ ...poForm, delivery_longitude: e.target.value })}
              />
            </div>
          </div>
          <div>
            <label className="text-xs font-semibold block mb-1">Lokasi Pengiriman</label>
            <Input
              required
              value={poForm.delivery_location}
              onChange={(e) => setPoForm({ ...poForm, delivery_location: e.target.value })}
            />
          </div>
          <div>
            <label className="text-xs font-semibold block mb-1">Target Tanggal Pengiriman</label>
            <Input
              type="date"
              value={poForm.expected_delivery_date}
              onChange={(e) => setPoForm({ ...poForm, expected_delivery_date: e.target.value })}
            />
          </div>
          <div>
            <label className="text-xs font-semibold block mb-1">Catatan</label>
            <Textarea
              rows={2}
              value={poForm.notes}
              onChange={(e) => setPoForm({ ...poForm, notes: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpenCreate(false)}>
              Batal
            </Button>
            <Button type="submit" disabled={createPoMutation.isPending}>
              {createPoMutation.isPending ? "Menerbitkan..." : "Terbitkan PO"}
            </Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
