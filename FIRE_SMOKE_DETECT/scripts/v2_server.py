"""Khoi dong may chu HE THONG NHOM (v2, goi firesmoke_deploy) voi tham so Tier 3 GHI DE - KHONG sua file nao trong goi.

Chay bang Python MOI TRUONG CUA GOI, thu muc lam viec = goi (decision/v2_remote.py tu goi khi can):

    "D:\\fpt\\do an\\.venv_firesmoke_v2\\Scripts\\python.exe" scripts/v2_server.py --package "D:\\fpt\\do an\\firesmoke_deploy"
        --port 8001 --tier3-overrides "{\\"timing\\": {\\"refresh_s\\": 1.0}}" --state runs/detect/app/v2_server_state.json

Cach lam: doc config.yaml + configs/tier3_context.yaml cua goi, tron phan ghi de (vd quet do vat moi 1 s thay vi 10 s),
ghi file Tier 3 da tron vao thu muc cua FireWatch, roi nap server.app cua goi voi cau hinh do. Cap nhat goi moi (nhom thay
tai cho) khong lam mat thiet lap. Ghi file trang thai (pid, ghi de, phien ban) de FireWatch biet may chu dang chay voi
thiet lap nao -> khac thi khoi dong lai.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# = decision/v2_remote.py FIREWATCH_API (khong import duoc: script chay trong moi truong cua goi, trung ten 'firesmoke')
FIREWATCH_API = 2


def deep_merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        out[k] = deep_merge(out[k], v) if isinstance(v, dict) and isinstance(out.get(k), dict) else v
    return out


def add_firewatch_routes(app, st, auth, default_conf: float) -> None:
    """Endpoint rieng cua FireWatch, gan vao app FastAPI cua goi (khong sua file goi).

    POST /firewatch/tier1_conf?conf=0.05 -> doi nguong YOLO26n ngay luc chay: Engine.detect cua goi doc
    self.s["tier1"]["conf"] moi khung. Khong gui conf -> ve nguong goc (default_conf). Nguong dung chung cho moi camera."""
    from fastapi import Depends, HTTPException, Query

    @app.get("/firewatch/tier1_conf", dependencies=[Depends(auth)])
    def get_tier1_conf():
        if st.engine is None:
            raise HTTPException(503, "May chu v2 dang nap mo hinh")
        return {"tier1_conf": st.engine.s["tier1"]["conf"], "mac_dinh": default_conf, "so_camera": len(st.cameras)}

    @app.post("/firewatch/tier1_conf", dependencies=[Depends(auth)])
    def set_tier1_conf(conf: float | None = Query(None, ge=0.01, le=0.95)):
        if st.engine is None:
            raise HTTPException(503, "May chu v2 dang nap mo hinh")
        st.engine.s["tier1"]["conf"] = default_conf if conf is None else conf
        return {"tier1_conf": st.engine.s["tier1"]["conf"], "mac_dinh": default_conf}


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--package", required=True, help="thu muc goi firesmoke_deploy")
    p.add_argument("--port", type=int, default=8001)
    p.add_argument("--tier3-overrides", default="{}", help="JSON tron vao configs/tier3_context.yaml cua goi")
    p.add_argument("--settings-overrides", default="{}", help="JSON tron vao config.yaml cua goi (vd tier1.conf)")
    p.add_argument("--state", required=True, help="file JSON trang thai may chu (pid, ghi de)")
    a = p.parse_args()

    pkg = Path(a.package).resolve()
    sys.path.insert(0, str(pkg))          # 'firesmoke' / 'server' = cua GOI (khong phai cua FireWatch)
    os.chdir(pkg)                         # README cua goi: luon chay tu thu muc goc cua goi
    import yaml

    over = json.loads(a.tier3_overrides)
    state = Path(a.state).resolve()
    state.parent.mkdir(parents=True, exist_ok=True)
    settings_over = json.loads(a.settings_overrides)
    settings = deep_merge(yaml.safe_load((pkg / "config.yaml").read_text(encoding="utf-8")), settings_over)
    if over:
        t3_src = pkg / settings["tier3"]["config"]
        merged = deep_merge(yaml.safe_load(t3_src.read_text(encoding="utf-8")), over)
        t3_out = state.with_name("v2_tier3_context.yaml")   # duong dan trong yaml (weights/...) van tinh theo goc goi
        t3_out.write_text(yaml.safe_dump(merged, allow_unicode=True, sort_keys=False), encoding="utf-8")
        settings["tier3"]["config"] = str(t3_out)

    import firesmoke.pipeline as fp   # noqa: E402 - sau khi them goi vao sys.path

    fp.load_settings = lambda path=None: settings   # server.app goi load_settings() luc import -> dung cau hinh da tron
    import server.app as sa   # noqa: E402 - app FastAPI cua goi

    add_firewatch_routes(sa.app, sa.ST, sa.auth, float(settings["tier1"]["conf"]))
    version = getattr(__import__("firesmoke"), "__version__", "?")
    state.write_text(json.dumps({"pid": os.getpid(), "port": a.port, "tier3_overrides": over,
                                 "settings_overrides": settings_over, "phien_ban": version,
                                 "firewatch_api": FIREWATCH_API, "package": str(pkg)}, ensure_ascii=False),
                     encoding="utf-8")
    import uvicorn

    uvicorn.run(sa.app, host="127.0.0.1", port=a.port, workers=1)


if __name__ == "__main__":
    main()
