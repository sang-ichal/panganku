"use client";

import React from "react";
import { Info, X } from "lucide-react";
import { cn } from "@/lib/utils";

export function Button({
  variant = "primary",
  size = "md",
  className,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "outline" | "ghost" | "danger" | "lime";
  size?: "sm" | "md" | "lg";
}) {
  const variants = {
    primary:
      "liquid-btn-primary font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest/40",
    secondary:
      "liquid-btn-secondary font-medium focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-limefresh",
    lime:
      "liquid-btn-primary font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest/40",
    outline:
      "liquid-btn-outline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-skyfresh",
    ghost:
      "bg-transparent text-forest hover:bg-white/45 hover:backdrop-blur-md active:scale-[0.97] transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-forest/25",
    danger:
      "bg-rose-600/90 backdrop-blur-md border border-rose-300/40 text-white hover:bg-rose-600 shadow-sm hover:-translate-y-[1px] active:scale-[0.97] transition-all duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-rose-300",
  };
  const sizes = {
    sm: "px-3.5 py-1.5 text-xs rounded-full gap-1.5",
    md: "px-4 py-2.5 text-sm rounded-full gap-2",
    lg: "px-5 py-3 text-sm font-semibold rounded-full gap-2",
  };
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center font-medium disabled:opacity-50 disabled:cursor-not-allowed disabled:transform-none",
        variants[variant],
        sizes[size],
        className
      )}
      {...props}
    />
  );
}

export function Card({
  className,
  ...props
}: React.HTMLAttributes<HTMLDivElement>) {
  const hasCustomSurface =
    typeof className === "string" &&
    /\b(liquid-glass-dark|glass-dark|bg-forest|bg-amber-|bg-rose-|bg-emerald-|bg-slate-|bg-\[#)/.test(
      className
    );
  return (
    <div
      className={cn(
        "rounded-[1.5rem]",
        hasCustomSurface ? "shadow-[0_14px_36px_rgba(18,41,50,0.18)]" : "liquid-glass",
        className
      )}
      {...props}
    />
  );
}

export function Badge({
  className,
  children,
}: {
  className?: string;
  children: React.ReactNode;
}) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full border backdrop-blur-sm px-2.5 py-0.5 text-[11px] font-semibold tracking-tight whitespace-nowrap shadow-[inset_0_1px_0_rgba(255,255,255,0.45)]",
        className
      )}
    >
      {children}
    </span>
  );
}

export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className, ...props }, ref) => (
  <input
    ref={ref}
    className={cn(
      "w-full rounded-xl liquid-glass-input px-3.5 py-2.5 text-sm text-charcoal placeholder:text-[#405B65] focus:outline-none",
      className
    )}
    {...props}
  />
));
Input.displayName = "Input";

export const Select = React.forwardRef<
  HTMLSelectElement,
  React.SelectHTMLAttributes<HTMLSelectElement>
>(({ className, ...props }, ref) => (
  <select
    ref={ref}
    className={cn(
      "w-full rounded-xl liquid-glass-input px-3.5 py-2.5 text-sm text-charcoal focus:outline-none",
      className
    )}
    {...props}
  />
));
Select.displayName = "Select";

export const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement>
>(({ className, ...props }, ref) => (
  <textarea
    ref={ref}
    className={cn(
      "w-full rounded-xl liquid-glass-input px-3.5 py-2.5 text-sm text-charcoal placeholder:text-[#405B65] focus:outline-none",
      className
    )}
    {...props}
  />
));
Textarea.displayName = "Textarea";

export function Modal({
  open,
  onClose,
  title,
  subtitle,
  children,
  maxWidth = "max-w-xl",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  maxWidth?: string;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-forest-800/35 backdrop-blur-md animate-liquid-fade">
      <div
        className={cn(
          "w-full rounded-[1.75rem] bg-white/80 backdrop-blur-2xl border border-white/80 shadow-[0_24px_60px_rgba(18,41,50,0.22),inset_0_1px_0_rgba(255,255,255,0.9)] max-h-[90vh] flex flex-col overflow-hidden animate-liquid-modal",
          maxWidth
        )}
      >
        <div className="flex items-start justify-between px-6 py-4 border-b border-white/60 bg-white/40">
          <div>
            <h3 className="text-base font-bold text-charcoal">{title}</h3>
            {subtitle && (
              <p className="text-xs text-[#354F58] mt-0.5">{subtitle}</p>
            )}
          </div>
          <button
            onClick={onClose}
            aria-label="Tutup"
            className="p-1.5 rounded-full text-[#354F58] hover:bg-white/70 hover:text-forest transition active:scale-95"
          >
            <X className="w-4 h-4" />
          </button>
        </div>
        <div className="p-6 overflow-y-auto">{children}</div>
      </div>
    </div>
  );
}

export function TooltipInfo({ text }: { text: string }) {
  return (
    <span className="relative group inline-flex items-center ml-1 cursor-help">
      <Info className="w-3.5 h-3.5 text-[#405B65]" />
      <span className="pointer-events-none opacity-0 group-hover:opacity-100 transition-all duration-200 absolute bottom-full left-1/2 -translate-x-1/2 mb-2 w-56 rounded-xl liquid-glass-dark text-white text-[11px] leading-relaxed p-2.5 z-40">
        {text}
      </span>
    </span>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn(
        "animate-pulse rounded-2xl bg-white/45 backdrop-blur-sm border border-white/50",
        className
      )}
    />
  );
}

export function EmptyState({
  icon: Icon,
  title,
  description,
  action,
}: {
  icon: React.ComponentType<{ className?: string }>;
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-12 px-6 rounded-[1.5rem] border border-dashed border-white/75 liquid-glass">
      <div className="w-12 h-12 rounded-2xl bg-limefresh/65 border border-white/80 text-forest flex items-center justify-center mb-3 shadow-sm">
        <Icon className="w-6 h-6" />
      </div>
      <h4 className="text-sm font-bold text-charcoal">{title}</h4>
      <p className="text-xs text-[#354F58] mt-1 max-w-sm leading-relaxed">
        {description}
      </p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
