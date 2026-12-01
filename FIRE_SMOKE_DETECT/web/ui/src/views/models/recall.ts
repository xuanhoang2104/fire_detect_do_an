export interface RecallRow {
  set: string;
  label: string;
  fire: number | null;
  smoke: number | null;
}

const KNOWN_LABELS: Record<string, string> = {
  test_color: "Ảnh màu",
  test_gray: "Ảnh xám",
  test_ir: "Hồng ngoại thật",
  test_dfire: "D-Fire",
};

/**
 * Transforms the evaluation metrics record of a model into an ordered list of recall rows.
 * Known test sets are mapped to friendly Vietnamese labels.
 * Missing metrics default to null.
 */
export function recallRows(metrics?: Record<string, Record<string, number>>): RecallRow[] {
  if (!metrics || typeof metrics !== "object") return [];
  return Object.entries(metrics).map(([set, values]) => ({
    set,
    label: KNOWN_LABELS[set] ?? set,
    fire: typeof values?.recall_fire === "number" ? values.recall_fire : null,
    smoke: typeof values?.recall_smoke === "number" ? values.recall_smoke : null,
  }));
}
