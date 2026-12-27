"use client";

import Link from "next/link";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { ArrowRight, ShieldCheck, Store, UserCheck } from "lucide-react";
import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/auth-store";
import type { User } from "@/types";
import { Button, Card, Input } from "@/components/ui/primitives";

const loginSchema = z.object({
  email: z.string().email("Format email tidak valid."),
  password: z.string().min(6, "Kata sandi minimal 6 karakter."),
});

type LoginForm = z.infer<typeof loginSchema>;

export default function LoginPage() {
  const router = useRouter();
  const setSession = useAuthStore((s) => s.setSession);
  const [demoLoading, setDemoLoading] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<LoginForm>({
    resolver: zodResolver(loginSchema),
  });

  const onSubmit = async (values: LoginForm) => {
    try {
      const res = await apiRequest<{ access_token: string; user: User }>("/auth/login", {
        method: "POST",
        body: JSON.stringify(values),
      });
      setSession(res.access_token, res.user);
      toast.success(`Selamat datang kembali, ${res.user.full_name}!`);
      router.push("/dashboard");
    } catch (err: any) {
      toast.error(err?.message || "Gagal masuk. Periksa email dan kata sandi.");
    }
  };

  const handleDemoLogin = async (role: "FARMER" | "BUYER") => {
    setDemoLoading(role);
    try {
      const res = await apiRequest<{ access_token: string; user: User }>("/auth/demo-login", {
        method: "POST",
        body: JSON.stringify({ role }),
      });
      setSession(res.access_token, res.user);
      toast.success(`Mode Demo aktif sebagai ${res.user.full_name}.`);
      router.push("/dashboard");
    } catch (err: any) {
      toast.error(err?.message || "Gagal memulai Mode Demo.");
    } finally {
      setDemoLoading(null);
    }
  };

  return (
    <div className="min-h-screen bg-warmbg flex items-center justify-center p-4">
      <div className="w-full max-w-4xl grid grid-cols-1 md:grid-cols-12 gap-6 items-stretch">
        {/* Left: Mulai Demo Panel */}
        <Card className="md:col-span-6 p-7 bg-forest text-white border-forest-700 flex flex-col justify-between">
          <div>
            <Link href="/" className="inline-flex items-center gap-2.5 mb-6">
              <Image src="/panganku-mark.svg" alt="PANGANKU" width={36} height={36} className="rounded-xl" />
              <span className="font-extrabold text-lg tracking-tight">PANGANKU</span>
            </Link>
            <div className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-[11px] font-semibold text-limefresh-300 mb-3">
              <ShieldCheck className="w-3.5 h-3.5" /> Mode Evaluasi & Demo Instan
            </div>
            <h1 className="text-2xl font-extrabold leading-tight">
              Mulai Demo Tanpa Registrasi
            </h1>
            <p className="text-xs text-white/75 mt-2 leading-relaxed">
              Jelajahi seluruh fitur manajemen budidaya cabai, kalkulasi biaya,
              Purchase Order (`PO-2026-004`), eksekusi tool AI, dan persetujuan
              manusia secara langsung dengan data deterministik terisolasi.
            </p>

            <div className="space-y-3 mt-6">
              <button
                onClick={() => handleDemoLogin("FARMER")}
                disabled={demoLoading !== null}
                className="w-full text-left rounded-xl bg-limefresh text-forest-800 p-4 hover:bg-limefresh-300 transition flex items-center justify-between gap-3 disabled:opacity-60"
              >
                <div className="flex items-center gap-3">
                  <UserCheck className="w-5 h-5 shrink-0" />
                  <div>
                    <div className="text-sm font-bold">
                      {demoLoading === "FARMER" ? "Memuat Petani..." : "Mulai Demo Petani"}
                    </div>
                    <div className="text-[11px] opacity-80">
                      Budi Santoso • demo.petani@agronova.id
                    </div>
                  </div>
                </div>
                <ArrowRight className="w-4 h-4 shrink-0" />
              </button>

              <button
                onClick={() => handleDemoLogin("BUYER")}
                disabled={demoLoading !== null}
                className="w-full text-left rounded-xl bg-white/10 hover:bg-white/20 border border-white/20 text-white p-4 transition flex items-center justify-between gap-3 disabled:opacity-60"
              >
                <div className="flex items-center gap-3">
                  <Store className="w-5 h-5 shrink-0 text-limefresh" />
                  <div>
                    <div className="text-sm font-bold">
                      {demoLoading === "BUYER" ? "Memuat Pembeli..." : "Mulai Demo Pembeli"}
                    </div>
                    <div className="text-[11px] text-white/70">
                      PT Segar Nusantara • demo.pembeli@agronova.id
                    </div>
                  </div>
                </div>
                <ArrowRight className="w-4 h-4 shrink-0" />
              </button>
            </div>
          </div>

          <p className="text-[10px] text-white/55 mt-6">
            Dataset demo dapat direset kapan saja melalui halaman Pengaturan.
          </p>
        </Card>

        {/* Right: Standard Login Form */}
        <Card className="md:col-span-6 p-7 flex flex-col justify-center">
          <h2 className="text-xl font-bold text-charcoal">Masuk ke Akun Anda</h2>
          <p className="text-xs text-[#5d6b5e] mt-1">
            Gunakan email dan kata sandi terdaftar untuk melanjutkan.
          </p>

          <form onSubmit={handleSubmit(onSubmit)} className="space-y-4 mt-6">
            <div>
              <label className="text-xs font-semibold text-charcoal block mb-1.5">
                Email
              </label>
              <Input
                type="email"
                placeholder="petani@contoh.id"
                {...register("email")}
              />
              {errors.email && (
                <p className="text-[11px] text-rose-600 mt-1">{errors.email.message}</p>
              )}
            </div>
            <div>
              <label className="text-xs font-semibold text-charcoal block mb-1.5">
                Kata Sandi
              </label>
              <Input
                type="password"
                placeholder="Minimal 6 karakter"
                {...register("password")}
              />
              {errors.password && (
                <p className="text-[11px] text-rose-600 mt-1">{errors.password.message}</p>
              )}
            </div>

            <Button type="submit" className="w-full" size="lg" disabled={isSubmitting}>
              {isSubmitting ? "Memproses..." : "Masuk Sekarang"}
            </Button>
          </form>

          <p className="text-xs text-center text-[#5d6b5e] mt-6">
            Belum memiliki akun?{" "}
            <Link href="/register" className="text-forest font-semibold hover:underline">
              Daftar di sini
            </Link>
          </p>
        </Card>
      </div>
    </div>
  );
}
