import { useEffect, useState } from "react";
import { api } from "../api/client";
import type { ModelsResponse } from "../api/types";
import { EngineModelFields, type EngineModelValue } from "../components/EngineModelFields";
import { ErrorState } from "../components/ErrorState";
import { SECTION_TITLE } from "../components/ui";

interface Props {
  idPrefix: string;
  value: EngineModelValue;
  /** Must store the value as given: EngineModelFields fills in the recommended model through it. */
  onChange: (v: EngineModelValue) => void;
  disabled?: boolean;
}

/** "Phát hiện": loads /api/models once (retry on error) and shows engine, model and threshold. */
export function DetectionSection({ idPrefix, value, onChange, disabled }: Props) {
  const [models, setModels] = useState<ModelsResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [load, setLoad] = useState(0);

  useEffect(() => {
    const ctrl = new AbortController();
    api<ModelsResponse>("/api/models", { signal: ctrl.signal })
      .then((m) => {
        setModels(m);
        setError(null);
      })
      .catch((e: unknown) => {
        if (!ctrl.signal.aborted) setError(e instanceof Error ? e.message : String(e));
      });
    return () => ctrl.abort();
  }, [load]);

  const h = `${idPrefix}-detect-h`;
  return (
    <section aria-labelledby={h} className="flex flex-col gap-3">
      <h2 id={h} className={SECTION_TITLE}>Phát hiện</h2>
      {error ? (
        <ErrorState
          title="Không tải được danh sách model"
          message={error}
          onRetry={() => {
            setError(null);
            setLoad((n) => n + 1);
          }}
        />
      ) : (
        <EngineModelFields idPrefix={idPrefix} models={models} value={value} onChange={onChange} disabled={disabled} />
      )}
    </section>
  );
}
