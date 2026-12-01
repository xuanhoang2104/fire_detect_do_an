import { renderHook } from "@testing-library/react";
import type { LevelKey } from "./levels";
import { useDocumentAlert } from "./useDocumentAlert";

const favicon = () => decodeURIComponent(document.querySelector<HTMLLinkElement>('link[rel~="icon"]')?.href ?? "");

describe("useDocumentAlert", () => {
  it("names the level in the tab title and colours the favicon", () => {
    const { rerender } = renderHook(({ top }) => useDocumentAlert(top), {
      initialProps: { top: "danger" as LevelKey | undefined },
    });
    expect(document.title).toBe("🔥 NGUY HIỂM — FireWatch");
    expect(favicon()).toContain("#B42318");

    rerender({ top: "suspicious" });
    expect(document.title).toBe("⚠ Nghi ngờ — FireWatch");
    expect(favicon()).toContain("#F2A900");

    rerender({ top: "safe" });
    expect(document.title).toBe("FireWatch");
    expect(favicon()).toContain("#94C7DC");

    rerender({ top: undefined });
    expect(document.title).toBe("FireWatch");
    expect(document.querySelectorAll('link[rel~="icon"]')).toHaveLength(1);
  });
});
