import { fmtNum, fmtPct, fmtT } from "./format";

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
});
