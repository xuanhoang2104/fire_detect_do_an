import { CheckCircle2, HardDrive } from "lucide-react";
import type { ModelInfo } from "../../api/types";
import { CARD } from "../../components/ui";
import { fmtDateTime } from "../../format";
import { recallRows } from "./recall";

interface Props {
  model: ModelInfo;
  recommended: boolean;
  reason?: string;
}

export function ModelCard({ model, recommended, reason }: Props) {
  const rows = recallRows(model.metrics);

  return (
    <div
      className={`${CARD} flex flex-col justify-between gap-4 p-5 transition-all duration-150 ${
        recommended ? "ring-2 ring-brand-strong" : ""
      }`}
    >
      <div className="flex flex-col gap-3">
        {/* Header: Name and Recommendation badge */}
        <div className="flex items-start justify-between gap-3">
          <h3 className="font-mono text-base font-bold text-ink break-all">{model.name}</h3>
          {recommended && (
            <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-brand px-2.5 py-0.5 text-xs font-semibold text-brand-ink">
              <CheckCircle2 size={12} aria-hidden="true" />
              Đề xuất
            </span>
          )}
        </div>

        {/* Path and Specs */}
        <p className="font-mono text-xs text-muted break-all">{model.path}</p>

        {/* Recall comparison bars */}
        <div className="mt-1 flex flex-col gap-3 border-t border-line pt-3">
          <p className="text-xs font-semibold uppercase tracking-wider text-muted">Độ thu hồi (Recall)</p>
          {rows.length === 0 ? (
            <p className="text-xs text-muted italic">Chưa đo đạc trên tập kiểm thử</p>
          ) : (
            <div className="flex flex-col gap-3">
              {rows.map((row) => (
                <div key={row.set} className="flex flex-col gap-1.5 text-xs">
                  <span className="font-medium text-ink">{row.label}</span>

                  {/* Fire recall bar */}
                  <div
                    role="img"
                    aria-label={`Recall lửa ${row.label} ${row.fire != null ? row.fire.toFixed(3) : "–"}`}
                    className="flex items-center gap-2"
                  >
                    <span className="w-8 shrink-0 text-muted">Lửa</span>
                    <div className="relative h-2 flex-1 overflow-hidden rounded-full bg-sunken">
                      <div
                        className="h-full rounded-full bg-neutral transition-all"
                        style={{ width: `${row.fire != null ? Math.min(100, Math.max(0, Math.round(row.fire * 100))) : 0}%` }}
                      />
                    </div>
                    <span className="tnum w-11 shrink-0 text-right font-mono font-medium text-ink">
                      {row.fire != null ? row.fire.toFixed(3) : "–"}
                    </span>
                  </div>

                  {/* Smoke recall bar */}
                  <div
                    role="img"
                    aria-label={`Recall khói ${row.label} ${row.smoke != null ? row.smoke.toFixed(3) : "–"}`}
                    className="flex items-center gap-2"
                  >
                    <span className="w-8 shrink-0 text-muted">Khói</span>
                    <div className="relative h-2 flex-1 overflow-hidden rounded-full bg-sunken">
                      <div
                        className="h-full rounded-full bg-line transition-all"
                        style={{ width: `${row.smoke != null ? Math.min(100, Math.max(0, Math.round(row.smoke * 100))) : 0}%` }}
                      />
                    </div>
                    <span className="tnum w-11 shrink-0 text-right font-mono font-medium text-ink">
                      {row.smoke != null ? row.smoke.toFixed(3) : "–"}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Footer: Size, modified date, and reason if recommended */}
      <div className="flex flex-col gap-3 border-t border-line pt-3 text-xs text-muted">
        <div className="flex flex-wrap items-center gap-4">
          <span className="inline-flex items-center gap-1.5">
            <HardDrive size={14} aria-hidden="true" />
            <span className="tnum font-medium text-ink">{model.size_mb.toFixed(1)} MB</span>
          </span>
          {model.modified > 0 && (
            <span className="tnum">Cập nhật: {fmtDateTime(model.modified)}</span>
          )}
        </div>

        {recommended && reason && (
          <div className="rounded-lg bg-sunken p-2.5 text-xs text-ink">
            <span className="font-semibold text-brand-strong">Lý do chọn: </span>
            {reason}
          </div>
        )}
      </div>
    </div>
  );
}
