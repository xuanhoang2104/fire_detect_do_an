import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

interface Props {
  icon: LucideIcon;
  title: string;
  hint?: string;
  action?: ReactNode;
}

/** What is empty, why, and (optionally) the one action that fills it. Sits inside its region; no box of its own. */
export function EmptyState({ icon: Icon, title, hint, action }: Props) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 px-4 py-10 text-center">
      <Icon size={24} strokeWidth={1.75} aria-hidden="true" className="text-muted" />
      <p className="text-sm font-medium text-ink">{title}</p>
      {hint && <p className="max-w-prose text-sm text-muted">{hint}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}
