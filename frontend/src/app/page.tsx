"use client";

import Link from "next/link";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  ClipboardCheck,
  ShieldCheck,
  Sprout,
  TrendingUp,
  Truck,
  Wallet,
} from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/auth-store";
import type { User } from "@/types";
import { Button, Card } from "@/components/ui/primitives";

const STEPS = [
  { icon: Wallet, title: "Biaya & Estimasi", desc: "Catat biaya operasional, sistem menghitung harga pokok/kg dan estimasi laba secara otomatis." },
  { icon: Sprout, title: "Monitoring & Cuaca", desc: "Pantau kondisi tanaman berkala; bila ada risiko, estimasi panen dan harga langsung disesuaikan." },
  { icon: Bot, title: "Analisis Agen AI", desc: "PANGANKU AI menggunakan data biaya, proyek, dan harga pasar untuk menilai penawaran PO." },
  { icon: ShieldCheck, title: "Kendali Manusia", desc: "Keputusan kritis seperti menerima/menolak PO wajib melalui gerbang persetujuan manusia." },
  { icon: Truck, title: "Panen & Pengiriman", desc: "Atur jadwal tanam, catat panen aktual, dan kirim pesanan lewat ekspedisi instan hingga selesai." },
];

export default function HomePage() {
  const router = useRouter();
  const setSession = useAuthStore((s) => s.setSession);
  const [loadingRole, setLoadingRole] = useState<string | null>(null);

  const startDemo = async (role: "FARMER" | "BUYER") => {
    setLoadingRole(role);
    try {
      const res = await apiRequest<{ access_token: string; user: User }>("/auth/demo-login", {
        method: "POST",
        body: JSON.stringify({ role }),
      });
      setSession(res.access_token, res.user);
      toast.success(`Masuk sebagai ${role === "FARMER" ? "Petani Demo" : "Pembeli Demo"}!`);
      router.push("/dashboard");
    } catch (err: any) {
      toast.error(err?.message || "Gagal memulai sesi demo.");
    } finally {
      setLoadingRole(null);
    }
  };

  return (
    <div className="relative isolate min-h-screen bg-warmbg text-charcoal">
      <div
        aria-hidden="true"
        className="pointer-events-none fixed inset-0 -z-10 bg-cover bg-center bg-no-repeat opacity-70"
        style={{ backgroundImage: "url('/landing-bg.jpg')" }}
      />
      {/* Top Floating Liquid Glass Navbar */}
      <header className="sticky top-3 z-30 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-3">
        <div className="rounded-2xl liquid-glass-nav px-4 sm:px-6 py-3 flex items-center justify-between">
          <Link href="/" className="flex flex-col items-start gap-0.5">
            <Image
              src="/panganku-logo-dark.png"
              alt="PANGANKU"
              width={190}
              height={50}
              className="h-[50px] w-[190px] object-contain"
            />
            <span className="text-[10px] text-[#354F58] font-medium">
              Agricultural Business Intelligence
            </span>
          </Link>
          <div className="flex items-center gap-2">
            <Link href="/login">
              <Button variant="ghost" size="sm">Masuk</Button>
            </Link>
            <Link href="/register">
              <Button variant="primary" size="sm">Daftar Gratis</Button>
            </Link>
          </div>
        </div>
      </header>

      {/* Hero Section */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-14 pb-16 lg:pt-20 lg:pb-24">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-stretch">
          <div className="lg:col-span-7 space-y-6 rounded-[1.75rem] liquid-glass p-6 sm:p-8 animate-liquid-content">
            <div className="inline-flex items-center gap-2 rounded-full bg-forest-50 border border-forest-100 px-3.5 py-1.5 text-xs font-semibold text-forest">
              <Bot className="w-3.5 h-3.5" />
              Platform Bisnis Pertanian & Kolaborasi Human-AI
            </div>
            <h1 className="text-4xl sm:text-5xl font-extrabold text-charcoal tracking-tight leading-[1.12]">
              Growing with Data,{" "}
              <span className="text-agro">Harvesting with Certainty.</span>
            </h1>
            <p className="text-base sm:text-lg text-[#2B4650] leading-relaxed max-w-2xl">
              PANGANKU membantu petani merencanakan biaya operasional, memantau
              kondisi tanaman cabai, menganalisis harga pasar, dan mengelola{" "}
              <strong>Purchase Order (PO)</strong> bersama agen AI yang dapat
              mengeksekusi tool nyata — tetap di bawah kendali persetujuan Anda.
            </p>

            <div className="flex flex-wrap gap-3 pt-2">
              <Button
              variant="lime"
                size="lg"
                onClick={() => startDemo("FARMER")}
                disabled={loadingRole !== null}
              >
                {loadingRole === "FARMER" ? "Memuat Demo..." : "Mulai Demo Petani"}
                <ArrowRight className="w-4 h-4" />
              </Button>
              <Button
              variant="outline"
                size="lg"
                onClick={() => startDemo("BUYER")}
                disabled={loadingRole !== null}
              >
                {loadingRole === "BUYER" ? "Memuat Demo..." : "Mulai Demo Pembeli"}
              </Button>
              <Link href="/login">
                <Button variant="outline" size="lg">
                  Masuk Akun
                </Button>
              </Link>
            </div>

            <div className="flex flex-wrap items-center gap-x-6 gap-y-2 pt-2 text-xs text-[#354F58]">
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-agro" /> 24 Backend AI Tools Nyata
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-agro" /> Human-in-the-Loop Terverifikasi
              </span>
              <span className="flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-agro" /> Demo Siap Pakai Tanpa Registrasi
              </span>
            </div>
          </div>

          {/* AI analysis preview */}
          <div className="lg:col-span-5">
            <Card className="relative h-full overflow-hidden p-6 liquid-glass-dark text-white space-y-5">
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-[11px] text-limefresh-300 font-semibold uppercase tracking-wider">
                    Contoh Analisis AI • PO-2026-004
                  </div>
                  <div className="text-lg font-bold mt-0.5">
                    Cabai Merah Keriting (500 kg)
                  </div>
                </div>
                <span className="px-2.5 py-1 rounded-full bg-limefresh text-forest-800 text-[11px] font-bold">
                  Layak Diambil
                </span>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-xl bg-white/10 p-3.5">
                  <div className="text-[11px] text-white/70">Harga Ditawarkan</div>
                  <div className="text-lg font-bold tabular-nums mt-0.5">Rp25.000/kg</div>
                </div>
                <div className="rounded-xl bg-white/10 p-3.5">
                  <div className="text-[11px] text-white/70">Biaya Produksi (BEP)</div>
                  <div className="text-lg font-bold tabular-nums mt-0.5">Rp21.000/kg</div>
                </div>
                <div className="rounded-xl bg-white/10 p-3.5">
                  <div className="text-[11px] text-white/70">Laba Bersih Estimasi</div>
                  <div className="text-lg font-bold text-limefresh tabular-nums mt-0.5">
                    Rp2.000.000
                  </div>
                </div>
                <div className="rounded-xl bg-white/10 p-3.5">
                  <div className="text-[11px] text-white/70">Margin Keuntungan</div>
                  <div className="text-lg font-bold text-limefresh tabular-nums mt-0.5">
                    16,0%
                  </div>
                </div>
              </div>

              <div className="rounded-xl bg-white/10 border border-white/15 p-3.5 text-xs text-white/85 flex items-start gap-2.5">
                <ClipboardCheck className="w-4 h-4 text-limefresh shrink-0 mt-0.5" />
                <span>
                  Status: <strong>Menunggu Persetujuan Anda.</strong> Sistem tidak
                  akan menerima PO atau membuat kontrak sebelum Anda menekan{" "}
                  <em>Setujui</em>.
                </span>
              </div>
              <div className="text-[10px] text-white/55">
                *Angka di atas adalah ilustrasi skenario demo deterministik PANGANKU.
              </div>
            </Card>
          </div>
        </div>
      </section>

      <div
        aria-hidden="true"
        className="pointer-events-none fixed right-4 bottom-[calc(1.25rem+env(safe-area-inset-bottom))] z-20 sm:right-6 sm:bottom-6"
      >
        <span className="absolute inset-4 rounded-full bg-limefresh/45 blur-lg" />
        <Image
          src="/panganku-mascot.png"
          alt=""
          width={160}
          height={160}
          className="relative h-28 w-28 object-contain drop-shadow-lg sm:h-36 sm:w-36"
          priority
        />
      </div>

      {/* Workflow Strip */}
      <section className="border-t border-[#DCE8D3] bg-white/80 py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="max-w-2xl mb-10">
            <h2 className="text-2xl font-extrabold text-charcoal">
              Satu Ekosistem Bisnis Pertanian dari Tanam hingga Kirim
            </h2>
            <p className="text-sm text-[#354F58] mt-2">
              Menyatukan perhitungan biaya, monitoring tanaman, perbandingan harga pasar,
              negosiasi PO, dan keputusan berbantuan AI.
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            {STEPS.map((s, idx) => {
              const Icon = s.icon;
              return (
                <Card key={s.title} className="p-5 hover:border-agro/50 transition">
                  <div className="flex items-center justify-between mb-3">
                    <div className="w-9 h-9 rounded-xl bg-forest-50 text-forest flex items-center justify-center">
                      <Icon className="w-5 h-5" />
                    </div>
                    <span className="text-xs font-mono font-bold text-[#49636B]">
                      0{idx + 1}
                    </span>
                  </div>
                  <h3 className="text-sm font-bold text-charcoal">{s.title}</h3>
                  <p className="text-xs text-[#354F58] mt-1.5 leading-relaxed">
                    {s.desc}
                  </p>
                </Card>
              );
            })}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="relative z-10 py-6">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="rounded-2xl liquid-glass-nav px-4 sm:px-6 py-4 flex flex-col sm:flex-row items-center justify-between gap-3 text-xs sm:text-sm text-forest-800">
            <div className="flex items-center gap-2 text-center sm:text-left">
              <TrendingUp className="w-4 h-4 text-forest shrink-0" />
              <span>
                <strong className="font-extrabold">PANGANKU</strong> — Tech League GDG on Campus IPB University 2026
              </span>
            </div>
            <div className="text-center sm:text-right font-medium text-[#2B4650]">
              Menggunakan data sintetis/contoh untuk demonstrasi & evaluasi.
            </div>
          </div>
        </div>
      </footer>
    </div>
  );
}
