"use client";

import { Fragment, type ReactNode, Suspense, useEffect, useRef, useState } from "react";
import Image from "next/image";
import { useSearchParams } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import {
  Activity,
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Send,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Wrench,
  XCircle,
} from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { Badge, Button, Card, Input, Select } from "@/components/ui/primitives";
import { apiRequest } from "@/lib/api";
import { useAuthStore } from "@/stores/auth-store";
import { formatRupiah } from "@/lib/utils";
import type { AgentExecutionLog, AgentMessage, ApprovalRequest } from "@/types";

const FARMER_SUGGESTED_PROMPTS = [
  "Apakah harga PO-2026-004 menguntungkan dan sebaiknya saya terima?",
  "Analisis keuntungan proyek cabai saya.",
  "Bandingkan estimasi keuntungan seluruh proyek saya.",
  "Analisis laporan monitoring tanaman terbaru.",
  "Apa dampak keterlambatan panen 7 hari terhadap pesanan saya?",
  "Ajukan counteroffer Rp26.000/kg untuk PO-2026-004.",
  "Berapa tren harga cabai merah hari ini dan faktor yang memengaruhinya?",
  "Beri rekomendasi musim tanam cabai berdasarkan cuaca dan kondisi pasar.",
  "Apa gejala hama yang umum pada cabai dan langkah pengendaliannya?",
  "Apa berita pertanian atau pangan terbaru yang perlu diperhatikan petani?",
];

const BUYER_SUGGESTED_PROMPTS = [
  "Apakah harga penawaran PO-2026-004 kompetitif dibanding harga pasar saat ini?",
  "Ringkas daftar Purchase Order saya dan status pemenuhannya saat ini.",
  "Ajukan counteroffer Rp24.500/kg untuk PO-2026-004.",
  "Berapa tren harga cabai merah hari ini dan faktor yang memengaruhinya?",
  "Berapa referensi harga pasar cabai rawit merah dan bawang merah saat ini?",
  "Bagaimana kondisi cuaca di sentra produksi dan dampaknya ke pasokan panen?",
  "Apa berita pangan dan pasokan komoditas terbaru yang perlu diantisipasi pembeli?",
  "Bantu evaluasi strategi pembelian 500 kg Cabai Merah Keriting untuk minggu ini.",
];

