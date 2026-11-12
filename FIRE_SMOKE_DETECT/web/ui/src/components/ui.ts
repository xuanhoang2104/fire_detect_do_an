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
