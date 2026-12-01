import { contrastRatio } from "./contrast";
const pairs: [string, string, number][] = [
  ["#1A1D21", "#94C7DC", 4.5], ["#2F6F8A", "#FFFFFF", 4.5], ["#2F6F8A", "#F4F7F9", 4.5],
  ["#0F766E", "#FFFFFF", 4.5], ["#0F766E", "#E6F4EC", 4.5], ["#8A5A00", "#FFF4D6", 4.5],
  ["#1A1D21", "#F2A900", 4.5], ["#FFFFFF", "#B42318", 4.5], ["#B42318", "#FDE7E5", 4.5],
  ["#5D6570", "#FFFFFF", 4.5], ["#4E5A63", "#F4F7F9", 4.5],
  ["#4CC38A", "#161D21", 4.5], ["#F5B83D", "#161D21", 4.5], ["#FF6B5E", "#161D21", 4.5],
  ["#9AA3AD", "#161D21", 4.5], ["#9AA7AF", "#0F1417", 4.5], ["#94C7DC", "#161D21", 4.5],
  // v2 brand-forward shell (spec 5.6). Light: page ground #F4F9FB, brand sidebar, white pill, brand-tinted icon tile.
  ["#1A1D21", "#F4F9FB", 4.5], ["#4E5A63", "#F4F9FB", 4.5], ["#2F6F8A", "#F4F9FB", 4.5], ["#5D6570", "#F4F9FB", 4.5],
  ["#1A1D21", "#C4E0EC", 4.5], // sidebar ink on hover (white 45% over #94C7DC)
  ["#1A1D21", "#FFFFFF", 4.5], ["#2F6F8A", "#E8F3F8", 4.5], ["#4E5A63", "#EAF0F3", 4.5],
  // Dark: steel-blue sidebar #1F4252 (text, brand icons, focus ring = sidebar ink), hover = brand 12% over it
  // (#2D5263), brand pill for the current item; #16262E stays the dark brand-soft (stat icon tiles).
  ["#E6ECEF", "#1F4252", 4.5], ["#94C7DC", "#1F4252", 4.5], ["#E6ECEF", "#2D5263", 4.5], ["#94C7DC", "#2D5263", 4.5],
  ["#E6ECEF", "#16262E", 4.5], ["#94C7DC", "#16262E", 4.5], ["#0F1A24", "#94C7DC", 4.5], ["#E6ECEF", "#0F1417", 4.5],
  ["#9AA7AF", "#161D21", 4.5], ["#4E5A63", "#FFFFFF", 4.5],
  // Level-pill text colours on the header (page ground) behind the pills, light then dark.
  ["#0F766E", "#F4F9FB", 4.5], ["#8A5A00", "#F4F9FB", 4.5], ["#B42318", "#F4F9FB", 4.5], ["#4E5A63", "#F4F9FB", 4.5],
  ["#4CC38A", "#0F1417", 4.5], ["#F5B83D", "#0F1417", 4.5], ["#FF6B5E", "#0F1417", 4.5], ["#9AA7AF", "#0F1417", 4.5],
  // Dark pill fills.
  ["#4CC38A", "#12261D", 4.5], ["#F5B83D", "#2C2412", 4.5], ["#9AA7AF", "#11181B", 4.5],
];
test.each(pairs)("%s on %s >= %d:1", (fg, bg, min) => expect(contrastRatio(fg, bg)).toBeGreaterThanOrEqual(min));
