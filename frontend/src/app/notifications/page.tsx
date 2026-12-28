"use client";

import Link from "next/link";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { Bell, CheckCheck, Info, ShieldAlert } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { Badge, Button, Card, EmptyState } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { formatDateID } from "@/lib/utils";

export default function NotificationsPage() {
  const qc = useQueryClient();

  const { data: notifications = [] } = useQuery<any[]>({
    queryKey: ["notifications"],
    queryFn: () => apiRequest("/notifications"),
  });

  const readMutation = useMutation({
    mutationFn: (id: string) => apiRequest(`/notifications/${id}/read`, { method: "PATCH" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const readAllMutation = useMutation({
    mutationFn: () => apiRequest("/notifications/read-all", { method: "POST" }),
    onSuccess: () => {
      toast.success("Semua notifikasi ditandai sudah dibaca.");
      qc.invalidateQueries({ queryKey: ["notifications"] });
    },
  });

  const severityStyle: Record<string, string> = {
    SUCCESS: "bg-emerald-50 text-emerald-700 border-emerald-200",
    WARNING: "bg-amber-50 text-amber-800 border-amber-200",
    RISK: "bg-rose-50 text-rose-700 border-rose-200",
    INFO: "bg-sky-50 text-sky-700 border-sky-200",
  };

  return (
    <AppShell
      title="Pusat Notifikasi"
      subtitle="Pembaruan Purchase Order, peringatan monitoring tanaman, dan status eksekusi AI."
    >
      <div className="space-y-4 max-w-3xl">
        <div className="flex justify-end">
          <Button
            variant="outline"
            size="sm"
            onClick={() => readAllMutation.mutate()}
            disabled={readAllMutation.isPending || notifications.every((n) => n.is_read)}
          >
            <CheckCheck className="w-4 h-4" /> Tandai Semua Dibaca
          </Button>
        </div>

        {notifications.length === 0 ? (
          <EmptyState
            icon={Bell}
            title="Belum ada notifikasi"
            description="Pemberitahuan penting tentang proyek, PO, dan persetujuan AI akan muncul di sini."
          />
        ) : (
          <div className="space-y-3">
            {notifications.map((n) => (
              <Card
                key={n.id}
                className={`p-4 transition ${!n.is_read ? "border-agro/60 bg-white" : "bg-warmbg/60 opacity-85"}`}
              >
                <div className="flex items-start gap-3">
                  <div className="w-9 h-9 rounded-xl bg-forest-50 text-forest flex items-center justify-center shrink-0">
                    {n.severity === "RISK" || n.severity === "WARNING" ? (
                      <ShieldAlert className="w-4 h-4 text-amber-700" />
                    ) : (
                      <Info className="w-4 h-4" />
                    )}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h3 className="text-sm font-bold text-charcoal">{n.title}</h3>
                      <Badge className={severityStyle[n.severity] || severityStyle.INFO}>
                        {n.category}
                      </Badge>
                    </div>
                    <p className="text-xs text-[#4c5b4e] mt-1 leading-relaxed whitespace-pre-line">{n.message}</p>
                    <div className="flex items-center justify-between mt-3">
                      <span className="text-[11px] text-[#758476]">
                        {formatDateID(n.created_at)}
                      </span>
                      <div className="flex gap-2">
                        {!n.is_read && (
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => readMutation.mutate(n.id)}
                          >
                            Tandai Dibaca
                          </Button>
                        )}
                        {n.link_url && (
                          <Link
                            href={
                              /^\/cultivation\/(?!detail\b)([^/?#]+)$/.test(n.link_url)
                                ? `/cultivation/detail?id=${n.link_url.replace(/^\/cultivation\//, "")}`
                                : n.link_url
                            }
                          >
                            <Button variant="outline" size="sm">Buka</Button>
                          </Link>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}
