/** Shared control classes for the views: 36px tall from md up, 44px touch targets on phones. */
const BTN =
  "inline-flex h-11 shrink-0 items-center justify-center gap-2 rounded-md px-4 text-sm font-medium transition-colors duration-150 active:brightness-90 disabled:cursor-not-allowed disabled:opacity-55 md:h-9";

export const BTN_PRIMARY = `${BTN} bg-brand text-brand-ink hover:brightness-95`;
export const BTN_SECONDARY = `${BTN} border border-line bg-surface text-ink hover:bg-sunken`;
export const BTN_DANGER = `${BTN} border border-danger bg-surface text-danger hover:bg-danger-soft`;

/**
 * Text inputs and selects: the border stays 1px in every state (3:1 against the surface). Placeholders use
 * the muted token (the browser default, half-transparent ink, falls to about 3.3:1 on white).
 */
export const FIELD =
  "h-11 w-full min-w-0 rounded-md border border-muted/70 bg-surface px-3 text-sm text-ink placeholder:text-muted hover:bg-sunken disabled:cursor-not-allowed disabled:opacity-55 md:h-9";

export const LABEL = "mb-1.5 block text-sm font-medium text-ink";
