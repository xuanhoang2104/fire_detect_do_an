import { useEffect } from "react";
import { BadgeCheck, Info } from "lucide-react";
import type { Engine, ModelInfo, ModelsResponse } from "../api/types";
import { FIELD, LABEL } from "./ui";

export interface EngineModelValue {
  engine: "" | "v2";
  model: string;
  conf: number;
}

interface Props {
  /** Prefix for element ids ("live", "video") so two forms can coexist. */
  idPrefix: string;
  models: ModelsResponse | null;
  value: EngineModelValue;
  onChange: (v: EngineModelValue) => void;
  disabled?: boolean;
}

const FALLBACK_ENGINES: Engine[] = [{ id: "", name: "Hệ thống FireWatch", available: true }];
const RANGE = { "": { min: 0.1, max: 0.6, step: 0.05 }, v2: { min: 0.01, max: 0.3, step: 0.01 } } as const;
const V2_HINT = "Dùng mô hình của nhóm (YOLO26n + ngữ cảnh đồ vật). Lần chạy đầu chờ 15–60 giây để nạp mô hình.";
/** Test sets worth showing, in order; other "test_*" sets follow under their raw name. */
const SET_LABELS: Record<string, string> = { test_color: "Ảnh màu", test_gray: "Ảnh xám", test_ir: "Hồng ngoại thật" };
const SET_ORDER = Object.keys(SET_LABELS);
const setRank = (k: string) => (SET_ORDER.includes(k) ? SET_ORDER.indexOf(k) : SET_ORDER.length);

/** Default threshold per engine: FireWatch 0.25; v2 the server's default_conf, else 0.03. */
export function defaultConf(engine: EngineModelValue["engine"], models: ModelsResponse | null): number {
  return engine === "v2" ? (models?.engines.find((e) => e.id === "v2")?.default_conf ?? 0.03) : 0.25;
}

function ModelInfoBox({ m, reason }: { m: ModelInfo; reason: string }) {
  const sets = Object.keys(m.metrics).filter((k) => k.startsWith("test_")).sort((a, b) => setRank(a) - setRank(b));
  const cell = (v: number | undefined) => (v == null ? "–" : v.toFixed(3));
  const chip = "inline-flex h-6 items-center gap-1 rounded-full border border-line bg-surface px-2 text-xs text-ink";

  return (
    <div className="mt-2 flex flex-col gap-2 rounded-md bg-sunken px-3 py-2.5">
      <p className="flex flex-wrap gap-1.5">
        {m.recommended && (
          <span className={`${chip} font-medium`}>
            <BadgeCheck size={14} aria-hidden="true" className="text-brand-strong" />
            Đề xuất
          </span>
        )}
        <span className={`${chip} tnum`}>{m.size_mb} MB</span>
      </p>
      {sets.length ? (
        <table className="w-full text-xs">
          <thead className="text-muted">
            <tr>
              <th scope="col" className="py-1 text-left font-normal">Tập kiểm thử</th>
              <th scope="col" className="py-1 text-right font-normal">Recall lửa</th>
              <th scope="col" className="py-1 text-right font-normal">Recall khói</th>
            </tr>
          </thead>
          <tbody className="tnum text-ink">
            {sets.map((s) => (
              <tr key={s} className="border-t border-line">
                <th scope="row" className="py-1 text-left font-normal">{SET_LABELS[s] ?? s}</th>
                <td className="py-1 text-right">{cell(m.metrics[s].recall_fire)}</td>
                <td className="py-1 text-right">{cell(m.metrics[s].recall_smoke)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        <p className="text-xs text-muted">Chưa có số đo trong runs/eval/summary.json.</p>
      )}
      {m.recommended && reason && <p className="text-xs text-muted">{reason}</p>}
    </div>
  );
}

/** Engine, model (+ its measured recall) and confidence threshold, shared by the Live and Video forms. */
export function EngineModelFields({ idPrefix, models, value, onChange, disabled = false }: Props) {
  const engines = models?.engines.length ? models.engines : FALLBACK_ENGINES;
  const list = models?.models ?? [];
  const v2 = value.engine === "v2";
  const range = RANGE[value.engine];
  const current = list.find((m) => m.name === value.model);

  // Until the user picks one, use the recommended model (or the first).
  useEffect(() => {
    if (!models || models.models.length === 0 || models.models.some((m) => m.name === value.model)) return;
    const rec = models.models.find((m) => m.name === models.recommended) ?? models.models[0];
    onChange({ ...value, model: rec.name });
  }, [models, value, onChange]);

  const id = (k: string) => `${idPrefix}-${k}`;

  return (
    <div className="flex flex-col gap-4">
      <div>
        <label htmlFor={id("engine")} className={LABEL}>Hệ thống phát hiện</label>
        <select
          id={id("engine")}
          value={value.engine}
          disabled={disabled}
          onChange={(e) => {
            const engine = e.target.value === "v2" ? "v2" : "";
            onChange({ ...value, engine, conf: defaultConf(engine, models) });
          }}
          className={FIELD}
        >
          {engines.map((e) => (
            <option key={e.id} value={e.id} disabled={!e.available}>
              {e.name}{e.available ? "" : " (chưa có gói)"}
            </option>
          ))}
        </select>
        {v2 && (
          <p className="mt-1.5 flex gap-1.5 text-xs text-muted">
            <Info size={14} aria-hidden="true" className="mt-px shrink-0" />
            {V2_HINT}
          </p>
        )}
      </div>

      {!v2 && (
        <div>
          <label htmlFor={id("model")} className={LABEL}>Model</label>
          <select
            id={id("model")}
            value={current ? value.model : ""}
            disabled={disabled || list.length === 0}
            onChange={(e) => onChange({ ...value, model: e.target.value })}
            className={FIELD}
          >
            {!current && <option value="">{models ? "Không tìm thấy model nào" : "Đang tải danh sách model…"}</option>}
            {list.map((m) => (
              <option key={m.name} value={m.name}>{m.name}{m.recommended ? " (đề xuất)" : ""}</option>
            ))}
          </select>
          {current && <ModelInfoBox m={current} reason={models?.reason ?? ""} />}
        </div>
      )}

      <div>
        <div className="mb-1.5 flex items-baseline justify-between gap-3">
          <label htmlFor={id("conf")} className="text-sm font-medium text-ink">
            {v2 ? "Ngưỡng tin cậy YOLO26n" : "Ngưỡng tin cậy"}
          </label>
          <output htmlFor={id("conf")} className="tnum text-sm font-semibold text-ink">{value.conf.toFixed(2)}</output>
        </div>
        <input
          id={id("conf")}
          type="range"
          min={range.min}
          max={range.max}
          step={range.step}
          value={value.conf}
          disabled={disabled}
          onChange={(e) => onChange({ ...value, conf: Number(e.target.value) })}
          className="h-11 w-full cursor-pointer accent-brand-strong disabled:cursor-not-allowed disabled:opacity-55 md:h-6"
        />
        <p aria-hidden="true" className="tnum flex justify-between text-xs text-muted">
          <span>{range.min.toFixed(2)}</span>
          <span>{range.max.toFixed(2)}</span>
        </p>
      </div>
    </div>
  );
}
