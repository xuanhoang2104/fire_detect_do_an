import { OctagonX, RotateCw } from "lucide-react";
import { BTN_SECONDARY } from "./ui";

interface Props {
  /** Shown verbatim (ApiError.message is already user-facing). */
  message: string;
  onRetry?: () => void;
  title?: string;
}

/** A region failed to load. System errors use ink on a neutral ground, never the Danger red. */
export function ErrorState({ message, onRetry, title = "Không tải được dữ liệu" }: Props) {
  return (
    <div role="alert" className="flex flex-col items-center justify-center gap-2 px-4 py-10 text-center">
      <OctagonX size={24} strokeWidth={1.75} aria-hidden="true" className="text-ink" />
      <p className="text-sm font-medium text-ink">{title}</p>
      <p className="max-w-prose text-sm break-words text-muted">{message}</p>
      {onRetry && (
        <button type="button" onClick={onRetry} className={`${BTN_SECONDARY} mt-2`}>
          <RotateCw size={16} aria-hidden="true" />
          Thử lại
        </button>
      )}
    </div>
  );
}
