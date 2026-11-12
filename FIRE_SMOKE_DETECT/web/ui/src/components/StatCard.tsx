import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";
import { CARD } from "./ui";

interface Props {
  icon: LucideIcon;
  label: string;
  value: ReactNode;
  /** Shown smaller after the value ("fps", "ms"). */
  unit?: string;
}

/**
 * One headline figure: brand-tinted icon and label, then a large tabular number. Never an alert colour.
 * The number sits at the card's foot, so a two-line label does not misalign the figures of a row.
 */
export function StatCard({ icon: Icon, label, value, unit }: Props) {
  return (
    <div className={`${CARD} flex min-w-0 flex-col gap-3 p-4 md:p-5`}>
      <div className="flex min-w-0 items-center gap-2.5">
        <span className="flex size-9 shrink-0 items-center justify-center rounded-xl bg-brand-soft text-brand-strong">
          <Icon size={18} strokeWidth={2} aria-hidden="true" />
        </span>
        <p className="min-w-0 text-sm leading-snug font-medium text-muted">{label}</p>
      </div>
      <p className="tnum mt-auto truncate text-[28px] leading-9 font-semibold text-ink md:text-[32px] md:leading-10">
        {value}
        {unit && <span className="text-base font-medium text-muted"> {unit}</span>}
      </p>
    </div>
  );
}
