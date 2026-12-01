import { Boxes, Film, History, Image as ImageIcon, LayoutDashboard, Radio, Video, type LucideIcon } from "lucide-react";
import type { Tab } from "../hooks/useHashTab";

export interface NavItem { id: Tab; label: string; short: string; icon: LucideIcon }

/** The seven destinations, shared by Sidebar (full label) and BottomNav (short label). */
export const NAV: readonly NavItem[] = [
  { id: "overview", label: "Tổng quan", short: "Tổng quan", icon: LayoutDashboard },
  { id: "live", label: "Giám sát trực tiếp", short: "Giám sát", icon: Radio },
  { id: "video", label: "Kiểm thử video", short: "Kiểm thử", icon: Film },
  { id: "image", label: "Kiểm tra ảnh", short: "Ảnh", icon: ImageIcon },
  { id: "history", label: "Lịch sử", short: "Lịch sử", icon: History },
  { id: "models", label: "Mô hình", short: "Mô hình", icon: Boxes },
  { id: "record", label: "Quay video", short: "Quay video", icon: Video },
];

/** Phones show four of them in the bottom bar; the rest sit behind "Thêm". */
const PHONE_MAIN: readonly Tab[] = ["overview", "live", "video", "history"];
export const NAV_PHONE = NAV.filter((n) => PHONE_MAIN.includes(n.id));
export const NAV_MORE = NAV.filter((n) => !PHONE_MAIN.includes(n.id));

export const tabHref = (t: Tab) => `#/${t}`;
