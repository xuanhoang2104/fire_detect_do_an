import { fmtAgo, fmtClock, fmtDateTime, fmtNum, fmtPct, fmtT } from "./format";

describe("format", () => {
  it("fmtT: mm:ss below an hour, HH:mm:ss above, – for null", () => {
    expect(fmtT(null)).toBe("–");
    expect(fmtT(undefined)).toBe("–");
    expect(fmtT(0)).toBe("00:00");
    expect(fmtT(31.0)).toBe("00:31");
    expect(fmtT(59.6)).toBe("01:00");
    expect(fmtT(3723)).toBe("01:02:03");
    expect(fmtT(-4)).toBe("00:00");
  });

  it("fmtPct / fmtNum", () => {
    expect(fmtPct(0.2246, 1)).toBe("22.5%");
    expect(fmtPct(0.34)).toBe("34%");
    expect(fmtPct(null)).toBe("–");
    expect(fmtNum(18.94)).toBe("18.9");
    expect(fmtNum(0.4, 2)).toBe("0.40");
    expect(fmtNum(undefined)).toBe("–");
  });

  it("fmtDateTime: local dd/MM HH:mm from epoch seconds, – for null", () => {
    expect(fmtDateTime(new Date(2026, 10, 2, 8, 5, 59).getTime() / 1000)).toBe("02/11 08:05");
    expect(fmtDateTime(new Date(2026, 0, 31, 23, 0).getTime() / 1000)).toBe("31/01 23:00");
    expect(fmtDateTime(null)).toBe("–");
  });

  it("fmtAgo: just now, minutes, hours, days; – for null", () => {
    expect(fmtAgo(null)).toBe("–");
    expect(fmtAgo(-5)).toBe("vừa xong");
    expect(fmtAgo(59)).toBe("vừa xong");
    expect(fmtAgo(60)).toBe("1 phút trước");
    expect(fmtAgo(3599)).toBe("59 phút trước");
    expect(fmtAgo(3600)).toBe("1 giờ trước");
    expect(fmtAgo(86400 * 2 + 5)).toBe("2 ngày trước");
  });

  it("fmtClock: local HH:mm; – for null", () => {
    expect(fmtClock(new Date(2026, 10, 2, 8, 5, 59).getTime() / 1000)).toBe("08:05");
    expect(fmtClock(null)).toBe("–");
  });
});