function renderInlineMarkdown(text: string) {
  const tokenRegex =
    /(\*\*[^*]+\*\*|__[^_]+__|`[^`]+`|\[[^\]]+\]\(https?:\/\/[^)]+\)|\*[^*\n]+\*)/g;
  const parts = text.split(tokenRegex);
  return parts.map((part, index) => {
    if (!part) return null;
    if (
      (part.startsWith("**") && part.endsWith("**")) ||
      (part.startsWith("__") && part.endsWith("__"))
    ) {
      return (
        <strong key={index} className="font-semibold text-charcoal">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith("`") && part.endsWith("`")) {
      return (
        <code
          key={index}
          className="px-1.5 py-0.5 rounded bg-forest-50 text-forest font-mono text-[11px]"
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    const linkMatch = part.match(/^\[([^\]]+)\]\((https?:\/\/[^)]+)\)$/);
    if (linkMatch) {
      return (
        <a
          key={index}
          href={linkMatch[2]}
          target="_blank"
          rel="noreferrer"
          className="font-semibold text-forest underline decoration-forest/35 underline-offset-2 hover:text-agro"
        >
          {linkMatch[1]}
        </a>
      );
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return (
        <em key={index} className="italic text-[#233E48]">
          {part.slice(1, -1)}
        </em>
      );
    }
    return <Fragment key={index}>{part}</Fragment>;
  });
}

function renderAssistantMarkdown(content: string) {
  const lines = content.replace(/\r\n/g, "\n").split("\n");
  const blocks: ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const raw = lines[i];
    const trimmed = raw.trim();

    if (!trimmed) {
      i += 1;
      continue;
    }

    // Horizontal rule
    if (/^([-*_]){3,}$/.test(trimmed)) {
      blocks.push(<hr key={`hr-${i}`} className="my-2.5 border-[#DCE8D3]" />);
      i += 1;
      continue;
    }

    // Headings (#, ##, ###, ####)
    const headingMatch = trimmed.match(/^(#{1,4})\s+(.+)$/);
    if (headingMatch) {
      const level = headingMatch[1].length;
      const headingText = headingMatch[2];
      const cls =
        level <= 2
          ? "text-[13px] font-bold text-forest pt-2 pb-1 border-b border-forest/15"
          : "text-xs font-bold text-forest pt-2 pb-0.5";
      blocks.push(
        <h4 key={`h-${i}`} className={cls}>
          {renderInlineMarkdown(headingText)}
        </h4>
      );
      i += 1;
      continue;
    }

    // Blockquote
    if (trimmed.startsWith("> ")) {
      const quoteLines: string[] = [];
      while (i < lines.length && lines[i].trim().startsWith("> ")) {
        quoteLines.push(lines[i].trim().replace(/^>\s?/, ""));
        i += 1;
      }
      blocks.push(
        <blockquote
          key={`bq-${i}`}
          className="border-l-2 border-agro bg-forest-50/70 pl-3 py-1.5 rounded-r-lg text-[#233E48]"
        >
          {quoteLines.map((ql, idx) => (
            <p key={idx} className="leading-relaxed">
              {renderInlineMarkdown(ql)}
            </p>
          ))}
        </blockquote>
      );
      continue;
    }

    // Unordered list (* item or - item)
    if (/^[-*•]\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^[-*•]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*•]\s+/, ""));
        i += 1;
      }
      blocks.push(
        <ul key={`ul-${i}`} className="list-disc pl-4 space-y-1 text-charcoal">
          {items.map((item, idx) => (
            <li key={idx} className="leading-relaxed marker:text-agro">
              {renderInlineMarkdown(item)}
            </li>
          ))}
        </ul>
      );
      continue;
    }

    // Ordered list (1. item)
    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ""));
        i += 1;
      }
      blocks.push(
        <ol key={`ol-${i}`} className="list-decimal pl-4 space-y-1 text-charcoal">
          {items.map((item, idx) => (
            <li key={idx} className="leading-relaxed marker:font-semibold marker:text-forest">
              {renderInlineMarkdown(item)}
            </li>
          ))}
        </ol>
      );
      continue;
    }

    // Markdown table
    if (
      trimmed.startsWith("|") &&
      i + 1 < lines.length &&
      /^\|?[\s:-]+\|/.test(lines[i + 1].trim())
    ) {
      const parseRow = (row: string) =>
        row
          .trim()
          .replace(/^\||\|$/g, "")
          .split("|")
          .map((cell) => cell.trim());
      const headers = parseRow(trimmed);
      i += 2; // skip header + separator
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().startsWith("|")) {
        rows.push(parseRow(lines[i]));
        i += 1;
      }
      blocks.push(
        <div key={`tbl-${i}`} className="overflow-x-auto my-1.5 rounded-lg border border-[#DCE8D3]">
          <table className="w-full text-left text-[11px]">
            <thead className="bg-forest-50 text-forest">
              <tr>
                {headers.map((h, idx) => (
                  <th key={idx} className="px-2.5 py-1.5 font-semibold">
                    {renderInlineMarkdown(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-[#DCE8D3] bg-white">
              {rows.map((r, rIdx) => (
                <tr key={rIdx}>
                  {r.map((c, cIdx) => (
                    <td key={cIdx} className="px-2.5 py-1.5">
                      {renderInlineMarkdown(c)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      );
      continue;
    }

    // Regular paragraph (merge consecutive plain lines)
    const paraLines: string[] = [];
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !/^(#{1,4}\s+|[-*•]\s+|\d+\.\s+|>\s|([-*_]){3,}$|\|)/.test(lines[i].trim())
    ) {
      paraLines.push(lines[i].trim());
      i += 1;
    }
    blocks.push(
      <p key={`p-${i}`} className="leading-relaxed">
        {renderInlineMarkdown(paraLines.join(" "))}
      </p>
    );
  }

  return <div className="space-y-2">{blocks}</div>;
}

function AIAssistantHeaderLogo() {
  return (
    <Image
      src="/panganku-ai-wordmark-dark.png"
      alt="PANGANKU AI"
      width={1735}
      height={417}
      className="h-[57px] w-auto max-w-full object-contain"
    />
  );
}

export default function AIAssistantPage() {
  return (
    <Suspense
      fallback={
        <AppShell title={<AIAssistantHeaderLogo />}>
          <Card className="p-8 text-center text-sm text-[#354F58]">Memuat workspace AI...</Card>
        </AppShell>
      }
    >
      <AIAssistantContent />
    </Suspense>
  );
}

function AIAssistantContent() {
  const user = useAuthStore((s) => s.user);
  const isBuyer = user?.role === "BUYER";
  const suggestedPrompts = isBuyer ? BUYER_SUGGESTED_PROMPTS : FARMER_SUGGESTED_PROMPTS;
  const qc = useQueryClient();
  const searchParams = useSearchParams();
  const autoSentRef = useRef(false);

  const [conversationId, setConversationId] = useState<string | null>(null);
  const [messages, setMessages] = useState<AgentMessage[]>([]);
  const [logs, setLogs] = useState<AgentExecutionLog[]>([]);
  const [approvals, setApprovals] = useState<ApprovalRequest[]>([]);
  const [input, setInput] = useState("");
  const [projectId, setProjectId] = useState("");
  const [poId, setPoId] = useState("");
  const [engineMode, setEngineMode] = useState<string>("deterministic_local");
  const [expandedLogId, setExpandedLogId] = useState<string | null>(null);
  const [decisionNotes, setDecisionNotes] = useState<Record<string, string>>({});

  const { data: toolsInfo } = useQuery<any>({
    queryKey: ["agent-tools"],
    queryFn: () => apiRequest("/agent/tools"),
  });

  const { data: projects = [] } = useQuery<any[]>({
    queryKey: ["cultivation-projects-all"],
    queryFn: () => apiRequest("/cultivation/projects?status=ALL"),
    enabled: !!user && !isBuyer,
  });

  const { data: pos = [] } = useQuery<any[]>({
    queryKey: ["purchase-orders-all"],
    queryFn: () => apiRequest("/purchase-orders?status=ALL"),
  });

  const { data: dbApprovals = [], refetch: refetchApprovals } = useQuery<ApprovalRequest[]>({
    queryKey: ["agent-approvals"],
    queryFn: () => apiRequest("/agent/approvals"),
    refetchInterval: 10_000,
  });

  useEffect(() => {
    if (toolsInfo?.engine_mode) setEngineMode(toolsInfo.engine_mode);
  }, [toolsInfo]);

  useEffect(() => {
    if (dbApprovals.length > 0) {
      setApprovals((prev) => {
        const merged = new Map<string, ApprovalRequest>();
        for (const a of dbApprovals) merged.set(a.id, a);
        for (const a of prev) if (!merged.has(a.id)) merged.set(a.id, a);
        return Array.from(merged.values());
      });
    }
  }, [dbApprovals]);

  const chatMutation = useMutation({
    mutationFn: (payload: { text: string; projId?: string; po?: string }) =>
      apiRequest<any>("/agent/chat", {
        method: "POST",
        body: JSON.stringify({
          conversation_id: conversationId || undefined,
          message: payload.text,
          project_id: payload.projId || projectId || undefined,
          purchase_order_id: payload.po || poId || undefined,
        }),
      }),
    onSuccess: (res) => {
      setConversationId(res.conversation_id);
      setEngineMode(res.engine_mode);
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      setLogs(res.execution_logs || []);
      if (res.approval_request) {
        setApprovals((prev) => [
          res.approval_request,
          ...prev.filter((a) => a.id !== res.approval_request.id),
        ]);
      }
      refetchApprovals();
    },
    onError: (err: any) => toast.error(err?.message || "Gagal berkomunikasi dengan PANGANKU AI."),
  });

  // Contextual auto-load & auto-run when arriving from PO / Cultivation / Marketplace / Dashboard
  useEffect(() => {
    const qProject = searchParams.get("project_id") || "";
    const qPo = searchParams.get("po_id") || "";
    const qPrompt = searchParams.get("prompt") || "";

    if (qProject) setProjectId(qProject);
    if (qPo) setPoId(qPo);
    if (qPrompt && !autoSentRef.current) {
      autoSentRef.current = true;
      chatMutation.mutate({ text: qPrompt, projId: qProject, po: qPo });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [searchParams]);

  const decideMutation = useMutation({
    mutationFn: ({ id, decision }: { id: string; decision: "APPROVE" | "REJECT" }) =>
      apiRequest<ApprovalRequest>(`/agent/approvals/${id}/decide`, {
        method: "POST",
        body: JSON.stringify({
          decision,
          decision_note: decisionNotes[id] || undefined,
        }),
      }),
    onSuccess: (updated) => {
      setApprovals((prev) => prev.map((a) => (a.id === updated.id ? updated : a)));
      toast.success(
        updated.status === "EXECUTED"
          ? "Persetujuan diterima! Aksi dieksekusi & diverifikasi di database."
          : "Aksi ditolak. Data tetap aman tanpa perubahan."
      );
      qc.invalidateQueries({ queryKey: ["purchase-orders"] });
      qc.invalidateQueries({ queryKey: ["dashboard-summary"] });
      qc.invalidateQueries({ queryKey: ["agent-approvals"] });
      qc.invalidateQueries({ queryKey: ["notifications"] });
    },
    onError: (err: any) => toast.error(err?.message || "Gagal memproses persetujuan."),
  });

  const handleSend = (text?: string) => {
    const msg = (text ?? input).trim();
    if (!msg || chatMutation.isPending) return;
    setInput("");
    chatMutation.mutate({ text: msg });
  };

  const pendingCount = approvals.filter((a) => a.status === "PENDING").length;

  return (
    <AppShell
      title={<AIAssistantHeaderLogo />}
      subtitle={
        isBuyer
          ? "Evaluasi harga PO dibanding pasar, pantau pesanan & pasokan komoditas, cuaca sentra produksi, dan berita pangan terkini."
          : "Tanya proyek, PO, harga pasar, cuaca, musim tanam, hama, atau berita pertanian — terintegrasi dengan BMKG, berita eksternal, dan gerbang Human-in-the-Loop."
      }
    >
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        <div className="xl:col-span-8 space-y-4">
          {/* Context Bar */}
          <Card className="p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <Badge className="bg-forest text-white border-forest">
                <Wrench className="w-3 h-3" /> {toolsInfo?.count || 24} Tools Aktif
              </Badge>
              <Badge className="bg-forest-50 text-forest border-forest-100">
                {isBuyer ? "Mode Pembeli" : "Mode Petani"}
              </Badge>
              <Badge
                className={
                  engineMode === "gemini"
                    ? "bg-emerald-50 text-emerald-700 border-emerald-200"
                    : "bg-amber-50 text-amber-800 border-amber-200"
                }
              >
                {engineMode === "gemini"
                  ? "Mesin: Gemini API"
                  : "Mesin: Orkestrator Deterministik Lokal"}
              </Badge>
              {pendingCount > 0 && (
                <Badge className="bg-rose-500 text-white border-rose-600 animate-pulse">
                  {pendingCount} Menunggu Persetujuan Anda
                </Badge>
              )}
            </div>
            <div className="flex flex-wrap items-center gap-2">
              {!isBuyer && (
                <Select
                  className="w-auto py-1.5 text-xs max-w-[200px]"
                  value={projectId}
                  onChange={(e) => setProjectId(e.target.value)}
                >
                  <option value="">Proyek Aktif (Otomatis)</option>
                  {projects.map((p) => (
                    <option key={p.id} value={p.id}>
                      {p.name}
                    </option>
                  ))}
                </Select>
              )}
              <Select
                className="w-auto py-1.5 text-xs max-w-[180px]"
                value={poId}
                onChange={(e) => setPoId(e.target.value)}
              >
                <option value="">PO Aktif (Otomatis)</option>
                {pos.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.po_number} ({p.commodity})
                  </option>
                ))}
              </Select>
            </div>
          </Card>

          {/* Suggested Prompts */}
          <div className="flex flex-wrap gap-2">
            {suggestedPrompts.map((p) => (
              <button
                key={p}
                onClick={() => handleSend(p)}
                disabled={chatMutation.isPending}
                className="text-left text-[11px] font-medium px-3 py-1.5 rounded-full bg-white/75 backdrop-blur border border-white hover:border-agro hover:bg-forest-50 text-charcoal transition disabled:opacity-50"
              >
                {p}
              </button>
            ))}
          </div>

          {/* Messages Panel */}
          <Card className="p-5 min-h-[340px] max-h-[520px] overflow-y-auto space-y-4">
            {messages.length === 0 ? (
              <div className="py-8 text-center space-y-2.5">
                <div className="relative mx-auto w-32 h-32 flex items-center justify-center">
                  <span
                    aria-hidden="true"
                    className="absolute inset-2 rounded-full bg-gradient-to-tr from-limefresh/55 via-skyfresh/45 to-transparent blur-sm"
                  />
                  <Image
                    src="/panganku-mascot.png"
                    alt="Maskot PANGANKU"
                    width={128}
                    height={128}
                    className="relative w-32 h-32 object-contain drop-shadow-md"
                  />
                </div>
                <h3 className="text-sm font-bold text-charcoal">
                  {isBuyer
                    ? "Siap Membantu Analisis Pembelian & Pasokan Anda"
                    : "Siap Menganalisis Masalah Bisnis Pertanian Anda"}
                </h3>
                <p className="text-xs text-[#2F4A54] max-w-md mx-auto leading-relaxed">
                  {isBuyer
                    ? "Pilih contoh pertanyaan pembeli di atas, atau klik Tanya AI dari kartu PO / Marketplace untuk mengevaluasi harga pasar dan pasokan."
                    : "Klik tombol Tanya AI langsung dari kartu PO, Proyek, atau Marketplace — atau ketik pertanyaan di bawah."}
                </p>
              </div>
            ) : (
              messages.map((m) => (
                <div
                  key={m.id}
                  className={`flex items-end gap-2.5 ${m.role === "USER" ? "justify-end" : "justify-start"}`}
                >
                  {m.role === "ASSISTANT" && (
                    <Image
                      src="/panganku-mascot-avatar.png"
                      alt="PANGANKU AI"
                      width={32}
                      height={32}
                      className="w-8 h-8 rounded-full bg-limefresh/45 border border-[#DCE8D3] object-cover shrink-0 shadow-sm"
                    />
                  )}
                  <div
                    className={`max-w-[85%] rounded-2xl px-4 py-3 text-xs leading-relaxed ${
                      m.role === "USER"
                        ? "bg-forest text-white shadow-sm"
                        : "bg-white/90 border border-[#DCE8D3] text-charcoal space-y-3 shadow-sm"
                    }`}
                  >
                    {m.role === "USER" ? (
                      <div className="whitespace-pre-line">{m.content}</div>
                    ) : (
                      renderAssistantMarkdown(m.content)
                    )}

                    {m.role === "ASSISTANT" &&
                      m.structured_data?.external_news &&
                      m.structured_data.external_news.length > 0 && (
                        <div className="space-y-2 pt-2 border-t border-[#DCE8D3]">
                          {m.structured_data.external_news.slice(0, 3).map((article, index) => (
                            <a
                              key={`${article.link}-${index}`}
                              href={article.link}
                              target="_blank"
                              rel="noreferrer"
                              className="block rounded-lg bg-warmbg/80 border border-[#DCE8D3] px-3 py-2 hover:border-agro transition"
                            >
                              <div className="text-[11px] font-semibold text-charcoal leading-snug">
                                {article.title}
                              </div>
                              <div className="text-[10px] text-[#354F58] mt-1">
                                Sumber: {article.source || "Google News"}
                              </div>
                            </a>
                          ))}
                        </div>
                      )}

                    {m.structured_data?.metrics && m.structured_data.metrics.length > 0 && (
                      <div className="grid grid-cols-2 sm:grid-cols-3 gap-2 pt-2 border-t border-[#DCE8D3]">
                        {m.structured_data.metrics.map((met) => (
                          <div key={met.label} className="bg-warmbg/80 rounded-xl p-2.5 border border-[#DCE8D3]">
                            <div className="text-[10px] text-[#354F58]">{met.label}</div>
                            <div className="text-xs font-extrabold text-forest tabular-nums mt-0.5">
                              {met.value}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}

                    {m.structured_data?.risks && m.structured_data.risks.length > 0 && (
                      <div className="text-[11px] bg-amber-50/90 border border-amber-200 rounded-xl p-2.5 text-amber-900">
                        <strong>Potensi Risiko:</strong> {m.structured_data.risks.join(" ")}
                      </div>
                    )}
                  </div>
                </div>
              ))
            )}
            {chatMutation.isPending && (
              <div className="flex items-center gap-2 text-xs text-forest font-medium animate-pulse">
                <Bot className="w-4 h-4" />
                Menjalankan orkestrasi multi-langkah & memanggil backend tools...
              </div>
            )}
          </Card>

          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="flex gap-2"
          >
            <Input
              placeholder={
                isBuyer
                  ? "Contoh: Apakah harga PO-2026-004 kompetitif dibanding harga pasar hari ini?"
                  : "Contoh: Berapa tren harga cabai hari ini atau kapan musim tanam terbaik?"
              }
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={chatMutation.isPending}
              className="bg-white/80 backdrop-blur"
            />
            <Button type="submit" disabled={chatMutation.isPending || !input.trim()}>
              <Send className="w-4 h-4" />
              Kirim
            </Button>
          </form>

          {/* Human-in-the-Loop Approval Cards */}
          <section className="space-y-3 pt-2">
            <h3 className="text-sm font-bold text-charcoal flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-forest" />
              Gerbang Persetujuan Manusia (Human-in-the-Loop)
            </h3>
            {approvals.length === 0 ? (
              <Card className="p-4 text-xs text-[#354F58]">
                Belum ada permintaan persetujuan tertunda. Tanyakan analisis PO atau ajukan aksi kritis agar sistem menyiapkan kartu persetujuan di sini.
              </Card>
            ) : (
              approvals.map((a) => {
                const isPending = a.status === "PENDING";
                const isExecuted = a.status === "EXECUTED";
                const isRejected = a.status === "REJECTED";
                return (
                  <Card
                    key={a.id}
                    className={`p-5 space-y-3 border-2 ${
                      isPending
                        ? "border-amber-300 bg-amber-50/75"
                        : isExecuted
                        ? "border-emerald-300 bg-emerald-50/70"
                        : "border-white/80"
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-mono text-xs font-bold text-forest">
                            {a.action_type}
                          </span>
                          <Badge
                            className={
                              isPending
                                ? "bg-amber-100 text-amber-800 border-amber-300"
                                : isExecuted
                                ? "bg-emerald-100 text-emerald-800 border-emerald-300"
                                : "bg-rose-100 text-rose-700 border-rose-300"
                            }
                          >
                            {isPending
                              ? "Menunggu Persetujuan"
                              : isExecuted
                              ? "Dieksekusi & Terverifikasi"
                              : isRejected
                              ? "Ditolak"
                              : a.status}
                          </Badge>
                        </div>
                        <p className="text-xs text-charcoal mt-1.5 leading-relaxed">
                          {a.reasoning_summary}
                        </p>
                      </div>
                    </div>

                    {a.financial_impact && Object.keys(a.financial_impact).length > 0 && (
                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
                        <div className="bg-white/80 rounded-lg p-2.5 border border-[#DCE8D3]">
                          <span className="text-[10px] text-[#354F58] block">Pendapatan</span>
                          <span className="font-bold">
                            {formatRupiah(a.financial_impact.gross_revenue)}
                          </span>
                        </div>
                        <div className="bg-white/80 rounded-lg p-2.5 border border-[#DCE8D3]">
                          <span className="text-[10px] text-[#354F58] block">Biaya</span>
                          <span className="font-bold">
                            {formatRupiah(a.financial_impact.total_costs)}
                          </span>
                        </div>
                        <div className="bg-white/80 rounded-lg p-2.5 border border-[#DCE8D3]">
                          <span className="text-[10px] text-[#354F58] block">Laba Bersih</span>
                          <span className="font-bold text-forest">
                            {formatRupiah(a.financial_impact.net_profit)}
                          </span>
                        </div>
                        <div className="bg-white/80 rounded-lg p-2.5 border border-[#DCE8D3]">
                          <span className="text-[10px] text-[#354F58] block">Margin</span>
                          <span className="font-bold text-forest">
                            {a.financial_impact.profit_margin_pct}%
                          </span>
                        </div>
                      </div>
                    )}

                    {isPending && (
                      <div className="space-y-3 pt-2 border-t border-amber-200/70">
                        <Input
                          placeholder="Catatan keputusan Anda (opsional)..."
                          className="text-xs bg-white"
                          value={decisionNotes[a.id] || ""}
                          onChange={(e) =>
                            setDecisionNotes({ ...decisionNotes, [a.id]: e.target.value })
                          }
                        />
                        <div className="flex flex-wrap gap-2 justify-end">
                          <Button
                            variant="danger"
                            size="sm"
                            disabled={decideMutation.isPending}
                            onClick={() => decideMutation.mutate({ id: a.id, decision: "REJECT" })}
                          >
                            <XCircle className="w-3.5 h-3.5" /> Tolak Aksi
                          </Button>
                          <Button
                            variant="primary"
                            size="sm"
                            disabled={decideMutation.isPending}
                            onClick={() => decideMutation.mutate({ id: a.id, decision: "APPROVE" })}
                          >
                            <CheckCircle2 className="w-3.5 h-3.5" /> Setujui & Eksekusi
                          </Button>
                        </div>
                      </div>
                    )}

                    {a.verification_result && (
                      <div className="text-[11px] bg-white/85 border border-[#DCE8D3] rounded-xl p-3 font-mono text-forest overflow-x-auto">
                        <strong>Verifikasi Pasca-Eksekusi:</strong>{" "}
                        {JSON.stringify(a.verification_result)}
                      </div>
                    )}
                  </Card>
                );
              })
            )}
          </section>
        </div>

        {/* Right Panel: Real Tool Execution Timeline */}
        <Card className="xl:col-span-4 p-5 space-y-4 sticky top-24">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-bold text-charcoal flex items-center gap-2">
              <Activity className="w-4 h-4 text-agro" />
              Aktivitas Eksekusi Agen
            </h3>
            <Badge className="bg-forest-50 text-forest border-forest-100">
              {logs.length} langkah
            </Badge>
          </div>
          <p className="text-[11px] text-[#354F58]">
            Menampilkan pemanggilan tool nyata ke backend FastAPI beserta input/output JSON asli.
          </p>

          {logs.length === 0 ? (
            <div className="text-xs text-[#405B65] bg-white/50 border border-dashed border-[#C0D6B6] rounded-xl p-6 text-center">
              Kirim pertanyaan ke PANGANKU AI untuk melihat analisis dan sumber data yang digunakan.
            </div>
          ) : (
            <div className="space-y-2 max-h-[540px] overflow-y-auto pr-1">
              {logs.map((log) => {
                const expanded = expandedLogId === log.id;
                const isWait = log.status === "AWAITING_APPROVAL";
                const isFail = log.status === "FAILED";
                return (
                  <div
                    key={log.id}
                    className={`rounded-xl border p-3 text-xs transition ${
                      isWait
                        ? "bg-amber-50/90 border-amber-200"
                        : isFail
                        ? "bg-rose-50/90 border-rose-200"
                        : "bg-white/70 border-white"
                    }`}
                  >
                    <button
                      onClick={() => setExpandedLogId(expanded ? null : log.id)}
                      className="w-full text-left flex items-start gap-2"
                    >
                      {isWait ? (
                        <ShieldAlert className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                      ) : isFail ? (
                        <XCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
                      ) : (
                        <CheckCircle2 className="w-4 h-4 text-agro shrink-0 mt-0.5" />
                      )}
                      <div className="flex-1 min-w-0">
                        <div className="font-semibold text-charcoal leading-snug">
                          {log.step_order}. {log.step_name}
                        </div>
                        <div className="flex items-center gap-2 mt-1 text-[10px] text-[#354F58]">
                          {log.tool_name && (
                            <span className="font-mono bg-white px-1.5 py-0.5 rounded border border-[#DCE8D3]">
                              {log.tool_name}
                            </span>
                          )}
                          <span className="inline-flex items-center gap-0.5">
                            <Clock className="w-2.5 h-2.5" /> {log.duration_ms} ms
                          </span>
                        </div>
                      </div>
                      {expanded ? (
                        <ChevronDown className="w-3.5 h-3.5 text-[#405B65] shrink-0" />
                      ) : (
                        <ChevronRight className="w-3.5 h-3.5 text-[#405B65] shrink-0" />
                      )}
                    </button>

                    {expanded && (
                      <div className="mt-2.5 pt-2 border-t border-[#DCE8D3] space-y-2">
                        <div>
                          <div className="text-[10px] font-bold text-[#354F58]">INPUT:</div>
                          <pre className="text-[10px] font-mono bg-white p-2 rounded-lg border overflow-x-auto max-h-28">
                            {JSON.stringify(log.tool_input, null, 2)}
                          </pre>
                        </div>
                        <div>
                          <div className="text-[10px] font-bold text-[#354F58]">OUTPUT:</div>
                          <pre className="text-[10px] font-mono bg-white p-2 rounded-lg border overflow-x-auto max-h-40">
                            {JSON.stringify(log.tool_output, null, 2)}
                          </pre>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </Card>
      </div>
    </AppShell>
  );
}
