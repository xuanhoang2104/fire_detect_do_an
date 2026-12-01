import { useEffect } from "react";
import type { LevelKey } from "./levels";

const BRAND = "#94C7DC";
const DANGER = "#B42318";
const AMBER = "#F2A900";

const favicon = (fill: string) =>
  "data:image/svg+xml," +
  encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32"><circle cx="16" cy="16" r="13" fill="${fill}"/></svg>`);

function iconLink(): HTMLLinkElement {
  let link = document.querySelector<HTMLLinkElement>('link[rel~="icon"]');
  if (!link) {
    link = document.createElement("link");
    link.rel = "icon";
    document.head.appendChild(link);
  }
  return link;
}

/** Tab title + favicon follow the top alert level, so an alarm is visible from another browser tab. */
export function useDocumentAlert(top: LevelKey | undefined): void {
  useEffect(() => {
    const [title, fill] =
      top === "danger" ? ["🔥 NGUY HIỂM — FireWatch", DANGER]
        : top === "suspicious" ? ["⚠ Nghi ngờ — FireWatch", AMBER]
          : ["FireWatch", BRAND];
    document.title = title;
    const link = iconLink();
    link.type = "image/svg+xml";
    link.href = favicon(fill);
  }, [top]);
}
