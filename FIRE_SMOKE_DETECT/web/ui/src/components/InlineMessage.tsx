import type { ReactNode } from "react";
import { CircleCheck, Info, OctagonX } from "lucide-react";

/** Result of an action, shown next to the control that caused it. Errors carry ApiError.message verbatim. */
export interface Msg {
  kind: "ok" | "error" | "info";
  text: string;
}

// Not alert levels: success uses the brand accent, errors ink + OctagonX (never the Danger red).
const ICON = { ok: CircleCheck, error: OctagonX, info: Info } as const;
const TINT = { ok: "text-brand-strong", error: "text-ink", info: "text-muted" } as const;

/** Always-mounted `role="status"` line, so a new message is announced once; `children` adds a follow-up action. */
export function InlineMessage({ msg, children, className = "" }: { msg: Msg | null; children?: ReactNode; className?: string }) {
  const Icon = msg ? ICON[msg.kind] : null;
  return (
    <div role="status" className={className}>
      {msg && Icon && (
        <div className="flex gap-2 text-sm text-ink">
          <Icon size={16} aria-hidden="true" className={`mt-0.5 shrink-0 ${TINT[msg.kind]}`} />
          <div className="min-w-0">
            <p className="break-words">{msg.text}</p>
            {children}
          </div>
        </div>
      )}
    </div>
  );
}

/** An API failure as a message: ApiError.message is already user-facing. */
export const errorMsg = (e: unknown): Msg => ({ kind: "error", text: e instanceof Error ? e.message : String(e) });
