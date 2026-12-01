import type { ReactNode } from "react";

interface Props {
  label: string;
  value: ReactNode;
  hint?: string;
}

/** One measured value: quiet label above, tabular figure below. Views lay several out in a grid. */
export function Readout({ label, value, hint }: Props) {
  return (
    <div className="min-w-0">
      <p className="truncate text-xs text-muted">{label}</p>
      <p className="tnum mt-0.5 text-base font-semibold break-words text-ink">{value}</p>
      {hint && <p className="mt-0.5 truncate text-xs text-muted" title={hint}>{hint}</p>}
    </div>
  );
}
