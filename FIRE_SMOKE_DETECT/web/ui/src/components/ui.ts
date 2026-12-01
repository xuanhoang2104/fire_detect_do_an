/** Shared control classes for the views: 40px tall from md up, 44px touch targets on phones. */
const BTN_BASE =
  "inline-flex shrink-0 items-center justify-center gap-2 font-medium transition-colors duration-150 active:brightness-90 disabled:cursor-not-allowed disabled:opacity-55";
const BTN = `${BTN_BASE} h-11 rounded-lg px-4 text-sm md:h-10`;
/** The one main action of a form (pinned at the foot of its column): taller and rounder. */
const BTN_LG = `${BTN_BASE} h-12 rounded-xl px-5 text-base font-semibold`;

const PRIMARY = "bg-brand text-brand-ink hover:brightness-95";
const DANGER = "border border-danger bg-surface text-danger hover:bg-danger-soft";

export const BTN_PRIMARY = `${BTN} ${PRIMARY}`;
export const BTN_SECONDARY = `${BTN} border border-line bg-surface text-ink hover:bg-sunken`;
export const BTN_DANGER = `${BTN} ${DANGER}`;
export const BTN_PRIMARY_LG = `${BTN_LG} ${PRIMARY}`;
export const BTN_DANGER_LG = `${BTN_LG} ${DANGER}`;

/**
 * Text inputs and selects: the border stays 1px in every state (3:1 against the surface). Placeholders use
 * the muted token (the browser default, half-transparent ink, falls to about 3.3:1 on white).
 */
export const FIELD =
  "h-11 w-full min-w-0 rounded-lg border border-muted/70 bg-surface px-3 text-sm text-ink placeholder:text-muted hover:bg-sunken disabled:cursor-not-allowed disabled:opacity-55 md:h-10";

export const LABEL = "mb-1.5 block text-sm font-medium text-ink";

/** A content card: white, 16px radius, soft shadow and no border (spec 5.6: shadow or border, never both). */
export const CARD = "rounded-2xl bg-surface shadow-card";

/** Title of a section inside a card. */
export const SECTION_TITLE = "text-lg leading-7 font-semibold text-ink";

/** A settings form in the right-hand column: card, scrolling body, then FORM_FOOTER. */
export const FORM_CARD = `${CARD} flex min-w-0 flex-col`;
/** Bottom padding clears the footer's 32px fade, so nothing sits under it when the footer is in its own place. */
export const FORM_BODY = "flex flex-col gap-6 px-4 pt-4 pb-10 md:px-6 md:pt-6 md:pb-12";
/**
 * The form's action bar, pinned to the bottom of the viewport while any of the form is on screen (above the phone
 * nav), so the main button never scrolls away. A hairline and a short fade above it: fields passing behind fade out
 * instead of being sliced through mid-line.
 */
export const FORM_FOOTER =
  "sticky bottom-[calc(4rem+env(safe-area-inset-bottom))] z-10 flex flex-col gap-3 rounded-b-2xl border-t border-line bg-surface p-4 md:bottom-0 md:px-6 before:pointer-events-none before:absolute before:inset-x-0 before:-top-8 before:h-8 before:bg-linear-to-t before:from-surface before:to-transparent before:content-['']";

/** Chips drawn over a video picture (state, IP, elapsed time). */
export const OVERLAY_CHIP = "inline-flex h-8 items-center gap-1.5 rounded-full bg-black/70 px-3 text-sm font-medium text-white";
