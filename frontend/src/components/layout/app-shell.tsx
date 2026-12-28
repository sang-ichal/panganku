"use client";

import React, { useEffect, useRef } from "react";
import Image from "next/image";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  BarChart3,
  Bell,
  Bot,
  ClipboardList,
  LayoutDashboard,
  LogOut,
  Settings,
  Sprout,
  Store,
  Truck,
  Wallet,
} from "lucide-react";
import { useAuthStore } from "@/stores/auth-store";
import { apiRequest } from "@/lib/api";
import { cn } from "@/lib/utils";
import { Skeleton } from "@/components/ui/primitives";

const FARMER_NAV = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/cultivation", label: "Budidaya", icon: Sprout },
  { href: "/finances", label: "Keuangan", icon: Wallet },
  { href: "/marketplace", label: "Marketplace", icon: Store },
  { href: "/purchase-orders", label: "Purchase Order", icon: ClipboardList },
  { href: "/harvest", label: "Panen & Kirim", icon: Truck },
  { href: "/reports", label: "Laporan", icon: BarChart3 },
  { href: "/ai-assistant", label: "Asisten AI", icon: Bot },
  { href: "/notifications", label: "Notifikasi", icon: Bell },
  { href: "/settings", label: "Pengaturan", icon: Settings },
];

