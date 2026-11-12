import { Cpu, Gauge, Images, Timer } from "lucide-react";
import type { Status } from "../api/types";
import { fmtNum, fmtPct } from "../format";
import { StatCard } from "./StatCard";

interface Props {
  /** Status of the running session (null: "–" in every card). */
  st: Status | null;
  /** Accessible name of the row. */
  label: string;
  className?: string;
}

/** The four headline figures of a running session (Live and Video test): FPS, share run through YOLO, latency, events. */
export function RunStats({ st, label, className = "" }: Props) {
  return (
    <section aria-label={label} className={`grid grid-cols-2 gap-3 md:gap-4 lg:grid-cols-4 ${className}`}>
      <StatCard icon={Gauge} label="Tốc độ" value={fmtNum(st?.fps)} unit={st ? "fps" : undefined} />
      <StatCard icon={Cpu} label="Khung chạy YOLO" value={fmtPct(st?.yolo_ratio)} />
      <StatCard icon={Timer} label="Độ trễ TB" value={fmtNum(st?.mean_latency_ms)} unit={st ? "ms" : undefined} />
      <StatCard icon={Images} label="Sự kiện" value={st ? st.events ?? 0 : "–"} />
    </section>
  );
}
