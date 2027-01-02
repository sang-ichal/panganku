"use client";

import { useEffect, useRef, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  CheckCircle2,
  LocateFixed,
  MapPin,
  Navigation,
  PackageCheck,
  Phone,
  Plus,
  Truck,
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
import { getGeolocationErrorMessage, getGeolocationSupportError } from "@/lib/geolocation";
import { useAuthStore } from "@/stores/auth-store";
import { formatDateID } from "@/lib/utils";

export default function HarvestPage() {
  const user = useAuthStore((s) => s.user);
  const qc = useQueryClient();
  const [openHarvest, setOpenHarvest] = useState(false);
  const [openDelivery, setOpenDelivery] = useState(false);
  const [activeTrackId, setActiveTrackId] = useState<string | null>(null);
  const [gpsTrackingId, setGpsTrackingId] = useState<string | null>(null);
  const [gpsMessage, setGpsMessage] = useState<string | null>(null);
  const [deviceGpsFix, setDeviceGpsFix] = useState<{
    deliveryId: string;
    updatedAt: number;
    accuracy: number;
  } | null>(null);
  const gpsWatchId = useRef<number | null>(null);
  const gpsUpdateInFlight = useRef(false);
  const lastGpsSentAt = useRef(0);
  const gpsStartedNotified = useRef(false);
  const gpsErrorNotified = useRef(false);

  useEffect(
    () => () => {
      if (gpsWatchId.current !== null && navigator.geolocation) {
        navigator.geolocation.clearWatch(gpsWatchId.current);
      }
    },
    []
  );

  const [harvestForm, setHarvestForm] = useState({
    project_id: "",
    purchase_order_id: "",
    harvest_date: new Date().toISOString().slice(0, 10),
    actual_quantity_kg: "310",
    quality_grade: "Grade A",
    rejected_quantity_kg: "5",
    notes: "",
  });

  const [deliveryForm, setDeliveryForm] = useState({
    purchase_order_id: "",
    courier_provider: "GoSend Box / Ekspedisi Instan Agro",
    tracking_code: "",
    dispatch_date: new Date().toISOString().slice(0, 10),
    destination_latitude: "-6.2718",
    destination_longitude: "106.8660",
    farmer_notes: "",
  });

  const { data: records = [] } = useQuery<any[]>({
    queryKey: ["harvest-records"],
    queryFn: () => apiRequest("/harvest/records"),
  });

  const { data: deliveries = [] } = useQuery<any[]>({
    queryKey: ["harvest-deliveries"],
    queryFn: () => apiRequest("/harvest/deliveries"),
    refetchInterval: 5_000,
  });

  const { data: projects = [] } = useQuery<any[]>({
    queryKey: ["cultivation-projects-all"],
    queryFn: () => apiRequest("/cultivation/projects?status=ALL"),
    enabled: user?.role === "FARMER",
  });

  const { data: pos = [] } = useQuery<any[]>({
    queryKey: ["purchase-orders-all"],
    queryFn: () => apiRequest("/purchase-orders?status=ALL"),
  });

  const invalidate = () => {
    qc.invalidateQueries({ queryKey: ["harvest-records"] });
    qc.invalidateQueries({ queryKey: ["harvest-deliveries"] });
    qc.invalidateQueries({ queryKey: ["purchase-orders"] });
    qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
    qc.invalidateQueries({ queryKey: ["notifications"] });
  };

  const harvestMutation = useMutation({
    mutationFn: (payload: any) =>
      apiRequest("/harvest/records", { method: "POST", body: JSON.stringify(payload) }),
    onSuccess: () => {
      toast.success("Hasil panen aktual berhasil dicatat!");
      setOpenHarvest(false);
      invalidate();
    },
    onError: (err: any) => toast.error(err?.message || "Gagal mencatat panen."),
  });

  const deliveryMutation = useMutation({
    mutationFn: (payload: any) =>
      apiRequest("/harvest/deliveries", { method: "POST", body: JSON.stringify(payload) }),
    onSuccess: (res: any) => {
      toast.success(`Pengiriman dimulai! Kode resi: ${res.tracking_code}`);
      setOpenDelivery(false);
      invalidate();
    },
    onError: (err: any) => toast.error(err?.message || "Gagal menyiapkan pengiriman."),
  });

  const simulateMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/harvest/deliveries/${id}/simulate-step`, { method: "POST" }),
    onSuccess: (res: any) => {
      toast.success(`Checkpoint GPS diperbarui: ${res.step?.title || res.status} (${res.progress_pct}%)`);
      invalidate();
    },
    onError: (err: any) => toast.error(err?.message || "Gagal memperbarui simulasi GPS."),
  });

  const confirmMutation = useMutation({
    mutationFn: (id: string) =>
      apiRequest(`/harvest/deliveries/${id}/confirm`, {
        method: "POST",
        body: JSON.stringify({
          buyer_confirmation_notes: "Barang diterima lengkap dan segar sesuai spesifikasi.",
        }),
      }),
    onSuccess: () => {
      toast.success("Penerimaan dikonfirmasi! Transaksi PO kini selesai.");
      invalidate();
    },
    onError: (err: any) => toast.error(err?.message || "Gagal mengonfirmasi penerimaan."),
  });

  const toggleBrowserGps = (deliveryId: string) => {
    if (gpsTrackingId === deliveryId) {
      if (gpsWatchId.current !== null) navigator.geolocation.clearWatch(gpsWatchId.current);
      gpsWatchId.current = null;
      gpsStartedNotified.current = false;
      setGpsTrackingId(null);
      setGpsMessage("Pelacakan perangkat dihentikan. Peta menampilkan posisi terakhir yang tersimpan.");
      toast.success("Pelacakan GPS pengiriman dihentikan.");
      return;
    }
    const supportError = getGeolocationSupportError();
    if (supportError) {
      setGpsMessage(supportError);
      toast.error(supportError);
      return;
    }
    if (gpsWatchId.current !== null) navigator.geolocation.clearWatch(gpsWatchId.current);
    lastGpsSentAt.current = 0;
    gpsStartedNotified.current = false;
    gpsErrorNotified.current = false;
    setDeviceGpsFix(null);
    setGpsMessage("Meminta izin dan mencari lokasi dari perangkat ini...");
    try {
      gpsWatchId.current = navigator.geolocation.watchPosition(
        async (pos) => {
          setGpsMessage(null);
          if (gpsUpdateInFlight.current || Date.now() - lastGpsSentAt.current < 5_000) return;
          gpsUpdateInFlight.current = true;
          lastGpsSentAt.current = Date.now();
          try {
            await apiRequest(`/harvest/deliveries/${deliveryId}/tracking`, {
              method: "POST",
              body: JSON.stringify({
                current_lat: pos.coords.latitude,
                current_lng: pos.coords.longitude,
                accuracy_m: pos.coords.accuracy,
                checkpoint_title: "Lokasi GPS Real-Time Perangkat",
                note: `Lokasi dari browser/perangkat; akurasi ±${Math.round(pos.coords.accuracy)} m.`,
              }),
            });
            setDeviceGpsFix({
              deliveryId,
              updatedAt: pos.timestamp,
              accuracy: pos.coords.accuracy,
            });
            if (!gpsStartedNotified.current) {
              toast.success("Lokasi perangkat tersambung dan dikirim ke pelacakan pengiriman.");
              gpsStartedNotified.current = true;
            }
            invalidate();
          } catch (err: any) {
            toast.error(err?.message || "Gagal mengirim koordinat GPS ke server.");
            if (gpsWatchId.current !== null) navigator.geolocation.clearWatch(gpsWatchId.current);
            gpsWatchId.current = null;
            setGpsTrackingId(null);
            gpsStartedNotified.current = false;
            setGpsMessage("Lokasi perangkat ditemukan, tetapi gagal dikirim. Periksa koneksi lalu aktifkan kembali.");
          } finally {
            gpsUpdateInFlight.current = false;
          }
        },
        (error) => {
          const message = getGeolocationErrorMessage(error);
          setGpsMessage(message);
          if (error.code === error.PERMISSION_DENIED) {
            if (gpsWatchId.current !== null) navigator.geolocation.clearWatch(gpsWatchId.current);
            gpsWatchId.current = null;
            setGpsTrackingId(null);
            gpsStartedNotified.current = false;
            toast.error(message);
          } else if (!gpsErrorNotified.current) {
            gpsErrorNotified.current = true;
            toast.error(message);
          }
        },
        { enableHighAccuracy: true, maximumAge: 0, timeout: 60_000 }
      );
      setGpsTrackingId(deliveryId);
    } catch (err: any) {
      setGpsTrackingId(null);
      const message = err?.message || "Browser gagal memulai pelacakan lokasi.";
      setGpsMessage(message);
      toast.error(message);
    }
  };

  const trackedDelivery =
    deliveries.find((d) => d.id === activeTrackId) ||
    deliveries.find((d) => d.status !== "CONFIRMED") ||
    deliveries[0];
  const latestTrackingEvent = trackedDelivery?.tracking_events?.at(-1);
  const latestEventTime = latestTrackingEvent?.timestamp
    ? Date.parse(latestTrackingEvent.timestamp)
    : Number.NaN;
  const latestEventIsDeviceGps =
    latestTrackingEvent?.location_source === "DEVICE_GPS" &&
    Number.isFinite(latestEventTime) &&
    Date.now() - latestEventTime < 30_000;
  const currentDeviceGps =
    gpsTrackingId === trackedDelivery?.id &&
    deviceGpsFix !== null &&
    deviceGpsFix?.deliveryId === trackedDelivery?.id &&
    Date.now() - deviceGpsFix.updatedAt < 30_000;
  const gpsStatusLabel = currentDeviceGps || latestEventIsDeviceGps
    ? "GPS PERANGKAT • LIVE"
    : gpsTrackingId === trackedDelivery?.id
    ? "MENCARI GPS PERANGKAT..."
    : "GPS PERANGKAT BELUM AKTIF";

  const osmUrl = trackedDelivery
    ? `https://www.openstreetmap.org/export/embed.html?bbox=${trackedDelivery.current_lng - 0.08}%2C${
        trackedDelivery.current_lat - 0.06
      }%2C${trackedDelivery.current_lng + 0.08}%2C${
        trackedDelivery.current_lat + 0.06
      }&layer=mapnik&marker=${trackedDelivery.current_lat}%2C${trackedDelivery.current_lng}`
    : "";
  const mapRouteUrl = trackedDelivery
    ? `https://www.google.com/maps/dir/?api=1&origin=${trackedDelivery.current_lat},${trackedDelivery.current_lng}&destination=${trackedDelivery.dest_lat},${trackedDelivery.dest_lng}&travelmode=driving`
    : "";

  return (
    <AppShell
      title="Panen & Live Tracking Pengiriman"
      subtitle="Pantau posisi GPS kurir seperti aplikasi ekspedisi, catat panen aktual, dan konfirmasi penerimaan."
    >
      <div className="space-y-6">
        {user?.role === "FARMER" && (
          <div className="flex flex-wrap gap-2 justify-end">
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                setHarvestForm({
                  ...harvestForm,
                  project_id: projects[0]?.id || "",
                  purchase_order_id: pos.find((p) => p.status !== "COMPLETED")?.id || "",
                });
                setOpenHarvest(true);
              }}
            >
              <Plus className="w-4 h-4" /> Catat Panen Aktual
            </Button>
            <Button
              variant="primary"
              size="sm"
              onClick={() => {
                const selectedPo = pos.find((p) => ["READY_FOR_HARVEST", "ACCEPTED"].includes(p.status)) || pos[0];
                setDeliveryForm({
                  ...deliveryForm,
                  purchase_order_id: selectedPo?.id || "",
                  destination_latitude: String(selectedPo?.delivery_latitude ?? -6.2718),
                  destination_longitude: String(selectedPo?.delivery_longitude ?? 106.8660),
                });
                setOpenDelivery(true);
              }}
            >
              <Truck className="w-4 h-4" /> Siapkan Pengiriman
            </Button>
          </div>
        )}

        {/* Featured Expedition-Style GPS Live Map Tracker */}
        {trackedDelivery && (
          <Card className="overflow-hidden">
            <div className="p-5 bg-forest/95 text-white flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="flex items-center gap-2">
                  <Navigation className="w-4 h-4 text-limefresh" />
                  <span className="text-xs font-mono font-bold text-limefresh">
                    {gpsStatusLabel} • {trackedDelivery.tracking_code}
                  </span>
                </div>
                <h2 className="text-base font-bold mt-1">
                  {trackedDelivery.po_number} — {trackedDelivery.commodity} ({trackedDelivery.quantity_kg} kg)
                </h2>
                <div className="text-xs text-white/75 flex flex-wrap items-center gap-x-4 gap-y-1 mt-1">
                  <span>Kurir: {trackedDelivery.courier_name} ({trackedDelivery.courier_provider})</span>
                  <span className="inline-flex items-center gap-1">
                    <Phone className="w-3 h-3" /> {trackedDelivery.courier_phone}
                  </span>
                </div>
              </div>
              <div className="flex flex-wrap gap-2">
                {!["DELIVERED", "CONFIRMED"].includes(trackedDelivery.status) &&
                  (user?.role === "FARMER" || user?.role === "ADMIN") && (
                  <>
                    <Button
                      variant="lime"
                      size="sm"
                      disabled={simulateMutation.isPending}
                      onClick={() => simulateMutation.mutate(trackedDelivery.id)}
                    >
                      <Navigation className="w-3.5 h-3.5" />
                      Simulasi GPS (Demo)
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => toggleBrowserGps(trackedDelivery.id)}
                    >
                      <LocateFixed className="w-3.5 h-3.5" />
                      {gpsTrackingId === trackedDelivery.id
                        ? deviceGpsFix?.deliveryId === trackedDelivery.id
                          ? "Hentikan GPS Perangkat"
                          : "Mencari GPS Perangkat..."
                        : "Aktifkan GPS Perangkat"}
                    </Button>
                  </>
                )}
              </div>
              {(gpsTrackingId === trackedDelivery.id || gpsMessage) && (
                <p className="w-full text-[11px] text-white/80">
                  {gpsMessage ||
                    "Lokasi dikirim dari browser perangkat ini. Biarkan halaman terbuka; perangkat tanpa GPS dapat memakai lokasi Wi-Fi."}
                </p>
              )}
            </div>

            <div className="grid grid-cols-1 lg:grid-cols-12">
              {/* Interactive OpenStreetMap Embed */}
              <div className="lg:col-span-7 relative min-h-[300px] bg-mutedbg border-b lg:border-b-0 lg:border-r border-[#DCE8D3]">
                <iframe
                  title="Peta Live Tracking Ekspedisi"
                  src={osmUrl}
                  className="w-full h-full min-h-[300px] border-0"
                />
                <div className="absolute bottom-3 left-3 bg-white/90 backdrop-blur rounded-xl px-3 py-2 text-[11px] font-mono shadow-lg border border-white">
                  <MapPin className="w-3.5 h-3.5 text-forest inline mr-1" />
                  {gpsStatusLabel === "GPS PERANGKAT • LIVE" ? "GPS perangkat" : "Posisi terakhir"}:{" "}
                  {Number(trackedDelivery.current_lat).toFixed(4)},{" "}
                  {Number(trackedDelivery.current_lng).toFixed(4)}
                  {deviceGpsFix && deviceGpsFix.deliveryId === trackedDelivery.id && (
                    <>
                      {" • "}akurasi ±{Math.round(deviceGpsFix.accuracy)} m
                      {" • "}fix {new Date(deviceGpsFix.updatedAt).toLocaleTimeString("id-ID")}
                    </>
                  )}
                </div>
              </div>

              {/* Expedition Progress & Checkpoint Timeline */}
              <div className="lg:col-span-5 p-5 space-y-4">
                <div>
                  <div className="flex justify-between text-xs mb-1.5">
                    <span className="font-bold text-charcoal">Progres Perjalanan</span>
                    <span className="font-mono font-bold text-forest">
                      {trackedDelivery.progress_pct}%
                    </span>
                  </div>
                  <div className="flex flex-wrap items-center justify-between gap-2 mt-3 rounded-xl bg-limefresh-100/80 p-3 text-xs">
                    <div>
                      <div className="font-bold text-forest">Perkiraan tiba</div>
                      <div className="text-charcoal">
                        {trackedDelivery.estimated_arrival_at
                          ? new Date(trackedDelivery.estimated_arrival_at).toLocaleString("id-ID", {
                              dateStyle: "medium",
                              timeStyle: "short",
                            })
                          : "Belum tersedia"}
                        {trackedDelivery.route_distance_km != null &&
                          ` • sisa ±${trackedDelivery.route_distance_km} km`}
                      </div>
                      <div className="text-[10px] text-[#354F58] mt-0.5">
                        {trackedDelivery.route_source || "Estimasi lokal; waktu dapat berubah sesuai kondisi jalan."}
                      </div>
                    </div>
                    <a
                      href={mapRouteUrl}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1.5 rounded-full bg-forest px-3 py-2 text-[11px] font-semibold text-white hover:bg-forest-700"
                    >
                      <Navigation className="w-3.5 h-3.5" /> Buka rute berkendara
                    </a>
                  </div>
                  <div className="h-2.5 bg-mutedbg rounded-full overflow-hidden">
                    <div
                      className="h-full bg-gradient-to-r from-agro to-forest rounded-full transition-all duration-500"
                      style={{ width: `${trackedDelivery.progress_pct}%` }}
                    />
                  </div>
                  <div className="flex justify-between text-[10px] text-[#354F58] mt-1">
                    <span>Asal: Lahan Petani</span>
                    <span>Tujuan: {trackedDelivery.delivery_location}</span>
                  </div>
                </div>

                <div className="space-y-3 max-h-[220px] overflow-y-auto pr-1">
                  {[...(trackedDelivery.tracking_events || [])]
                    .reverse()
                    .map((ev: any, idx: number) => (
                      <div key={idx} className="flex items-start gap-3">
                        <div
                          className={`w-3 h-3 rounded-full mt-1 shrink-0 ${
                            idx === 0 ? "bg-agro ring-4 ring-agro/20" : "bg-[#a0bcc6]"
                          }`}
                        />
                        <div className="text-xs flex-1">
                          <div className="font-bold text-charcoal">{ev.title}</div>
                          <div className="text-[11px] text-[#354F58]">{ev.description}</div>
                          <div className="text-[10px] font-mono text-[#4F6972] mt-0.5">
                            {formatDateID(ev.timestamp)} • {Number(ev.lat).toFixed(4)},{" "}
                            {Number(ev.lng).toFixed(4)}
                          </div>
                        </div>
                      </div>
                    ))}
                </div>
              </div>
            </div>
          </Card>
        )}

        {/* Deliveries List */}
        <section className="space-y-3">
          <h2 className="text-sm font-bold text-charcoal">Daftar Pengiriman</h2>
          {deliveries.length === 0 ? (
            <EmptyState
              icon={Truck}
              title="Belum ada pengiriman"
              description="Siapkan pengiriman setelah hasil panen dicatat untuk mengaktifkan Live GPS Tracking."
            />
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {deliveries.map((d) => {
                const confirmed = d.status === "CONFIRMED";
                return (
                  <Card key={d.id} className="p-5 space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <div className="font-mono text-xs font-bold text-forest">
                          {d.po_number} • {d.tracking_code}
                        </div>
                        <h3 className="text-sm font-bold text-charcoal mt-0.5">
                          {d.commodity} ({d.quantity_kg} kg)
                        </h3>
                        <div className="text-xs text-[#354F58] mt-0.5">
                          {d.courier_provider}
                        </div>
                      </div>
                      <Badge
                        className={
                          confirmed
                            ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                            : "bg-sky-50 text-sky-800 border-sky-200"
                        }
                      >
                        {confirmed ? "Diterima Pembeli" : d.status}
                      </Badge>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={() => setActiveTrackId(d.id)}
                      >
                        <MapPin className="w-3.5 h-3.5" /> Lacak di Peta
                      </Button>
                      {user?.role === "BUYER" && !confirmed && (
                        <Button
                          variant="primary"
                          size="sm"
                          onClick={() => confirmMutation.mutate(d.id)}
                          disabled={confirmMutation.isPending}
                        >
                          <CheckCircle2 className="w-3.5 h-3.5" /> Konfirmasi Diterima
                        </Button>
                      )}
                    </div>
                  </Card>
                );
              })}
            </div>
          )}
        </section>

        {/* Harvest History */}
        <section className="space-y-3">
          <h2 className="text-sm font-bold text-charcoal">Riwayat Realisasi Panen</h2>
          {records.length === 0 ? (
            <EmptyState
              icon={PackageCheck}
              title="Belum ada catatan panen"
              description="Catat hasil panen aktual untuk membandingkan dengan estimasi awal."
            />
          ) : (
            <Card className="overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead className="bg-white/60 text-[#354F58] border-b border-[#DCE8D3]">
                    <tr>
                      <th className="py-3 px-5 font-semibold">Tanggal Panen</th>
                      <th className="py-3 px-5 font-semibold">Proyek</th>
                      <th className="py-3 px-5 font-semibold">PO Tertaut</th>
                      <th className="py-3 px-5 font-semibold text-right">Estimasi</th>
                      <th className="py-3 px-5 font-semibold text-right">Aktual</th>
                      <th className="py-3 px-5 font-semibold">Grade</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E8F0E1]">
                    {records.map((r) => (
                      <tr key={r.id}>
                        <td className="py-3 px-5">{formatDateID(r.harvest_date)}</td>
                        <td className="py-3 px-5 font-medium">{r.project_name}</td>
                        <td className="py-3 px-5 font-mono text-forest">{r.po_number || "-"}</td>
                        <td className="py-3 px-5 text-right">{r.estimated_yield_kg} kg</td>
                        <td className="py-3 px-5 text-right font-bold text-forest">
                          {r.actual_quantity_kg} kg
                        </td>
                        <td className="py-3 px-5">
                          <Badge className="bg-limefresh-100 text-forest-700 border-limefresh-300">
                            {r.quality_grade}
                          </Badge>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          )}
        </section>
      </div>

      {/* Record Harvest Modal */}
      <Modal open={openHarvest} onClose={() => setOpenHarvest(false)} title="Catat Hasil Panen Aktual">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            harvestMutation.mutate({
              ...harvestForm,
              purchase_order_id: harvestForm.purchase_order_id || null,
              actual_quantity_kg: Number(harvestForm.actual_quantity_kg),
              rejected_quantity_kg: Number(harvestForm.rejected_quantity_kg || 0),
            });
          }}
          className="space-y-4"
        >
          <div>
            <label className="text-xs font-semibold block mb-1">Proyek Budidaya</label>
            <Select
              required
              value={harvestForm.project_id}
              onChange={(e) => setHarvestForm({ ...harvestForm, project_id: e.target.value })}
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </Select>
          </div>
          <div>
            <label className="text-xs font-semibold block mb-1">Purchase Order Terkait (Opsional)</label>
            <Select
              value={harvestForm.purchase_order_id}
              onChange={(e) => setHarvestForm({ ...harvestForm, purchase_order_id: e.target.value })}
            >
              <option value="">— Tanpa PO —</option>
              {pos.map((p) => (
                <option key={p.id} value={p.id}>{p.po_number} ({p.commodity})</option>
              ))}
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Tanggal Panen</label>
              <Input
                type="date"
                required
                value={harvestForm.harvest_date}
                onChange={(e) => setHarvestForm({ ...harvestForm, harvest_date: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Berat Aktual (kg)</label>
              <Input
                type="number"
                required
                min="1"
                value={harvestForm.actual_quantity_kg}
                onChange={(e) => setHarvestForm({ ...harvestForm, actual_quantity_kg: e.target.value })}
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Grade Kualitas</label>
              <Select
                value={harvestForm.quality_grade}
                onChange={(e) => setHarvestForm({ ...harvestForm, quality_grade: e.target.value })}
              >
                <option value="Grade A">Grade A</option>
                <option value="Grade B">Grade B</option>
                <option value="Campuran">Campuran</option>
              </Select>
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Sortasi / Reject (kg)</label>
              <Input
                type="number"
                min="0"
                value={harvestForm.rejected_quantity_kg}
                onChange={(e) => setHarvestForm({ ...harvestForm, rejected_quantity_kg: e.target.value })}
              />
            </div>
          </div>
          <div>
            <label className="text-xs font-semibold block mb-1">Catatan</label>
            <Textarea
              rows={2}
              value={harvestForm.notes}
              onChange={(e) => setHarvestForm({ ...harvestForm, notes: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpenHarvest(false)}>Batal</Button>
            <Button type="submit" disabled={harvestMutation.isPending}>Simpan Panen</Button>
          </div>
        </form>
      </Modal>

      {/* Prepare Delivery Modal */}
      <Modal open={openDelivery} onClose={() => setOpenDelivery(false)} title="Siapkan Pengiriman + GPS Tracking">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            deliveryMutation.mutate({
              ...deliveryForm,
              destination_latitude: Number(deliveryForm.destination_latitude),
              destination_longitude: Number(deliveryForm.destination_longitude),
            });
          }}
          className="space-y-4"
        >
          <div>
            <label className="text-xs font-semibold block mb-1">Purchase Order</label>
            <Select
              required
              value={deliveryForm.purchase_order_id}
              onChange={(e) => {
                const selectedPo = pos.find((po) => po.id === e.target.value);
                setDeliveryForm({
                  ...deliveryForm,
                  purchase_order_id: e.target.value,
                  destination_latitude: String(selectedPo?.delivery_latitude ?? deliveryForm.destination_latitude),
                  destination_longitude: String(selectedPo?.delivery_longitude ?? deliveryForm.destination_longitude),
                });
              }}
            >
              {pos.map((p) => (
                <option key={p.id} value={p.id}>{p.po_number} — {p.commodity} ({p.quantity_kg} kg)</option>
              ))}
            </Select>
          </div>
          <div>
            <label className="text-xs font-semibold block mb-1">Ekspedisi / Kurir</label>
            <Select
              value={deliveryForm.courier_provider}
              onChange={(e) => setDeliveryForm({ ...deliveryForm, courier_provider: e.target.value })}
            >
              <option value="GoSend Box / Ekspedisi Instan Agro">GoSend Box / Ekspedisi Instan Agro</option>
              <option value="Lalamove Pikap Pendingin">Lalamove Pikap Pendingin</option>
              <option value="Kurir Koperasi Tani">Kurir Koperasi Tani</option>
            </Select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Tanggal Kirim</label>
              <Input
                type="date"
                required
                value={deliveryForm.dispatch_date}
                onChange={(e) => setDeliveryForm({ ...deliveryForm, dispatch_date: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Kode Resi (Opsional)</label>
              <Input
                placeholder="Otomatis bila kosong"
                value={deliveryForm.tracking_code}
                onChange={(e) => setDeliveryForm({ ...deliveryForm, tracking_code: e.target.value })}
              />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Latitude Tujuan</label>
              <Input
                type="number"
                step="any"
                min="-90"
                max="90"
                required
                value={deliveryForm.destination_latitude}
                onChange={(e) => setDeliveryForm({ ...deliveryForm, destination_latitude: e.target.value })}
              />
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Longitude Tujuan</label>
              <Input
                type="number"
                step="any"
                min="-180"
                max="180"
                required
                value={deliveryForm.destination_longitude}
                onChange={(e) => setDeliveryForm({ ...deliveryForm, destination_longitude: e.target.value })}
              />
            </div>
          </div>
          <p className="text-[10px] text-slate-600 -mt-2">
            Koordinat berasal dari PO dan dapat disesuaikan sebelum pengiriman dibuat.
          </p>
          <div>
            <label className="text-xs font-semibold block mb-1">Catatan Pengiriman</label>
            <Textarea
              rows={2}
              placeholder="Contoh: Dikemas dalam keranjang berventilasi..."
              value={deliveryForm.farmer_notes}
              onChange={(e) => setDeliveryForm({ ...deliveryForm, farmer_notes: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2">
            <Button type="button" variant="outline" onClick={() => setOpenDelivery(false)}>Batal</Button>
            <Button type="submit" disabled={deliveryMutation.isPending}>Kirim & Aktifkan GPS</Button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
