import { levelStyle, type LevelKey, type LevelStyle } from "./levels";

/** Colour classes per level; colour is never the only signal (icon + label always present). */
function toneClasses(s: LevelStyle): string {
  if (s.solid) return "bg-danger-solid text-white border-danger-solid";
  switch (s.tone) {
    case "danger": return "bg-danger-soft text-danger border-danger";
    case "warn": return "bg-warn-soft text-warn-ink border-warn";
    case "safe": return "bg-safe-soft text-safe border-safe-soft";
    default: return `bg-sunken text-muted ${s.dashed ? "border-dashed border-neutral" : "border-line"}`;
  }
}

const SIZES = {
  sm: { box: "h-6 gap-1 px-2 text-xs", icon: 14 },
  md: { box: "h-7 gap-1.5 px-2.5 text-sm", icon: 16 },
} as const;

export function LevelPill({ level, size = "md" }: { level: LevelKey; size?: "sm" | "md" }) {
  const s = levelStyle(level);
  const Icon = s.icon;
  const z = SIZES[size];
  return (
    <span className={`inline-flex shrink-0 items-center rounded-full border font-medium whitespace-nowrap ${z.box} ${toneClasses(s)}`}>
      <Icon size={z.icon} strokeWidth={2} aria-hidden="true" />
      {s.label}
    </span>
  );
}
