"""So sanh 2 lan chay TOAN HE (31_run_hybrid.py --context): Tier 3 cu vs che do gop (docs/32). 19/10/2026."""
import glob
import json
import os
import statistics
import sys

sys.stdout.reconfigure(encoding="utf-8")
O = "E:/firesmoke_obj"


def load(name):
    return {os.path.basename(f): json.load(open(f, encoding="utf-8")) for f in glob.glob(f"{O}/sys_{name}/json/*.json")}


def summ(R):
    fire = [d for d in R.values() if d["nhan"] != "khong_chay"]
    neg = [d for d in R.values() if d["nhan"] == "khong_chay"]
    t = [d["lan_dau"]["nguy_hiem"] for d in fire if d["lan_dau"]["nguy_hiem"] is not None]
    return {"video_chay": len(fire), "len_NGUY_HIEM": sum(d["muc_cao_nhat"] >= 3 for d in fire),
            "chay_>=NGHI_NGO": sum(d["muc_cao_nhat"] >= 2 for d in fire),
            "t_NGUY_HIEM_trung_vi_s": round(statistics.median(t), 2) if t else None,
            "video_khong_chay": len(neg), "khong_chay_bao_NGUY_HIEM": sum(d["muc_cao_nhat"] >= 3 for d in neg),
            "khong_chay_NGHI_NGO": sum(d["muc_cao_nhat"] == 2 for d in neg),
            "tier3_ms_trung_vi": round(statistics.median([d["tier3"]["ms_trung_vi"] for d in R.values() if d.get("tier3")]), 1)}


def main():
    a, b = load(sys.argv[1] if len(sys.argv) > 1 else "cu"), load(sys.argv[2] if len(sys.argv) > 2 else "gop")
    common = sorted(set(a) & set(b))
    a, b = {k: a[k] for k in common}, {k: b[k] for k in common}
    sa, sb = summ(a), summ(b)
    print(f"{len(common)} video chung")
    for k in sa:
        print(f"  {k:28s} cu {str(sa[k]):>7s} | gop {str(sb[k]):>7s}")
    print("Video doi ket qua (muc cao nhat / thoi diem NGUY HIEM / do vat Tier 3):")
    diff = []
    for k in common:
        x, y = a[k], b[k]
        if x["muc_cao_nhat"] != y["muc_cao_nhat"] or (x["lan_dau"]["nguy_hiem"] or -1) != (y["lan_dau"]["nguy_hiem"] or -1):
            diff.append(k)
            print(f"  {k[:45]:45s} [{x['nhan']}] muc {x['muc_cao_nhat']}->{y['muc_cao_nhat']} | NH "
                  f"{x['lan_dau']['nguy_hiem']}->{y['lan_dau']['nguy_hiem']}")
            print(f"     do vat cu : {x['tier3']['do_vat']}\n     do vat gop: {y['tier3']['do_vat']}")
    json.dump({"cu": sa, "gop": sb, "doi": diff}, open(f"{O}/sys_compare.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
