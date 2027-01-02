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
  title?: React.ReactNode;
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
  const isAiAssistantPage = pathname.replace(/\/+$/, "") === "/ai-assistant";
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
      {/* Desktop Floating Liquid Glass Sidebar */}
      <aside className="hidden lg:flex flex-col w-64 m-3 rounded-[1.75rem] liquid-glass-sidebar text-white sticky top-3 h-[calc(100vh-1.5rem)] shrink-0 z-30">
        <Link
          href="/dashboard"
          className="flex items-center justify-center px-5 py-2 border-b border-white/10"
        >
          <Image
            src="/panganku-sidebar-logo.png"
            alt="PANGANKU"
            width={3217}
            height={837}
            className="h-[50px] w-full translate-y-[2px] object-contain"
          />
        </Link>

        <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
          {navItems.map((item) => {
            const Icon = item.icon;
            const currentPath = pathname.replace(/\/+$/, "") || "/";
            const active =
              currentPath === item.href ||
              (item.href !== "/dashboard" && currentPath.startsWith(item.href));
            const isNotif = item.href === "/notifications";
            return (
              <Link
                key={item.href}
                href={item.href}
                aria-label={item.href === "/ai-assistant" ? "Asisten AI" : undefined}
                className={cn(
                  "flex items-center gap-3 px-3.5 py-2.5 rounded-2xl text-sm font-medium transition-all duration-300 ease-out active:scale-[0.98]",
                  active
                    ? "liquid-btn-primary text-forest-800 font-semibold"
                    : "text-white/80 hover:bg-white/12 hover:text-white hover:translate-x-0.5"
                )}
              >
                <div className="relative shrink-0">
                  <Icon className="w-4 h-4" />
                  {isNotif && unreadCount > 0 && (
                    <span className="absolute -top-1 -right-1 w-2 h-2 rounded-full bg-rose-500 ring-2 ring-forest animate-pulse" />
                  )}
                </div>
                <span className="truncate">{item.label}</span>
                {item.href === "/ai-assistant" && (
                  <span className="relative ml-auto flex h-8 w-8 shrink-0 items-center justify-center">
                    <span
                      aria-hidden="true"
                      className={`absolute inset-0 rounded-full blur-md ${
                        active ? "bg-amber-100/40" : "bg-limefresh/35"
                      }`}
                    />
                    <Image
                      src={
                        active
                          ? "/panganku-ai-sidebar-badge-active.png"
                          : "/panganku-ai-sidebar-badge.png"
                      }
                      alt="Ikon Asisten AI"
                      width={32}
                      height={32}
                      className={`relative h-8 w-8 rounded-md object-contain ${
                        active
                          ? "drop-shadow-[0_0_5px_rgba(132,255,102,0.45)]"
                          : "drop-shadow-[0_0_4px_rgba(190,255,150,0.3)]"
                      }`}
                    />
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
            <div className="mb-3 rounded-xl bg-skyfresh/15 backdrop-blur px-3 py-2 text-[11px] text-limefresh font-medium border border-skyfresh/25">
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
      <div className="relative isolate flex-1 flex flex-col min-w-0 pb-[calc(5.75rem+env(safe-area-inset-bottom))] lg:pb-0">
        {(pathname === "/dashboard" || pathname === "/dashboard/") && (
          <div
            aria-hidden="true"
            className="pointer-events-none fixed inset-0 -z-10 bg-cover bg-center bg-no-repeat opacity-70"
            style={{ backgroundImage: "url('/dashboard-reports-bg.jpg')" }}
          />
        )}
        {(pathname === "/marketplace" || pathname === "/marketplace/") && (
          <div
            aria-hidden="true"
            className="pointer-events-none fixed inset-0 -z-10 bg-[#F7F9E1] bg-cover bg-center bg-no-repeat opacity-60"
            style={{ backgroundImage: "url('/marketplace-bg.jpg')" }}
          />
        )}
        {(pathname === "/purchase-orders" || pathname === "/purchase-orders/") && (
          <div
            aria-hidden="true"
            className="pointer-events-none fixed inset-0 -z-10 bg-[#F7F9E1] bg-cover bg-center bg-no-repeat opacity-50"
            style={{ backgroundImage: "url('/purchase-orders-bg.jpg')" }}
          />
        )}
        {(pathname === "/reports" || pathname === "/reports/") && (
          <div
            aria-hidden="true"
            className="pointer-events-none fixed inset-0 -z-10 bg-cover bg-center bg-no-repeat opacity-70"
            style={{ backgroundImage: "url('/dashboard-reports-bg.jpg')" }}
          />
        )}
        {(pathname === "/notifications" || pathname === "/notifications/") && (
          <div
            aria-hidden="true"
            className="pointer-events-none fixed inset-0 -z-10 bg-cover bg-center bg-no-repeat opacity-60"
            style={{ backgroundImage: "url('/notifications-bg.jpg')" }}
          />
        )}
        {(pathname === "/ai-assistant" || pathname === "/ai-assistant/") && (
          <div
            aria-hidden="true"
            className="pointer-events-none fixed inset-0 -z-10 bg-cover bg-center bg-no-repeat opacity-50"
            style={{ backgroundImage: "url('/ai-assistant-scene-bg.jpg')" }}
          />
        )}
        {pathname.startsWith("/cultivation") && (
          <div
            aria-hidden="true"
            className="pointer-events-none fixed inset-0 -z-10 bg-cover bg-center bg-no-repeat opacity-60"
            style={{ backgroundImage: "url('/cultivation-bg.jpg')" }}
          />
        )}
        {pathname.startsWith("/finances") && (
          <div
            aria-hidden="true"
            className="pointer-events-none fixed inset-0 -z-10 bg-cover bg-center bg-no-repeat opacity-60"
            style={{ backgroundImage: "url('/finances-bg.jpg')" }}
          />
        )}
        {(pathname === "/harvest" || pathname === "/harvest/") && (
          <div
            aria-hidden="true"
            className="pointer-events-none fixed inset-0 -z-10 bg-cover bg-center bg-no-repeat opacity-60"
            style={{ backgroundImage: "url('/harvest-bg.jpg')" }}
          />
        )}
        {/* Floating Liquid Glass Top Bar */}
        <header className="sticky top-3 z-30 mx-3 lg:mx-6 mt-3 rounded-2xl liquid-glass-nav px-4 lg:px-6 py-3 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <Link href="/dashboard" className="lg:hidden shrink-0">
              <Image
                src="/panganku-main-symbol.png"
                alt="PANGANKU"
                width={32}
                height={32}
                className="rounded-lg bg-forest-800 p-0.5 shadow-sm"
              />
            </Link>
            <div className="min-w-0">
              <h1 className="text-base lg:text-xl font-bold text-charcoal truncate">
                {title || "PANGANKU"}
              </h1>
              {subtitle && (
                <p className="text-xs text-[#354F58] truncate hidden sm:block">
                  {subtitle}
                </p>
              )}
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            {!isAiAssistantPage && (
              <Link
                href="/ai-assistant"
                className="inline-flex items-center gap-1.5 pl-1 pr-3.5 py-1 rounded-full liquid-btn-primary text-xs font-semibold"
              >
                <span className="relative flex h-8 w-8 shrink-0 items-center justify-center">
                  <span
                    aria-hidden="true"
                    className="absolute inset-1 rounded-full bg-limefresh/55 blur-md"
                  />
                  <Image
                    src="/panganku-ai-profile.jpg"
                    alt="PANGANKU AI"
                    width={32}
                    height={32}
                    className="relative h-8 w-8 rounded-full bg-white object-contain drop-shadow-lg"
                  />
                </span>
                <span className="hidden sm:inline">Tanya PANGANKU AI</span>
              </Link>
            )}
            <Link
              href="/notifications"
              aria-label="Notifikasi"
              className="relative p-2.5 rounded-full liquid-btn-outline text-forest"
            >
              <Bell className="w-4 h-4" />
              {unreadCount > 0 && (
                <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-rose-500 text-white text-[10px] font-bold flex items-center justify-center shadow animate-pulse">
                  {unreadCount > 9 ? "9+" : unreadCount}
                </span>
              )}
            </Link>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1440px] w-full mx-auto animate-liquid-content">
          {children}
        </main>
      </div>

      {/* Mobile Floating Liquid Glass Bottom Dock */}
      <nav className="lg:hidden fixed bottom-[calc(0.5rem+env(safe-area-inset-bottom))] inset-x-3 z-40 rounded-2xl liquid-glass-nav px-2 py-1.5 flex justify-around">
        {mobileItems.map((item) => {
          const Icon = item.icon;
          const currentPath = pathname.replace(/\/+$/, "") || "/";
          const active =
            currentPath === item.href ||
            (item.href !== "/dashboard" && currentPath.startsWith(item.href));
          const isNotif = item.href === "/notifications";
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "relative flex flex-col items-center gap-0.5 px-3 py-1.5 rounded-xl text-[10px] font-semibold transition-all duration-200 active:scale-95",
                active ? "liquid-btn-primary text-forest" : "text-[#354F58] hover:bg-white/40"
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
