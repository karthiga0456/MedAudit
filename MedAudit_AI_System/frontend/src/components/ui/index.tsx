import { ReactNode } from "react";
import { cn } from "@/lib/utils";

// ── Card ──────────────────────────────────────────────────────────────────────
export function Card({ children, className }: { children: ReactNode; className?: string }) {
  return <div className={cn("card-professional", className)}>{children}</div>;
}

// ── Badge ────────────────────────────────────────────────────────────────────
const badgeVariants = {
  red:    "bg-accent-red/10 text-accent-red border-accent-red/20",
  green:  "bg-accent-green/10 text-accent-green border-accent-green/20",
  gold:   "bg-accent-gold/10 text-accent-gold border-accent-gold/20",
  purple: "bg-accent-purple/10 text-accent-purple border-accent-purple/20",
  cyan:   "bg-accent-cyan/10 text-accent-cyan border-accent-cyan/20",
  gray:   "bg-bg-overlay text-text-muted border-border",
};
export function Badge({ children, variant = "gray" }: { children: ReactNode; variant?: keyof typeof badgeVariants }) {
  return <span className={cn("text-xs font-mono px-2 py-0.5 rounded-full border", badgeVariants[variant])}>{children}</span>;
}

// ── RiskBadge ─────────────────────────────────────────────────────────────────
const riskVariants: Record<string, keyof typeof badgeVariants> = {
  critical: "red", high: "red", medium: "gold", low: "green", minimal: "cyan",
};
export function RiskBadge({ level }: { level: string }) {
  return <Badge variant={riskVariants[level] ?? "gray"}>{level?.toUpperCase()}</Badge>;
}

// ── Button ────────────────────────────────────────────────────────────────────
const btnVariants = {
  primary: "bg-gradient-to-r from-accent-cyan to-accent-blue text-bg-base hover:from-accent-cyan/90 hover:to-accent-blue/90",
  outline: "border-2 border-border text-text-secondary hover:bg-bg-overlay hover:border-accent-cyan/50",
  danger:  "bg-gradient-to-r from-accent-red to-red-500 text-white hover:from-accent-red/90 hover:to-red-500/90",
};
export function Button({
  children, onClick, variant = "primary", size = "md", disabled, className, type = "button",
}: {
  children: ReactNode; onClick?: () => void; variant?: keyof typeof btnVariants;
  size?: "sm" | "md"; disabled?: boolean; className?: string; type?: "button" | "submit";
}) {
  const sizeClass = size === "sm" ? "px-4 py-2 text-sm" : "px-6 py-3 text-base";
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={cn("btn-professional rounded-xl font-semibold flex items-center justify-center gap-2 disabled:opacity-50 disabled:cursor-not-allowed", btnVariants[variant], sizeClass, className)}
    >
      {children}
    </button>
  );
}

// ── Spinner ───────────────────────────────────────────────────────────────────
export function Spinner({ size = "md" }: { size?: "sm" | "md" | "lg" }) {
  const sz = { sm: "w-4 h-4", md: "w-6 h-6", lg: "w-10 h-10" }[size];
  return <div className={cn("border-2 border-border border-t-accent-cyan rounded-full animate-spin", sz)} />;
}

// ── ProgressBar ───────────────────────────────────────────────────────────────
export function ProgressBar({ value, color, label }: { value: number; color: string; label?: string }) {
  const pct = Math.round(value * 100);
  return (
    <div>
      {label && <div className="flex justify-between mb-1"><span className="text-text-muted text-xs">{label}</span><span className="font-mono text-xs" style={{ color }}>{pct}%</span></div>}
      <div className="h-1.5 bg-bg-overlay rounded-full overflow-hidden">
        <div className="h-full rounded-full transition-all" style={{ width: `${pct}%`, backgroundColor: color }} />
      </div>
    </div>
  );
}

// ── RiskGauge ─────────────────────────────────────────────────────────────────
export function RiskGauge({ score, level, size = 120 }: { score: number; level: string; size?: number }) {
  const pct = Math.round(score * 100);
  const color = score > 0.7 ? "#FF3D57" : score > 0.4 ? "#FFB800" : "#00D68F";
  const r = (size / 2) - 10;
  const circ = 2 * Math.PI * r;
  const dash = circ * (1 - score);
  return (
    <div className="relative flex items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="rotate-[-90deg]">
        <circle cx={size/2} cy={size/2} r={r} fill="none" stroke="#1E2A3A" strokeWidth={8} />
        <circle cx={size/2} cy={size/2} r={r} fill="none" stroke={color} strokeWidth={8}
          strokeDasharray={circ} strokeDashoffset={dash} strokeLinecap="round" style={{ filter: `drop-shadow(0 0 6px ${color})` }} />
      </svg>
      <div className="absolute text-center">
        <div className="font-mono font-bold text-lg" style={{ color }}>{pct}</div>
        <div className="text-text-muted text-[9px] uppercase tracking-wider">{level}</div>
      </div>
    </div>
  );
}

// ── StatCard ──────────────────────────────────────────────────────────────────
const accentMap: Record<string, string> = { cyan: "#06B6D4", red: "#EF4444", gold: "#F59E0B", purple: "#8B5CF6", green: "#10B981", blue: "#3B82F6" };
export function StatCard({ label, value, icon, accent = "cyan", sub }: { label: string; value: string; icon?: ReactNode; accent?: string; sub?: string }) {
  const color = accentMap[accent] ?? accent;
  return (
    <div className="stat-card-professional group">
      <div className="flex items-center gap-3 mb-3">
        <div className="p-2 rounded-lg" style={{ backgroundColor: `${color}20`, color }}>
          {icon}
        </div>
        <span className="text-xs font-semibold uppercase tracking-wider text-text-muted">{label}</span>
      </div>
      <div className="font-display font-bold text-3xl mb-1 gradient-text">{value}</div>
      {sub && <div className="text-text-muted text-sm">{sub}</div>}
    </div>
  );
}
