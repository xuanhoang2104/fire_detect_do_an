import { useCallback } from "react";
import { Boxes, Cpu } from "lucide-react";
import { api } from "../api/client";
import type { ModelsResponse } from "../api/types";
import { EmptyState } from "../components/EmptyState";
import { ErrorState } from "../components/ErrorState";
import { PageHeader } from "../components/PageHeader";
import { Skeleton } from "../components/Skeleton";
import { CARD, SECTION_TITLE } from "../components/ui";
import { usePoll } from "../hooks/usePoll";
import { ModelCard } from "./models/ModelCard";

export function ModelsView() {
  const fetchModels = useCallback((signal: AbortSignal) => api<ModelsResponse>("/api/models", { signal }), []);
  const { data, error, refresh } = usePoll(fetchModels, 60_000);
  const loading = !data && !error;

  // Ensure recommended model is listed first
  const sortedModels = data?.models
    ? [...data.models].sort((a, b) => {
        const aRec = a.name === data.recommended || a.recommended;
        const bRec = b.name === data.recommended || b.recommended;
        if (aRec && !bRec) return -1;
        if (!aRec && bRec) return 1;
        return a.name.localeCompare(b.name);
      })
    : [];

  return (
    <div className="flex flex-col gap-6">
      <PageHeader
        title="Mô hình"
        description="Recall đo trên các tập kiểm thử của dự án"
      />

      {error ? (
        <div className={`${CARD} p-6`}>
          <ErrorState message={error.message} onRetry={refresh} />
        </div>
      ) : loading || !data ? (
        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          <Skeleton rows={3} rowClass="h-44" />
          <Skeleton rows={3} rowClass="h-44" />
        </div>
      ) : data.models.length === 0 ? (
        <div className={`${CARD} p-8`}>
          <EmptyState
            icon={Boxes}
            title="Chưa có mô hình"
            hint="Không tìm thấy file trọng số mô hình YOLO nào trong hệ thống."
          />
        </div>
      ) : (
        <div className="flex flex-col gap-6">
          {/* Models Grid */}
          <section aria-labelledby="models-list-h">
            <h2 id="models-list-h" className="sr-only">
              Danh sách mô hình
            </h2>
            <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
              {sortedModels.map((m) => {
                const isRec = m.name === data.recommended || m.recommended;
                return (
                  <ModelCard
                    key={m.name}
                    model={m}
                    recommended={isRec}
                    reason={isRec ? data.reason : undefined}
                  />
                );
              })}
            </div>
          </section>

          {/* Inference Engines Section */}
          {data.engines && data.engines.length > 0 && (
            <section aria-labelledby="engines-list-h" className={`${CARD} p-5 md:p-6`}>
              <h2 id="engines-list-h" className={SECTION_TITLE}>
                Động cơ suy luận ({data.engines.length})
              </h2>
              <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2 md:grid-cols-3">
                {data.engines.map((eng) => (
                  <div key={eng.name} className="flex items-center justify-between rounded-xl bg-sunken p-3">
                    <div className="flex items-center gap-2">
                      <Cpu size={16} className="text-muted" aria-hidden="true" />
                      <span className="text-sm font-medium text-ink">{eng.name}</span>
                    </div>
                    <span
                      className={`inline-flex items-center rounded-md px-2 py-0.5 text-xs font-medium ${
                        eng.available ? "bg-safe-soft text-safe" : "bg-line text-muted"
                      }`}
                    >
                      {eng.available ? "Khả dụng" : "Không hỗ trợ"}
                    </span>
                  </div>
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}
