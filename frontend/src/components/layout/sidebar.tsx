"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  BookOpen,
  Gauge,
  Layers,
  LayoutDashboard,
  Map,
  Radio,
  Settings,
  TrendingUp,
  X,
} from "lucide-react";

import { NAV_ITEMS } from "@/lib/navigation";
import { cn } from "@/lib/utils";

const ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  "/dashboard": LayoutDashboard,
  "/map": Map,
  "/geospatial-intelligence": Layers,
  "/indicators": Activity,
  "/nowcasting": Gauge,
  "/forecasting": TrendingUp,
  "/anomalies": AlertTriangle,
  "/data-observatory": Radio,
  "/methodology": BookOpen,
  "/settings": Settings,
};

interface SidebarProps {
  mobileOpen: boolean;
  onCloseMobile: () => void;
}

export function Sidebar({ mobileOpen, onCloseMobile }: SidebarProps) {
  const pathname = usePathname();

  const navContent = (
    <div className="flex h-full flex-col bg-[#080d1a] text-slate-200">
      <div className="flex h-14 items-center justify-between border-b border-slate-800/80 px-4">
        <Link
          href="/dashboard"
          className="flex items-center gap-2.5"
          onClick={onCloseMobile}
        >
          <img
            src="/shadowgdp-mark.svg"
            alt="SHADOWGDP"
            className="h-7 w-7"
          />
          <div>
            <div className="font-mono text-xs font-semibold tracking-widest text-slate-100">
              SHADOWGDP
            </div>
            <div className="text-[10px] tracking-wide text-slate-400">
              ECONOMIC INTELLIGENCE
            </div>
          </div>
        </Link>
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Close navigation menu"
          className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100 lg:hidden"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="px-3 py-3">
        <div className="mb-2 px-2 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
          Intelligence Modules
        </div>
        <nav aria-label="Primary Navigation" className="space-y-1">
          {NAV_ITEMS.map((item) => {
            const Icon = ICONS[item.href] ?? LayoutDashboard;
            const active =
              pathname === item.href ||
              (pathname === "/" && item.href === "/dashboard");

            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={onCloseMobile}
                className={cn(
                  "group flex items-center justify-between rounded-md border px-2.5 py-2 text-xs transition-colors",
                  active
                    ? "border-sky-500/30 bg-sky-500/10 text-sky-300"
                    : "border-transparent text-slate-300 hover:border-slate-800 hover:bg-slate-900/70 hover:text-slate-100"
                )}
              >
                <span className="flex items-center gap-2.5">
                  <Icon
                    className={cn(
                      "h-4 w-4 shrink-0",
                      active
                        ? "text-sky-400"
                        : "text-slate-400 group-hover:text-slate-200"
                    )}
                  />
                  <span className="font-medium">{item.label}</span>
                </span>
                <span className="font-mono text-[10px] text-slate-500">
                  {item.milestone}
                </span>
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="mt-auto border-t border-slate-800/80 p-3">
        <div className="rounded-md border border-slate-800 bg-slate-900/60 p-2.5">
          <div className="flex items-center justify-between text-[11px]">
            <span className="text-slate-400">Pilot Scope</span>
            <span className="font-mono text-sky-300">IN-TN</span>
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-slate-400">
            Tamil Nadu first, extensible to all Indian states and districts.
          </p>
        </div>
      </div>
    </div>
  );

  return (
    <>
      <aside className="hidden w-64 shrink-0 border-r border-slate-800/80 lg:block">
        {navContent}
      </aside>

      {mobileOpen ? (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/70"
            onClick={onCloseMobile}
            aria-hidden="true"
          />
          <aside className="relative z-10 w-64 border-r border-slate-800">
            {navContent}
          </aside>
        </div>
      ) : null}
    </>
  );
}
