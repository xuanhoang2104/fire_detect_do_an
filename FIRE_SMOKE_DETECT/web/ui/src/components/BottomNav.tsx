import { useEffect, useId, useRef, useState, type ReactNode } from "react";
import { Ellipsis } from "lucide-react";
import type { Tab } from "../hooks/useHashTab";
import { NAV_MORE, NAV_PHONE, tabHref } from "./nav";

const ITEM = "flex min-h-16 w-full flex-col items-center justify-center gap-0.5 text-xs";

/** Icon in its pill: white (brand-dark in dark theme) for the current page, plain otherwise. */
function Pill({ current, children }: { current: boolean; children: ReactNode }) {
  return (
    <span
      className={`flex h-8 w-14 items-center justify-center rounded-full ${
        current ? "bg-sidebar-pill text-sidebar-pill-icon shadow-card" : "text-sidebar-icon"
      }`}
    >
      {children}
    </span>
  );
}

/** "Thêm": a disclosure button opening the remaining destinations above the bar. Esc / outside click / a pick closes. */
function More({ tab }: { tab: Tab }) {
  const [open, setOpen] = useState(false);
  const boxRef = useRef<HTMLDivElement>(null);
  const btnRef = useRef<HTMLButtonElement>(null);
  const menuId = useId();
  const currentItem = NAV_MORE.find((n) => n.id === tab);

  useEffect(() => {
    if (!open) return;
    const onDown = (e: PointerEvent) => {
      if (!boxRef.current?.contains(e.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", onDown);
    return () => document.removeEventListener("pointerdown", onDown);
  }, [open]);

  return (
    <div
      ref={boxRef}
      className="relative"
      onKeyDown={(e) => {
        if (e.key === "Escape" && open) {
          e.stopPropagation();
          setOpen(false);
          btnRef.current?.focus();
        }
      }}
    >
      {open && (
        <ul
          id={menuId}
          aria-label="Mục khác"
          className="absolute right-2 bottom-full mb-2 flex w-52 flex-col gap-1 rounded-2xl bg-surface p-2 text-ink shadow-card [--focus-ring:var(--brand-strong)]"
        >
          {NAV_MORE.map(({ id, label, icon: Icon }) => {
            const current = id === tab;
            return (
              <li key={id}>
                <a
                  href={tabHref(id)}
                  aria-current={current ? "page" : undefined}
                  onClick={() => setOpen(false)}
                  className={`flex h-12 items-center gap-3 rounded-xl px-3 text-base ${
                    current ? "bg-brand-soft font-semibold" : "hover:bg-sunken"
                  }`}
                >
                  <Icon size={20} aria-hidden="true" className="shrink-0 text-brand-strong" />
                  {label}
                </a>
              </li>
            );
          })}
        </ul>
      )}
      <button
        ref={btnRef}
        type="button"
        aria-expanded={open}
        aria-controls={open ? menuId : undefined}
        data-current={currentItem ? "true" : undefined}
        onClick={() => setOpen((o) => !o)}
        className={`${ITEM} ${currentItem ? "font-semibold" : ""}`}
      >
        <Pill current={!!currentItem}>
          <Ellipsis size={20} aria-hidden="true" />
        </Pill>
        Thêm
        {currentItem && <span className="sr-only">{`, đang mở ${currentItem.label}`}</span>}
      </button>
    </div>
  );
}

/** Phone navigation (< 768px): four icon + short-label targets and "Thêm", each at least 44px tall. */
export function BottomNav({ tab }: { tab: Tab }) {
  return (
    <nav
      aria-label="Điều hướng chính"
      className="sticky bottom-0 z-20 bg-sidebar pb-[env(safe-area-inset-bottom)] text-sidebar-ink [--focus-ring:var(--sidebar-ink)] md:hidden"
    >
      <ul className="grid grid-cols-5">
        {NAV_PHONE.map(({ id, short, icon: Icon }) => {
          const current = id === tab;
          return (
            <li key={id}>
              <a href={tabHref(id)} aria-current={current ? "page" : undefined} className={`${ITEM} ${current ? "font-semibold" : ""}`}>
                <Pill current={current}>
                  <Icon size={20} aria-hidden="true" />
                </Pill>
                {short}
              </a>
            </li>
          );
        })}
        <li>
          <More tab={tab} />
        </li>
      </ul>
    </nav>
  );
}
