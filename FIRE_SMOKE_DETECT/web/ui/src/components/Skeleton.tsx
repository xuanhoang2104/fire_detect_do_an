interface Props {
  /** Number of placeholder rows (list/table shape). */
  rows?: number;
  /** Row height class; use one tall row (e.g. "h-64") for a chart or viewer. */
  rowClass?: string;
  className?: string;
}

/**
 * First-load placeholder in the shape of the content. Static (no pulse): motion is reserved
 * for state changes. Announced once as "Đang tải…".
 */
export function Skeleton({ rows = 3, rowClass = "h-9", className = "" }: Props) {
  return (
    <div role="status" className={`flex flex-col gap-2 ${className}`}>
      <span className="sr-only">Đang tải…</span>
      {Array.from({ length: rows }, (_, i) => (
        <div
          key={i}
          aria-hidden="true"
          className={`rounded-md bg-line ${rowClass} ${rows > 1 && i === rows - 1 ? "w-3/5" : "w-full"}`}
        />
      ))}
    </div>
  );
}
