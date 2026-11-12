import { ArrowDown, ArrowUp, ArrowUpDown } from "lucide-react";
import type { Run } from "../api/types";
import { LevelPill } from "../alert/LevelPill";
import { fmtDateTime, fmtPct } from "../format";
import { firstDir, KIND_TEXT, shortSource, type Sort, type SortKey } from "./runList";
import { RunStatus } from "./RunStatus";

const COLS: { key: SortKey; label: string; num?: boolean }[] = [
  { key: "id", label: "#", num: true },
  { key: "started", label: "Bắt đầu" },
  { key: "kind", label: "Loại" },
  { key: "source", label: "Nguồn" },
  { key: "model", label: "Model" },
  { key: "frames", label: "Khung", num: true },
  { key: "yolo", label: "YOLO %", num: true },
  { key: "level", label: "Mức cao nhất" },
  { key: "events", label: "Sự kiện", num: true },
  { key: "status", label: "Trạng thái" },
];

interface Props {
  runs: Run[];
  sort: Sort;
  onSort: (s: Sort) => void;
  selected: number | null;
  onSelect: (id: number) => void;
}

const TD = "px-2 py-2.5 align-middle";

/** Runs from md up: sortable headers (aria-sort), rows chosen by click, or by the id button (keyboard). Scrolls inside its own frame. */
export function RunTable({ runs, sort, onSort, selected, onSelect }: Props) {
  const toggle = (key: SortKey) =>
    onSort(sort.key === key ? { key, dir: sort.dir === "asc" ? "desc" : "asc" } : { key, dir: firstDir(key) });

  return (
    <div className="max-h-[min(60vh,34rem)] overflow-auto rounded-lg border border-line bg-surface">
      <table aria-label="Các lần chạy" className="w-full border-separate border-spacing-0 text-[13px]">
        <thead>
          <tr>
            {COLS.map((c) => {
              const on = sort.key === c.key;
              const Icon = on ? (sort.dir === "asc" ? ArrowUp : ArrowDown) : ArrowUpDown;
              return (
                <th
                  key={c.key}
                  scope="col"
                  aria-sort={on ? (sort.dir === "asc" ? "ascending" : "descending") : undefined}
                  className="sticky top-0 z-10 border-b border-line bg-surface p-0 font-medium whitespace-nowrap"
                >
                  <button
                    type="button"
                    onClick={() => toggle(c.key)}
                    className={`flex h-10 w-full items-center gap-0.5 px-2 hover:bg-sunken focus-visible:-outline-offset-2 ${
                      c.num ? "justify-end" : "justify-start"
                    } ${on ? "text-ink" : "text-muted"}`}
                  >
                    {c.label}
                    <Icon size={13} aria-hidden="true" className={`shrink-0 ${on ? "" : "opacity-60"}`} />
                  </button>
                </th>
              );
            })}
          </tr>
        </thead>
        <tbody>
          {runs.map((r) => {
            const s = r.summary;
            const sel = r.id === selected;
            return (
              <tr
                key={r.id}
                aria-current={sel ? "true" : undefined}
                onClick={() => onSelect(r.id)}
                className={`cursor-pointer focus-visible:-outline-offset-2 [&>td]:border-b [&>td]:border-line last:[&>td]:border-b-0 ${
                  sel ? "bg-brand-soft" : "hover:bg-sunken"
                }`}
              >
                <td className={`${TD} tnum text-right font-medium`}>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onSelect(r.id);
                    }}
                    aria-label={`Xem lần chạy #${r.id}`}
                    className="rounded px-1 underline-offset-2 hover:underline focus-visible:-outline-offset-2"
                  >
                    {r.id}
                  </button>
                </td>
                <td className={`${TD} tnum whitespace-nowrap`}>{fmtDateTime(r.started_at)}</td>
                <td className={`${TD} whitespace-nowrap`}>{KIND_TEXT[r.kind]}</td>
                <td className={TD}>
                  <span title={r.source} className="block max-w-44 truncate">{shortSource(r.source)}</span>
                </td>
                <td className={TD}>
                  <span title={r.model} className="block max-w-32 truncate">{r.model}</span>
                </td>
                <td className={`${TD} tnum text-right`}>{r.frames ?? 0}</td>
                <td className={`${TD} tnum text-right`}>{fmtPct(s.yolo_ratio)}</td>
                <td className={TD}>{s.max_level ? <LevelPill level={s.max_level} size="sm" /> : "–"}</td>
                <td className={`${TD} tnum text-right`}>{r.n_events ?? 0}</td>
                <td className={TD}>
                  <RunStatus status={r.status} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
