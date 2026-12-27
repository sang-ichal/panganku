import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatRupiah(value?: number | null): string {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) return "Rp0";
  return new Intl.NumberFormat("id-ID", {
    style: "currency",
    currency: "IDR",
    maximumFractionDigits: 0,
  }).format(Math.round(num));
}

export function formatDateID(dateStr?: string | null): string {
  if (!dateStr) return "-";
  const d = new Date(dateStr);
  if (Number.isNaN(d.getTime())) return dateStr;
  return new Intl.DateTimeFormat("id-ID", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(d);
}

export const INDONESIAN_COMMODITIES = [
  "Cabai Merah Keriting",
  "Cabai Rawit Merah",
  "Cabai Merah Besar",
  "Padi (Beras IR64)",
  "Padi (Ciherang)",
  "Padi (Inpari 32)",
  "Padi (Mekongga)",
  "Kangkung",
  "Wortel",
  "Bayam Hijau",
  "Pakcoy",
  "Selada",
  "Tomat",
  "Bawang Merah",
  "Bawang Putih",
  "Kentang",
  "Sawi Hijau (Caisim)",
  "Terong Ungu",
  "Mentimun",
  "Kacang Panjang",
  "Buncis",
  "Kubis (Kol)",
  "Brokoli",
  "Kembang Kol",
  "Labu Siam",
  "Pare",
  "Oyong (Gambas)",
  "Daun Bawang",
  "Seledri",
  "Ubi Jalar",
  "Jagung Manis",
];

export const PO_STATUS_STYLES: Record<string, { label: string; className: string }> = {
  OFFERED: { label: "Ditawarkan", className: "bg-amber-50/90 text-amber-800 border-amber-200" },
  NEGOTIATING: { label: "Negosiasi", className: "bg-blue-50/90 text-blue-800 border-blue-200" },
  ACCEPTED: { label: "Disepakati", className: "bg-emerald-50/90 text-emerald-800 border-emerald-200" },
  IN_CULTIVATION: { label: "Dalam Budidaya", className: "bg-agro-50/90 text-agro-600 border-agro-100" },
  READY_FOR_HARVEST: { label: "Siap Panen", className: "bg-limefresh-100/90 text-forest-700 border-limefresh-300" },
  IN_DELIVERY: { label: "Dalam Pengiriman", className: "bg-sky-50/90 text-sky-800 border-sky-200" },
  COMPLETED: { label: "Selesai", className: "bg-forest-50/90 text-forest-700 border-forest-100" },
  REJECTED: { label: "Ditolak", className: "bg-rose-50/90 text-rose-700 border-rose-200" },
  CANCELLED: { label: "Dibatalkan", className: "bg-rose-100/90 text-rose-800 border-rose-300" },
};

export const PROJECT_STATUS_STYLES: Record<string, { label: string; className: string }> = {
  PLANNING: { label: "Perencanaan", className: "bg-slate-100 text-slate-700 border-slate-200" },
  LAND_PREP: { label: "Persiapan Lahan", className: "bg-stone-100 text-stone-700 border-stone-200" },
  PLANTING: { label: "Penanaman", className: "bg-agro-50 text-agro-600 border-agro-100" },
  VEGETATIVE: { label: "Vegetatif", className: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  FLOWERING: { label: "Pembungaan", className: "bg-teal-50 text-teal-700 border-teal-200" },
  FRUITING: { label: "Pembuahan", className: "bg-limefresh-100 text-forest-700 border-limefresh-300" },
  NEAR_HARVEST: { label: "Menjelang Panen", className: "bg-amber-50 text-amber-800 border-amber-200" },
  HARVESTED: { label: "Sudah Panen", className: "bg-forest-50 text-forest-700 border-forest-100" },
  COMPLETED: { label: "Selesai", className: "bg-forest-50 text-forest-700 border-forest-100" },
  ISSUE_DETECTED: { label: "Perlu Perhatian", className: "bg-rose-50 text-rose-700 border-rose-200" },
};

export const CONDITION_STYLES: Record<string, { label: string; className: string }> = {
  NORMAL: { label: "Normal", className: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  NEEDS_ATTENTION: { label: "Perlu Perhatian", className: "bg-amber-50 text-amber-800 border-amber-200" },
  POTENTIAL_RISK: { label: "Potensi Risiko", className: "bg-rose-50 text-rose-700 border-rose-200" },
};

export const DATA_TYPE_LABELS: Record<string, { label: string; className: string }> = {
  LIVE: { label: "Data Live", className: "bg-emerald-50 text-emerald-700 border-emerald-200" },
  HISTORICAL: { label: "Historis", className: "bg-sky-50 text-sky-700 border-sky-200" },
  SAMPLE: { label: "Data Contoh", className: "bg-amber-50 text-amber-800 border-amber-200" },
};
