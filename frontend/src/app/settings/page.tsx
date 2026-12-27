"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { useMutation, useQuery } from "@tanstack/react-query";
import { toast } from "sonner";
import { Database, RefreshCw, ShieldCheck, UserCheck } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { Badge, Button, Card, Input } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/auth-store";
import type { User } from "@/types";

export default function SettingsPage() {
  const router = useRouter();
  const { user, setSession, refreshUser } = useAuthStore();
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [phone, setPhone] = useState(user?.phone || "");

  const { data: health } = useQuery<any>({
    queryKey: ["api-health"],
    queryFn: () => apiRequest("/health"),
  });

  const updateProfileMutation = useMutation({
    mutationFn: () =>
      apiRequest<User>("/auth/me", {
        method: "PATCH",
        body: JSON.stringify({ full_name: fullName, phone }),
      }),
    onSuccess: async () => {
      await refreshUser();
      toast.success("Profil berhasil diperbarui!");
    },
    onError: (err: any) => toast.error(err?.message || "Gagal memperbarui profil."),
  });

  const resetDemoMutation = useMutation({
    mutationFn: () => apiRequest("/demo/reset", { method: "POST" }),
    onSuccess: async () => {
      toast.success("Dataset demo berhasil dikembalikan ke kondisi awal!");
      if (user?.is_demo) {
        const role = user.role === "BUYER" ? "BUYER" : "FARMER";
        const res = await apiRequest<{ access_token: string; user: User }>("/auth/demo-login", {
          method: "POST",
          body: JSON.stringify({ role }),
        });
        setSession(res.access_token, res.user);
      }
      router.push("/dashboard");
    },
    onError: (err: any) => toast.error(err?.message || "Gagal mereset dataset demo."),
  });

  const switchDemo = async (role: "FARMER" | "BUYER") => {
    try {
      const res = await apiRequest<{ access_token: string; user: User }>("/auth/demo-login", {
        method: "POST",
        body: JSON.stringify({ role }),
      });
      setSession(res.access_token, res.user);
      toast.success(`Beralih ke akun ${role === "FARMER" ? "Petani Demo" : "Pembeli Demo"}.`);
      router.push("/dashboard");
    } catch (err: any) {
      toast.error(err?.message || "Gagal beralih akun demo.");
    }
  };

  return (
    <AppShell
      title="Pengaturan & Status Sistem"
      subtitle="Kelola profil, reset skenario demo deterministik, dan pantau status integrasi backend."
    >
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 max-w-5xl">
        <Card className="lg:col-span-7 p-6 space-y-4">
          <h2 className="text-sm font-bold text-charcoal flex items-center gap-2">
            <UserCheck className="w-4 h-4 text-forest" /> Profil Pengguna
          </h2>
          <div className="space-y-3">
            <div>
              <label className="text-xs font-semibold block mb-1">Email</label>
              <Input value={user?.email || ""} disabled className="bg-mutedbg/50" />
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Nama Lengkap</label>
              <Input value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1">Nomor Telepon</label>
              <Input value={phone} onChange={(e) => setPhone(e.target.value)} />
            </div>
            <Button
              onClick={() => updateProfileMutation.mutate()}
              disabled={updateProfileMutation.isPending}
            >
              {updateProfileMutation.isPending ? "Menyimpan..." : "Simpan Perubahan"}
            </Button>
          </div>
        </Card>

        <div className="lg:col-span-5 space-y-5">
          <Card className="p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-bold flex items-center gap-2">
                <Database className="w-4 h-4 text-agro" /> Status Integrasi
              </h2>
              <Badge
                className={
                  health?.status === "healthy"
                    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                    : "bg-rose-50 text-rose-700 border-rose-200"
                }
              >
                {health?.status === "healthy" ? "Online" : "Cek Backend"}
              </Badge>
            </div>
            <div className="space-y-2 text-xs">
              <div className="flex justify-between">
                <span className="text-[#5d6b5e]">Database</span>
                <span className="font-semibold">
                  {health?.database_connected ? "Terhubung" : "Terputus"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#5d6b5e]">Mesin AI Agent</span>
                <span className="font-semibold font-mono">
                  {health?.integrations?.ai_engine_mode || "-"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#5d6b5e]">Adapter Cuaca</span>
                <span className="font-semibold">
                  {health?.integrations?.weather_adapter || "-"}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-[#5d6b5e]">Adapter Harga Pasar</span>
                <span className="font-semibold">
                  {health?.integrations?.market_price_adapter || "-"}
                </span>
              </div>
            </div>
          </Card>

          <Card className="p-6 space-y-3 border-amber-200 bg-amber-50/40">
            <h2 className="text-sm font-bold text-charcoal flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-amber-700" /> Kontrol Mode Demo Juri
            </h2>
            <p className="text-xs text-[#5d6b5e] leading-relaxed">
              Beralih cepat antara peran Petani dan Pembeli, atau reset seluruh data demo
              agar skenario pengujian dapat diulang secara deterministik.
            </p>
            <div className="flex flex-wrap gap-2">
              <Button variant="outline" size="sm" onClick={() => switchDemo("FARMER")}>
                Akun Petani
              </Button>
              <Button variant="outline" size="sm" onClick={() => switchDemo("BUYER")}>
                Akun Pembeli
              </Button>
            </div>
            <Button
              variant="danger"
              size="sm"
              className="w-full"
              disabled={resetDemoMutation.isPending}
              onClick={() => {
                if (
                  window.confirm(
                    "Kembalikan seluruh dataset demo (proyek, biaya, PO-2026-004, monitoring, dan approval) ke kondisi awal?"
                  )
                ) {
                  resetDemoMutation.mutate();
                }
              }}
            >
              <RefreshCw className="w-3.5 h-3.5" />
              {resetDemoMutation.isPending ? "Mereset..." : "Reset Data Demo"}
            </Button>
          </Card>
        </div>
      </div>
    </AppShell>
  );
}