const BUYER_NAV = [
  { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
  { href: "/marketplace", label: "Marketplace", icon: Store },
  { href: "/purchase-orders", label: "Purchase Order", icon: ClipboardList },
  { href: "/harvest", label: "Pengiriman", icon: Truck },
  { href: "/reports", label: "Laporan", icon: BarChart3 },
  { href: "/ai-assistant", label: "Asisten AI", icon: Bot },
  { href: "/notifications", label: "Notifikasi", icon: Bell },
  { href: "/settings", label: "Pengaturan", icon: Settings },
];

export function AppShell({
  title,
  subtitle,
  children,
}: {
  title?: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  const pathname = usePathname();
  const router = useRouter();
  const queryClient = useQueryClient();
  const { user, hydrated, clearSession } = useAuthStore();
  const marketCheckInFlight = useRef(false);
  const marketCheckWarned = useRef(false);

  const { data: notifications = [] } = useQuery<any[]>({
    queryKey: ["notifications"],
    queryFn: () => apiRequest("/notifications"),
    enabled: !!user,
    refetchInterval: 15_000,
  });

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  useEffect(() => {
    if (!hydrated || !user) return;
    let active = true;

    const checkMarketPrices = async () => {
      if (marketCheckInFlight.current) return;
      marketCheckInFlight.current = true;
      try {
        const result = await apiRequest<any>("/market/monitor", { method: "POST" });
        marketCheckWarned.current = false;
        if (active && result.notifications_created > 0) {
          queryClient.invalidateQueries({ queryKey: ["notifications"] });
          queryClient.invalidateQueries({ queryKey: ["dashboard-summary"] });
        }
      } catch (err: any) {
        if (active && !marketCheckWarned.current) {
          toast.error(err?.message || "Pemantauan harga pasar gagal. Periksa koneksi feed harga.");
          marketCheckWarned.current = true;
        }
      } finally {
        marketCheckInFlight.current = false;
      }
    };

    void checkMarketPrices();
    const timer = window.setInterval(() => void checkMarketPrices(), 5 * 60 * 1000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, [hydrated, user?.id, queryClient]);

  useEffect(() => {
    if (hydrated && !user) {
      router.replace("/login");
    }
  }, [hydrated, user, router]);

  if (!hydrated || !user) {
    return (
      <div className="min-h-screen p-8 space-y-4">
        <Skeleton className="h-12 w-64" />
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <Skeleton className="h-32" />
          <Skeleton className="h-32" />
          <Skeleton className="h-32" />
        </div>
      </div>
    );
  }

  const navItems = user.role === "BUYER" ? BUYER_NAV : FARMER_NAV;
  const mobileItems = [
    navItems[0],
    navItems[1],
    { href: "/ai-assistant", label: "AI", icon: Bot },
    { href: "/notifications", label: "Notif", icon: Bell },
    { href: "/settings", label: "Akun", icon: Settings },
  ];

  const handleLogout = () => {
    clearSession();
    router.push("/login");
  };

  return (
    <div className="min-h-screen flex">
      {/* Desktop Frosted Forest Sidebar */}
      <aside className="hidden lg:flex flex-col w-64 bg-forest/95 backdrop-blur-2xl text-white sticky top-0 h-screen shrink-0 border-r border-white/15 shadow-2xl">
        <Link href="/dashboard" className="flex items-center gap-3 px-6 py-5 border-b border-white/10">
          <Image src="/panganku-mark.svg" alt="PANGANKU" width={40} height={40} className="rounded-xl" />
          <div>
            <div className="text-base font-extrabold tracking-tight leading-none">
              PANGANKU
            </div>
            <div className="text-[10px] text-white/70 mt-1 font-medium">
              Pangan tumbuh bersama
            </div>
          </div>
        </Link>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const active =
              pathname === item.href ||
              (item.href !== "/dashboard" && pathname.startsWith(item.href));
            const isNotif = item.href === "/notifications";
            return (
              <Link
                key={item.href}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-sm font-medium transition-all",
                  active
                    ? "bg-limefresh text-forest-800 font-semibold shadow-sm"
                    : "text-white/80 hover:bg-white/10 hover:text-white"
                )}
              >
                <div className="relative shrink-0">
                  <Icon className="w-4 h-4" />
                  {isNotif && unreadCount > 0 && (
                    <span className="absolute -top-1 -right-1 w-2 h-2 rounded-full bg-rose-500 ring-2 ring-forest animate-pulse" />
                  )}
                </div>
                <span className="truncate">{item.label}</span>
                {item.href === "/ai-assistant" && !active && (
                  <span className="ml-auto text-[10px] px-1.5 py-0.5 rounded-full bg-white/15 text-limefresh-300 font-semibold">
                    AI
                  </span>
                )}
                {isNotif && unreadCount > 0 && (
                  <span className="ml-auto min-w-[20px] h-5 px-1.5 rounded-full bg-rose-500 text-white text-[10px] font-bold flex items-center justify-center shadow-sm">
                    {unreadCount > 9 ? "9+" : unreadCount}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        <div className="p-4 border-t border-white/10">
          {user.is_demo && (
            <div className="mb-3 rounded-xl bg-white/10 backdrop-blur px-3 py-2 text-[11px] text-limefresh-300 font-medium border border-white/10">
              Mode Demo Aktif — {user.role === "FARMER" ? "Akun Petani" : "Akun Pembeli"}
            </div>
          )}
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-full bg-agro text-white flex items-center justify-center text-xs font-bold shrink-0 ring-2 ring-white/20">
              {user.full_name.slice(0, 2).toUpperCase()}
            </div>
            <div className="min-w-0 flex-1">
              <div className="text-xs font-semibold truncate">{user.full_name}</div>
              <div className="text-[10px] text-white/65 truncate">
                {user.role === "FARMER" ? "Petani" : "Pembeli / Distributor"}
              </div>
            </div>
            <button
              onClick={handleLogout}
              title="Keluar"
              className="p-1.5 rounded-lg text-white/70 hover:bg-white/10 hover:text-white transition"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 pb-[calc(5.25rem+env(safe-area-inset-bottom))] lg:pb-0">
        {/* Frosted Glass Top Bar */}
        <header className="sticky top-0 z-30 bg-white/65 backdrop-blur-xl border-b border-white/70 shadow-sm px-4 lg:px-8 pt-[calc(0.875rem+env(safe-area-inset-top))] pb-3.5 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <Link href="/dashboard" className="lg:hidden shrink-0">
              <Image src="/panganku-mark.svg" alt="PANGANKU" width={32} height={32} className="rounded-lg" />
            </Link>
            <div className="min-w-0">
              <h1 className="text-base lg:text-xl font-bold text-charcoal truncate">
                {title || "PANGANKU"}
              </h1>
              {subtitle && (
                <p className="text-xs text-[#4f5e50] truncate hidden sm:block">
                  {subtitle}
                </p>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <Link
              href="/ai-assistant"
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl bg-forest/10 text-forest border border-forest/15 hover:bg-forest/15 backdrop-blur text-xs font-semibold transition"
            >
              <Bot className="w-3.5 h-3.5" />
              <span className="hidden sm:inline">Tanya PANGANKU AI</span>
            </Link>
            <Link
              href="/notifications"
              aria-label="Notifikasi"
              className="relative p-2 rounded-xl bg-white/80 border border-white/90 text-charcoal hover:bg-white shadow-sm transition"
            >
              <Bell className="w-4 h-4" />
              {unreadCount > 0 && (
                <span className="absolute -top-1.5 -right-1.5 min-w-[18px] h-[18px] px-1 rounded-full bg-rose-500 text-white text-[10px] font-bold flex items-center justify-center shadow animate-pulse">
                  {unreadCount > 9 ? "9+" : unreadCount}
                </span>
              )}
            </Link>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-8 max-w-[1440px] w-full mx-auto">
          {children}
        </main>
      </div>

      {/* Mobile Frosted Bottom Navigation */}
      <nav className="lg:hidden fixed bottom-0 inset-x-0 z-40 bg-white/80 backdrop-blur-xl border-t border-white/80 px-2 pt-1.5 pb-[calc(0.375rem+env(safe-area-inset-bottom))] flex justify-around shadow-lg">
        {mobileItems.map((item) => {
          const Icon = item.icon;
          const active = pathname === item.href || (item.href !== "/dashboard" && pathname.startsWith(item.href));
          const isNotif = item.href === "/notifications";
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "relative flex flex-col items-center gap-0.5 px-3 py-1 rounded-xl text-[10px] font-semibold transition",
                active ? "text-forest bg-forest/10" : "text-[#5c6b5d]"
              )}
            >
              <div className="relative">
                <Icon className="w-5 h-5" />
                {isNotif && unreadCount > 0 && (
                  <span className="absolute -top-1 -right-2 min-w-[15px] h-[15px] px-1 rounded-full bg-rose-500 text-white text-[9px] font-bold flex items-center justify-center">
                    {unreadCount}
                  </span>
                )}
              </div>
              <span>{item.label}</span>
            </Link>
          );
        })}
      </nav>
    </div>
  );
}
