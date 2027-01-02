"use client";

import Link from "next/link";
import Image from "next/image";
import { useRouter } from "next/navigation";
import { useForm } from "react-hook-form";
import { zodResolver } from "@hookform/resolvers/zod";
import { z } from "zod";
import { toast } from "sonner";
import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/auth-store";
import type { User } from "@/types";
import { Button, Card, Input, Select } from "@/components/ui/primitives";

const registerSchema = z.object({
  full_name: z.string().min(2, "Nama minimal 2 karakter."),
  email: z.string().email("Format email tidak valid."),
  password: z.string().min(6, "Kata sandi minimal 6 karakter."),
  role: z.enum(["FARMER", "BUYER"]),
  phone: z.string().optional(),
  city: z.string().optional(),
  farm_group_name: z.string().optional(),
  company_name: z.string().optional(),
});

type RegisterForm = z.infer<typeof registerSchema>;

export default function RegisterPage() {
  const router = useRouter();
  const setSession = useAuthStore((s) => s.setSession);

  const {
    register,
    handleSubmit,
    watch,
    formState: { errors, isSubmitting },
  } = useForm<RegisterForm>({
    resolver: zodResolver(registerSchema),
    defaultValues: { role: "FARMER", city: "Bogor" },
  });

  const selectedRole = watch("role");

  const onSubmit = async (values: RegisterForm) => {
    try {
      const res = await apiRequest<{ access_token: string; user: User }>("/auth/register", {
        method: "POST",
        body: JSON.stringify(values),
      });
      setSession(res.access_token, res.user);
      toast.success("Akun berhasil dibuat! Selamat datang di PANGANKU.");
      router.push("/dashboard");
    } catch (err: any) {
      toast.error(err?.message || "Gagal mendaftarkan akun.");
    }
  };

  return (
    <div className="min-h-screen bg-warmbg flex items-center justify-center p-4">
      <Card className="w-full max-w-lg p-7">
        <div className="flex items-start justify-between gap-4">
          <div>
            <Link href="/" className="inline-flex items-center gap-2.5 mb-4">
              <Image
                src="/panganku-main-symbol.png"
                alt="PANGANKU"
                width={36}
                height={36}
                className="rounded-lg bg-forest-800 p-1"
              />
              <span className="font-extrabold text-lg text-forest tracking-tight">
                PANGANKU
              </span>
            </Link>
            <h1 className="text-xl font-bold text-charcoal">Daftar Akun Baru</h1>
            <p className="text-xs text-[#354F58] mt-1">
              Pilih peran Anda untuk pengalaman manajemen bisnis pertanian yang sesuai.
            </p>
          </div>
          <Image
            src="/panganku-mascot.png"
            alt="Maskot PANGANKU"
            width={88}
            height={88}
            className="hidden sm:block w-20 h-20 object-contain shrink-0 drop-shadow-sm"
          />
        </div>

        <form onSubmit={handleSubmit(onSubmit)} className="space-y-4 mt-5">
          <div>
            <label className="text-xs font-semibold block mb-1.5">Peran</label>
            <Select {...register("role")}>
              <option value="FARMER">Petani / Kelompok Tani</option>
              <option value="BUYER">Pembeli / Distributor Pangan</option>
            </Select>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1.5">Nama Lengkap</label>
              <Input placeholder="Contoh: Hendra Wijaya" {...register("full_name")} />
              {errors.full_name && <p className="text-[11px] text-rose-600 mt-1">{errors.full_name.message}</p>}
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1.5">Kota / Kabupaten</label>
              <Input placeholder="Bogor" {...register("city")} />
            </div>
          </div>

          {selectedRole === "FARMER" ? (
            <div>
              <label className="text-xs font-semibold block mb-1.5">Nama Kelompok Tani (Opsional)</label>
              <Input placeholder="Kelompok Tani Harapan Subur" {...register("farm_group_name")} />
            </div>
          ) : (
            <div>
              <label className="text-xs font-semibold block mb-1.5">Nama Usaha / Perusahaan</label>
              <Input placeholder="CV Segar Nusantara" {...register("company_name")} />
            </div>
          )}

          <div>
            <label className="text-xs font-semibold block mb-1.5">Email</label>
            <Input type="email" placeholder="nama@email.com" {...register("email")} />
            {errors.email && <p className="text-[11px] text-rose-600 mt-1">{errors.email.message}</p>}
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label className="text-xs font-semibold block mb-1.5">Nomor Telepon</label>
              <Input placeholder="0812..." {...register("phone")} />
            </div>
            <div>
              <label className="text-xs font-semibold block mb-1.5">Kata Sandi</label>
              <Input type="password" placeholder="Min. 6 karakter" {...register("password")} />
              {errors.password && <p className="text-[11px] text-rose-600 mt-1">{errors.password.message}</p>}
            </div>
          </div>

          <Button type="submit" className="w-full" size="lg" disabled={isSubmitting}>
            {isSubmitting ? "Mendaftarkan..." : "Buat Akun PANGANKU"}
          </Button>
        </form>

        <p className="text-xs text-center text-[#354F58] mt-5">
          Sudah punya akun?{" "}
          <Link href="/login" className="text-forest font-semibold hover:underline">
            Masuk di sini
          </Link>
        </p>
      </Card>
    </div>
  );
}
