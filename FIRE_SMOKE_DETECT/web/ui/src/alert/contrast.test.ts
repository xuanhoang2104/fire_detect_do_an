import { contrastRatio } from "./contrast";
const pairs: [string, string, number][] = [
  ["#1A1D21", "#94C7DC", 4.5], ["#2F6F8A", "#FFFFFF", 4.5], ["#2F6F8A", "#F4F7F9", 4.5],
  ["#0F766E", "#FFFFFF", 4.5], ["#0F766E", "#E6F4EC", 4.5], ["#8A5A00", "#FFF4D6", 4.5],
  ["#1A1D21", "#F2A900", 4.5], ["#FFFFFF", "#B42318", 4.5], ["#B42318", "#FDE7E5", 4.5],
  ["#5D6570", "#FFFFFF", 4.5], ["#4E5A63", "#F4F7F9", 4.5],
  ["#4CC38A", "#161D21", 4.5], ["#F5B83D", "#161D21", 4.5], ["#FF6B5E", "#161D21", 4.5],
  ["#9AA3AD", "#161D21", 4.5], ["#9AA7AF", "#0F1417", 4.5], ["#94C7DC", "#161D21", 4.5],
];
test.each(pairs)("%s on %s >= %d:1", (fg, bg, min) => expect(contrastRatio(fg, bg)).toBeGreaterThanOrEqual(min));
