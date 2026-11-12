import type { Run } from "../api/types";
import { LevelPill } from "../alert/LevelPill";
import { fmtDateTime } from "../format";
import { KIND_TEXT, shortSource } from "./runList";
import { RunStatus } from "./RunStatus";

interface Props {
  runs: Run[];
  selected: number | null;
  onSelect: (id: number) => void;
}

/** Runs below md: one compact card per run, in the table's order. */
export function RunCards({ runs, selected, onSelect }: Props) {
  return (
    <ul aria-label="Các lần chạy" className="divide-y divide-line overflow-hidden rounded-lg border border-line bg-surface">
      {runs.map((r) => (
        <li key={r.id}>
          <button
            type="button"
            data-run={r.id}
            aria-current={r.id === selected ? "true" : undefined}
            onClick={() => onSelect(r.id)}
            className="flex min-h-11 w-full flex-col gap-1 px-4 py-3 text-left hover:bg-sunken focus-visible:-outline-offset-2"
          >
            <span className="flex w-full items-center justify-between gap-3">
              <span className="tnum min-w-0 truncate text-sm font-semibold text-ink">
                {`#${r.id}`}
                <span className="font-normal text-muted">{` · ${KIND_TEXT[r.kind]} · ${fmtDateTime(r.started_at)}`}</span>
              </span>
              {r.summary.max_level && <LevelPill level={r.summary.max_level} size="sm" />}
            </span>
            <span title={r.source} className="w-full truncate text-sm text-muted">{shortSource(r.source)}</span>
            <span className="tnum flex flex-wrap items-center gap-x-4 gap-y-1 text-sm">
              <RunStatus status={r.status} />
              <span className="text-muted">{`${r.n_events ?? 0} sự kiện`}</span>
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}
