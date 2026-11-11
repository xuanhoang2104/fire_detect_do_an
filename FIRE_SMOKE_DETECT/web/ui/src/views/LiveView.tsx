import type { ViewProps } from "./types";

/** Placeholder until the Giám sát trực tiếp tab is built; keeps the shell routable. */
export function LiveView(props: ViewProps) {
  void props;
  return <h1 className="text-[22px] leading-7 font-semibold">Giám sát trực tiếp</h1>;
}
