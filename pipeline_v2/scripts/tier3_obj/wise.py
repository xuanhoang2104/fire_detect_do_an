"""WiSE-FT (Wortsman et al., CVPR 2022 "Robust fine-tuning of zero-shot models"): tron trong so
theta_alpha = (1 - alpha) * theta_0 + alpha * theta_ft  (theta_0 = YOLOE goc voi dau lop dong khoi tao tu embedding chu,
cung kien truc; theta_ft = ban fine-tune). Giu duoc kha nang tong quat cua mo hinh goc khi doi mien (camera nhom, IR, goc cao).
Dung: python wise.py <theta_0.pt> <theta_ft.pt> <alpha> <ra.pt>"""
import copy
import sys

import torch


def main():
    p0, pf, alpha, out = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4]
    c0 = torch.load(p0, map_location="cpu", weights_only=False)
    cf = torch.load(pf, map_location="cpu", weights_only=False)
    m0, mf = c0["model"].float(), cf["model"].float()
    s0, sf = m0.state_dict(), mf.state_dict()
    assert s0.keys() == sf.keys(), "khac kien truc"
    mix = {}
    for k in sf:
        if sf[k].dtype.is_floating_point and s0[k].shape == sf[k].shape:
            mix[k] = (1 - alpha) * s0[k] + alpha * sf[k]
        else:
            mix[k] = sf[k]
    m = copy.deepcopy(mf)
    m.load_state_dict(mix)
    ck = dict(cf)
    ck["model"] = m.half()
    ck["ema"] = None
    ck["optimizer"] = None
    ck["wise"] = {"theta_0": p0, "theta_ft": pf, "alpha": alpha}
    torch.save(ck, out)
    print("ghi", out, "alpha", alpha)


if __name__ == "__main__":
    main()
