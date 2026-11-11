import { Film, History, Radio, Video, type LucideIcon } from "lucide-react";
import type { Tab } from "../hooks/useHashTab";

export interface NavItem { id: Tab; label: string; short: string; icon: LucideIcon }

/** The four destinations, shared by Sidebar (full label) and BottomNav (short label). */
export const NAV: readonly NavItem[] = [
  { id: "live", label: "Giám sát trực tiếp", short: "Trực tiếp", icon: Radio },
  { id: "video", label: "Kiểm thử video", short: "Kiểm thử", icon: Film },
  { id: "history", label: "Lịch sử", short: "Lịch sử", icon: History },
  { id: "record", label: "Quay video", short: "Quay video", icon: Video },
];

export const tabHref = (t: Tab) => `#/${t}`;
