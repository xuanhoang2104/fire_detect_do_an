import { CircleCheck, CircleStop, OctagonX } from "lucide-react";
import type { RunState } from "../api/types";
import { STATUS_TEXT } from "./runList";

const ICON = { done: CircleCheck, stopped: CircleStop, error: OctagonX } as const;

/** Run state as neutral text + icon. "Đang chạy" gets the brand dot: a state, never the Nghi ngờ colour. */
export function RunStatus({ status }: { status: RunState }) {
  const Icon = status === "running" ? null : ICON[status];
  return (
    <span className="inline-flex items-center gap-1.5 whitespace-nowrap text-ink">
      {Icon ? (
        <Icon size={14} aria-hidden="true" className={status === "error" ? "text-ink" : "text-muted"} />
      ) : (
        <span aria-hidden="true" className="mx-[3px] size-2 rounded-full bg-brand-strong" />
      )}
      {STATUS_TEXT[status]}
    </span>
  );
}
