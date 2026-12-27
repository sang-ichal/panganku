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
    primary: "bg-forest text-white hover:bg-forest-700 shadow-sm",
    secondary: "bg-agro text-white hover:bg-agro-600 shadow-sm",
    lime: "bg-limefresh text-forest-800 hover:bg-limefresh-300 font-semibold",
    outline: "bg-white border border-[#d6ddd3] text-charcoal hover:bg-mutedbg/60",
    ghost: "bg-transparent text-charcoal hover:bg-mutedbg/70",
    danger: "bg-rose-600 text-white hover:bg-rose-700 shadow-sm",
  };
  const sizes = {
    sm: "px-3.5 py-1.5 text-xs rounded-full gap-1.5",
    md: "px-4 py-2.5 text-sm rounded-full gap-2",
    lg: "px-5 py-3 text-sm font-semibold rounded-full gap-2",
  };
  return (
    <button
      className={cn(
        "inline-flex items-center justify-center font-medium transition-all duration-150 disabled:opacity-50 disabled:cursor-not-allowed active:scale-[0.98]",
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
  return (
    <div
      className={cn(
        "rounded-[1.4rem] bg-white/80 backdrop-blur-xl border border-white shadow-[0_8px_30px_rgba(20,32,22,0.06),inset_0_1px_0_rgba(255,255,255,0.9)]",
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
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-tight whitespace-nowrap",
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
      "w-full rounded-xl border border-[#d6ddd3] bg-white px-3.5 py-2.5 text-sm text-charcoal placeholder:text-[#7c887c] focus:outline-none focus:ring-2 focus:ring-agro/30 focus:border-agro transition",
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
      "w-full rounded-xl border border-[#d6ddd3] bg-white px-3.5 py-2.5 text-sm text-charcoal focus:outline-none focus:ring-2 focus:ring-agro/30 focus:border-agro transition",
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
      "w-full rounded-xl border border-[#d6ddd3] bg-white px-3.5 py-2.5 text-sm text-charcoal placeholder:text-[#7c887c] focus:outline-none focus:ring-2 focus:ring-agro/30 focus:border-agro transition",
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
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-forest-800/35 backdrop-blur-sm">
      <div
        className={cn(
          "w-full bg-white/90 backdrop-blur-2xl rounded-2xl border border-white shadow-2xl max-h-[90vh] flex flex-col overflow-hidden",
          maxWidth
        )}
      >
        <div className="flex items-start justify-between px-6 py-4 border-b border-[#e8ece5]">
          <div>
            <h3 className="text-base font-bold text-charcoal">{title}</h3>
            {subtitle && (
              <p className="text-xs text-[#5d6b5e] mt-0.5">{subtitle}</p>
            )}
          </div>
          <button
            onClick={onClose}
            aria-label="Tutup"
            className="p-1.5 rounded-lg text-[#5d6b5e] hover:bg-mutedbg transition"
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
      <Info className="w-3.5 h-3.5 text-[#758476]" />
      <span className="pointer-events-none opacity-0 group-hover:opacity-100 transition-opacity absolute bottom-full left-1/2 -translate-x-1/2 mb-2 w-56 rounded-xl bg-forest-800 text-white text-[11px] leading-relaxed p-2.5 shadow-xl z-40">
        {text}
      </span>
    </span>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return (
    <div
      className={cn("animate-pulse rounded-xl bg-mutedbg/90", className)}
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
    <div className="flex flex-col items-center justify-center text-center py-12 px-6 rounded-2xl border border-dashed border-[#cfd7cc] bg-white/70">
      <div className="w-12 h-12 rounded-2xl bg-forest-50 text-forest flex items-center justify-center mb-3">
        <Icon className="w-6 h-6" />
      </div>
      <h4 className="text-sm font-bold text-charcoal">{title}</h4>
      <p className="text-xs text-[#5d6b5e] mt-1 max-w-sm leading-relaxed">
        {description}
      </p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}
