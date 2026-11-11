import { useEffect, useId, useRef, type ReactNode } from "react";
import { X } from "lucide-react";
import { BTN_DANGER, BTN_PRIMARY, BTN_SECONDARY } from "./ui";

interface DialogProps {
  open: boolean;
  title: string;
  onClose: () => void;
  children?: ReactNode;
  footer?: ReactNode;
  size?: "sm" | "lg";
}

/**
 * Native modal `<dialog>` (focus trap, Esc, ::backdrop come from the browser). Rendered only while
 * open; `[data-autofocus]` inside gets the first focus. Closes on Esc, backdrop click and the X.
 */
export function Dialog(props: DialogProps) {
  return props.open ? <OpenDialog {...props} /> : null;
}

function OpenDialog({ title, onClose, children, footer, size = "sm" }: DialogProps) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  // onCancel already told the parent; a native close right after it must not tell it again.
  const cancelled = useRef(false);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    // We close by unmounting, which skips the browser's focus restore: do it ourselves.
    const opener = document.activeElement instanceof HTMLElement ? document.activeElement : null;
    if (typeof d.showModal !== "function") d.setAttribute("open", ""); // jsdom has no showModal
    else if (!d.open) d.showModal();
    d.querySelector<HTMLElement>("[data-autofocus]")?.focus();
    return () => {
      if (opener?.isConnected) opener.focus();
    };
  }, []);

  return (
    <dialog
      ref={ref}
      aria-labelledby={titleId}
      onCancel={(e) => {
        e.preventDefault();
        cancelled.current = true;
        onClose();
      }}
      // Only when the browser closed it anyway (e.g. a forced Esc that skips cancel).
      onClose={() => {
        if (!cancelled.current) onClose();
        cancelled.current = false;
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      className={`m-auto max-h-[min(88dvh,48rem)] w-[calc(100%-2rem)] rounded-lg border border-line bg-surface p-0 text-ink shadow-lg transition-[opacity,transform] duration-200 ease-out backdrop:bg-black/50 starting:translate-y-1 starting:opacity-0 ${
        size === "lg" ? "max-w-4xl" : "max-w-md"
      }`}
    >
      <div className="flex flex-col gap-4 p-5">
        <div className="flex items-start justify-between gap-4">
          <h2 id={titleId} className="text-lg leading-7 font-semibold">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Đóng"
            className="-m-1.5 inline-flex size-11 shrink-0 items-center justify-center rounded-md text-muted hover:bg-sunken hover:text-ink md:size-9"
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>
        {children && <div className="text-sm text-ink">{children}</div>}
        {footer && <div className="flex flex-wrap justify-end gap-2">{footer}</div>}
      </div>
    </dialog>
  );
}

interface ConfirmProps {
  open: boolean;
  title: string;
  confirmLabel: string;
  cancelLabel?: string;
  /** "danger" = outlined red (Dừng); "primary" = brand fill. */
  tone?: "primary" | "danger";
  /** Request in flight: confirm disabled, label "Đang gửi…". */
  busy?: boolean;
  onConfirm: () => void;
  onClose: () => void;
  children?: ReactNode;
}

/** In-app replacement for confirm(). Cancel takes the first focus so Enter never confirms by accident. */
export function ConfirmDialog({
  open, title, confirmLabel, cancelLabel = "Hủy", tone = "primary", busy = false, onConfirm, onClose, children,
}: ConfirmProps) {
  return (
    <Dialog
      open={open}
      title={title}
      onClose={onClose}
      footer={
        <>
          <button type="button" data-autofocus onClick={onClose} className={BTN_SECONDARY}>
            {cancelLabel}
          </button>
          <button
            type="button"
            onClick={onConfirm}
            disabled={busy}
            className={tone === "danger" ? BTN_DANGER : BTN_PRIMARY}
          >
            {busy ? "Đang gửi…" : confirmLabel}
          </button>
        </>
      }
    >
      {children}
    </Dialog>
  );
}
