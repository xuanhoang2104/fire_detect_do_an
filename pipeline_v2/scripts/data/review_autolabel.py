"""DUYET NHANH nhan tu dong: hien TUNG anh da auto-label (box ve san), nguoi duyet chi bam TOT / XAU (khong ve box).

Thay cho gan nhan thu cong: model/bo bam de xuat box, nguoi chi xac nhan. Ket qua dung de
  (1) do do chinh xac nhan gia theo nguon/lop (bao cao --report, co khoang tin cay Wilson);
  (2) loai anh XAU khoi train (bad.txt) / giu anh TOT (good.txt);
  (3) lam tap kiem dinh/test muc KHUNG: nguoi duyet ghi "thieu lua" -> khung CO lua ma box thieu -> do duoc recall
      ma khong can ve bbox (mau lay DEU theo thoi gian/ngau nhien, KHONG theo diem detector, de khong thien vi).

    # tao hang doi (mau co dinh, moi nguoi duyet cung 1 bo) va mo trinh duyet:
    python scripts/data/review_autolabel.py --name pseudo_s2 --list ../firesmoke_data/work/lists/student2/pseudo_train.txt \
        --data ../firesmoke_data/work/lists/student2/data.yaml --sample 400 --reviewer A
    # anh + nhan YOLO canh nhau (vd. work/review_occ/obj_train_data):
    python scripts/data/review_autolabel.py --name occ --dir ../firesmoke_data/work/review_occ/obj_train_data --reviewer B
    # tong hop (2 nguoi -> Cohen kappa), ghi good.txt / bad.txt:
    python scripts/data/review_autolabel.py --name pseudo_s2 --report

Phim: G/-> = TOT, B = XAU, U = khong chac, 1-4 = ly do (box thua/sai cho, thieu lua-khoi, sai lop, box lech),
      <-/Backspace = anh truoc, H = an/hien box, N = nhay toi anh chua duyet. Moi lan bam duoc ghi ngay vao CSV
      (lan bam sau cung thang), dong trinh duyet/mo lai van tiep tuc dung cho cu.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import random
import sys
import threading
import time
import webbrowser
from collections import Counter, defaultdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # goc pipeline_v2 -> import duoc pv2
from pv2.cli import resolve  # noqa: E402

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}
NAMES = {0: "fire", 1: "smoke"}
REASONS = {"1": "box_thua", "2": "thieu", "3": "sai_lop", "4": "box_lech"}
VERDICTS = ("good", "bad", "unsure")


# ---------------------------------------------------------------- ham thuan (co test)
def source_of(path: str) -> str:
    """Nguon cua anh: phan truoc '__' dau tien cua ten file (frames/<nguon>__...), neu khong co thi thu muc cha."""
    name = Path(path).name
    return name.split("__")[0] if "__" in name else Path(path).parent.name


def stratified_sample(paths: list[str], n: int, seed: int = 0) -> list[str]:
    """Lay n anh, chia DEU theo nguon (nguon it anh lay het, phan du chia cho nguon con lai). n<=0 -> lay het."""
    if n <= 0 or n >= len(paths):
        out = list(paths)
        random.Random(seed).shuffle(out)
        return out
    groups: dict[str, list[str]] = defaultdict(list)
    for p in paths:
        groups[source_of(p)].append(p)
    rng = random.Random(seed)
    for g in groups.values():
        rng.shuffle(g)
    quota, left, keys = {}, n, sorted(groups, key=lambda k: len(groups[k]))
    for i, k in enumerate(keys):
        q = min(len(groups[k]), left // (len(keys) - i))
        quota[k], left = q, left - q
    out = [p for k in keys for p in groups[k][:quota[k]]]
    rng.shuffle(out)
    return out


def read_yolo(txt: Path | None) -> list[dict]:
    """Nhan YOLO (cls cx cy w h [score]) -> list box toa do chuan hoa x1,y1,x2,y2."""
    if txt is None or not Path(txt).exists():
        return []
    out = []
    for line in Path(txt).read_text(encoding="utf-8").split("\n"):
        v = line.split()
        if len(v) < 5:
            continue
        c, cx, cy, w, h = int(float(v[0])), *map(float, v[1:5])
        b = {"cls": c, "name": NAMES.get(c, str(c)), "x1": cx - w / 2, "y1": cy - h / 2, "x2": cx + w / 2, "y2": cy + h / 2}
        if len(v) > 5:
            b["score"] = float(v[5])
        out.append(b)
    return out


def load_verdicts(path: Path) -> dict[str, dict]:
    """{anh: dong cuoi cung} - bam lai thi lan sau thang."""
    out: dict[str, dict] = {}
    if path.exists():
        with open(path, encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                out[r["image"]] = r
    return out


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (0.0, 1.0)
    p, d = k / n, 1 + z * z / n
    c = p + z * z / (2 * n)
    r = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - r) / d, (c + r) / d)


def kappa(a: dict[str, str], b: dict[str, str]) -> tuple[float, int]:
    """Cohen kappa giua 2 nguoi tren anh ca hai cung danh gia (good/bad/unsure)."""
    common = sorted(set(a) & set(b))
    n = len(common)
    if n == 0:
        return (float("nan"), 0)
    po = sum(a[k] == b[k] for k in common) / n
    ca, cb = Counter(a[k] for k in common), Counter(b[k] for k in common)
    pe = sum(ca[v] * cb[v] for v in set(ca) | set(cb)) / (n * n)
    return ((po - pe) / (1 - pe) if pe < 1 else 1.0, n)


def summarize(queue: list[dict], verdicts: dict[str, dict]) -> dict:
    """Ti le TOT theo nguon va theo lop co box (anh khong unsure), + dem ly do XAU."""
    by_src: dict[str, Counter] = defaultdict(Counter)
    by_cls: dict[str, Counter] = defaultdict(Counter)
    reasons: Counter = Counter()
    for q in queue:
        v = verdicts.get(q["image"])
        if not v or v["verdict"] == "unsure":
            continue
        good = v["verdict"] == "good"
        by_src[q["source"]]["n"] += 1
        by_src[q["source"]]["good"] += good
        for c in (q["classes"].split("+") if q["classes"] else ["(rong)"]):
            by_cls[c]["n"] += 1
            by_cls[c]["good"] += good
        for r in filter(None, v.get("reasons", "").split("+")):
            reasons[r] += 1

    def table(d):
        return {k: {"n": c["n"], "good": c["good"], "ti_le_tot": round(c["good"] / c["n"], 3),
                    "ci95": [round(x, 3) for x in wilson(c["good"], c["n"])]} for k, c in sorted(d.items())}
    tot = Counter()
    for c in by_src.values():
        tot.update(c)
    return {"tong": table({"tat_ca": tot}) if tot["n"] else {}, "theo_nguon": table(by_src), "theo_lop": table(by_cls),
            "ly_do_xau": dict(reasons), "da_duyet": sum(1 for q in queue if q["image"] in verdicts), "tong_hang_doi": len(queue)}


# ---------------------------------------------------------------- tim nhan cho anh
def make_label_lookup(data_yamls: list[str] | None):
    """Co --data (labels_clean) -> dung label_finder cua pipeline (thu lan luot tung data.yaml);
    khong thi .txt canh anh hoac images/->labels/."""
    from pv2.data.label_clean import label_finder
    finders = [label_finder(resolve(d)) for d in data_yamls or []]

    def look(img: str) -> Path | None:
        p = Path(img)
        for finder in finders:
            try:
                lab = Path(finder(img))
                if lab.exists():
                    return lab
            except KeyError:
                continue
        for cand in (p.with_suffix(".txt"), Path(str(p.parent).replace("images", "labels")) / f"{p.stem}.txt"):
            if cand.exists():
                return cand
        return None
    return look


def build_queue(args) -> list[dict]:
    paths: list[str] = []
    for lst in args.list or []:
        paths += [l.strip() for l in resolve(lst).read_text(encoding="utf-8").splitlines() if l.strip()]
    for d in args.dir or []:
        paths += [str(p) for p in sorted(resolve(d).rglob("*")) if p.suffix.lower() in IMG_EXT]
    paths = list(dict.fromkeys(paths))
    if not paths:
        sys.exit("[loi] khong co anh (--list / --dir)")
    look = make_label_lookup(args.data)
    out = []
    for p in stratified_sample(paths, args.sample, args.seed):
        lab = look(p)
        boxes = read_yolo(lab)
        out.append({"image": p, "label": str(lab) if lab else "", "source": source_of(p),
                    "n_box": len(boxes), "classes": "+".join(sorted({b["name"] for b in boxes}))})
    return out


# ---------------------------------------------------------------- may chu web cuc bo
PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8"><title>Duyệt nhãn tự động</title>
<style>
:root{--bg:#111;--fg:#eee;--mut:#999;--good:#2e9d4f;--bad:#c0392b;--uns:#b7950b}
body{margin:0;background:var(--bg);color:var(--fg);font:14px system-ui,sans-serif;display:flex;flex-direction:column;height:100vh}
header{padding:8px 16px;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
#bar{flex:1;min-width:160px;height:8px;background:#333;border-radius:4px;overflow:hidden}#bar>div{height:100%;background:var(--good)}
main{flex:1;display:flex;justify-content:center;align-items:center;min-height:0;overflow:hidden}
canvas{max-width:100%;max-height:100%}
footer{padding:8px 16px;display:flex;gap:8px;flex-wrap:wrap;align-items:center}
button{font:inherit;padding:8px 14px;border:0;border-radius:6px;cursor:pointer;color:#fff;background:#444}
.g{background:var(--good)}.b{background:var(--bad)}.u{background:var(--uns)}.on{outline:3px solid #fff}
#st{font-weight:600}.mut{color:var(--mut)}
</style></head><body>
<header><b id="pos"></b><div id="bar"><div></div></div><span id="st"></span><span class="mut" id="src"></span></header>
<main><canvas id="cv"></canvas></main>
<footer>
<button class="g" onclick="vote('good')">Tốt (G / →)</button>
<button class="b" onclick="vote('bad')">Xấu (B)</button>
<button class="u" onclick="vote('unsure')">Không chắc (U)</button>
<span class="mut">Lý do:</span>
<button data-r="1" onclick="tog('1')">1 box thừa/sai chỗ</button>
<button data-r="2" onclick="tog('2')">2 thiếu lửa/khói</button>
<button data-r="3" onclick="tog('3')">3 sai lớp</button>
<button data-r="4" onclick="tog('4')">4 box lệch</button>
<span class="mut">← quay lại · H ẩn/hiện box · N tới ảnh chưa duyệt</span>
</footer>
<script>
let i=0,n=0,item=null,img=new Image(),show=true,rs=new Set();
const cv=document.getElementById('cv'),cx=cv.getContext('2d');
const COL={fire:'#ff2d2d',smoke:'#4fc3f7'};
async function load(k){const r=await fetch('/api/item?i='+k);item=await r.json();i=item.i;n=item.n;
 rs=new Set((item.verdict&&item.verdict.reasons||'').split('+').filter(x=>x).map(x=>({box_thua:'1',thieu:'2',sai_lop:'3',box_lech:'4'})[x]));
 img=new Image();img.onload=draw;img.src='/img?i='+i+'&t='+Date.now();info();}
function info(){document.getElementById('pos').textContent=(i+1)+' / '+n;
 document.querySelector('#bar>div').style.width=(100*item.done/n)+'%';
 const v=item.verdict;const st=document.getElementById('st');
 st.textContent=v?({good:'TỐT',bad:'XẤU',unsure:'KHÔNG CHẮC'})[v.verdict]+(v.reasons?' ('+v.reasons+')':''):'chưa duyệt';
 st.style.color=v?({good:'#2e9d4f',bad:'#e74c3c',unsure:'#d4ac0d'})[v.verdict]:'#999';
 document.getElementById('src').textContent=item.source+' · '+item.boxes.length+' box · '+item.image.split(/[\\/]/).pop();
 document.querySelectorAll('[data-r]').forEach(b=>b.classList.toggle('on',rs.has(b.dataset.r)));}
function draw(){const m=document.querySelector('main'),s=Math.min(m.clientWidth/img.naturalWidth,m.clientHeight/img.naturalHeight);
 const W=Math.round(img.naturalWidth*s),H=Math.round(img.naturalHeight*s);cv.width=W;cv.height=H;cx.drawImage(img,0,0,W,H);
 if(!show)return;const lw=Math.max(2,Math.round(W/300));cx.lineWidth=lw;cx.font=(10+lw*4)+'px sans-serif';
 for(const b of item.boxes){const c=COL[b.name]||'#ff0';cx.strokeStyle=c;cx.fillStyle=c;
  cx.strokeRect(b.x1*W,b.y1*H,(b.x2-b.x1)*W,(b.y2-b.y1)*H);
  cx.fillText(b.name+(b.score!==undefined?' '+b.score.toFixed(2):''),b.x1*W+2,Math.max(12+lw*4,b.y1*H-4));}}
function tog(r){rs.has(r)?rs.delete(r):rs.add(r);info();}
async function vote(v){if(v==='good')rs.clear();
 const rmap={'1':'box_thua','2':'thieu','3':'sai_lop','4':'box_lech'};
 await fetch('/api/vote',{method:'POST',headers:{'Content-Type':'application/json'},
  body:JSON.stringify({i:i,verdict:v,reasons:[...rs].sort().map(x=>rmap[x]).join('+')})});
 load(Math.min(i+1,n-1));}
document.addEventListener('keydown',e=>{const k=e.key.toLowerCase();
 if(k==='g'||k==='arrowright')vote('good');else if(k==='b')vote('bad');else if(k==='u')vote('unsure');
 else if('1234'.includes(k)&&k.length===1)tog(k);else if(k==='arrowleft'||k==='backspace'){e.preventDefault();load(Math.max(0,i-1));}
 else if(k==='h'){show=!show;draw();}else if(k==='n')load(-1);});
window.addEventListener('resize',draw);
load(-1);
</script></body></html>"""


class State:
    def __init__(self, queue: list[dict], vpath: Path, reviewer: str):
        self.queue, self.vpath, self.reviewer = queue, vpath, reviewer
        self.verdicts = load_verdicts(vpath)
        self.lock = threading.Lock()

    def first_todo(self) -> int:
        return next((k for k, q in enumerate(self.queue) if q["image"] not in self.verdicts), len(self.queue) - 1)

    def item(self, k: int) -> dict:
        k = self.first_todo() if k < 0 else max(0, min(k, len(self.queue) - 1))
        q = self.queue[k]
        return {"i": k, "n": len(self.queue), "done": len(self.verdicts), "image": q["image"], "source": q["source"],
                "boxes": read_yolo(Path(q["label"]) if q["label"] else None), "verdict": self.verdicts.get(q["image"])}

    def vote(self, k: int, verdict: str, reasons: str) -> None:
        if verdict not in VERDICTS:
            raise ValueError(verdict)
        q = self.queue[k]
        row = {"image": q["image"], "verdict": verdict, "reasons": reasons, "reviewer": self.reviewer,
               "time": time.strftime("%Y-%m-%dT%H:%M:%S")}
        with self.lock:
            new = not self.vpath.exists()
            with open(self.vpath, "a", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=list(row))
                if new:
                    w.writeheader()
                w.writerow(row)
            self.verdicts[q["image"]] = row


def serve(state: State, port: int, open_browser: bool) -> None:
    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, body: bytes, ctype: str):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            u = urlparse(self.path)
            qs = parse_qs(u.query)
            k = int(qs.get("i", ["-1"])[0])
            if u.path == "/":
                self._send(200, PAGE.encode("utf-8"), "text/html; charset=utf-8")
            elif u.path == "/api/item":
                self._send(200, json.dumps(state.item(k)).encode("utf-8"), "application/json")
            elif u.path == "/img":
                p = Path(state.queue[max(0, min(k, len(state.queue) - 1))]["image"])
                ext = p.suffix.lower().lstrip(".")
                self._send(200, p.read_bytes(), f"image/{'jpeg' if ext in ('jpg', 'jpeg') else ext}")
            else:
                self._send(404, b"", "text/plain")

        def do_POST(self):
            if urlparse(self.path).path != "/api/vote":
                return self._send(404, b"", "text/plain")
            d = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            state.vote(int(d["i"]), d["verdict"], d.get("reasons", ""))
            self._send(200, b"{}", "application/json")

    srv = ThreadingHTTPServer(("127.0.0.1", port), H)  # chi may nay truy cap
    url = f"http://127.0.0.1:{port}/"
    print(f"[duyet] {len(state.queue)} anh, da duyet {len(state.verdicts)} -> mo {url}  (Ctrl+C de dung)")
    if open_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


# ---------------------------------------------------------------- bao cao
def report(out: Path) -> None:
    queue = list(csv.DictReader(open(out / "queue.csv", encoding="utf-8", newline="")))
    files = sorted(out.glob("verdicts_*.csv"))
    if not files:
        sys.exit("[loi] chua co verdicts_*.csv")
    per = {f.stem.split("_", 1)[1]: load_verdicts(f) for f in files}
    res = {"nguoi_duyet": {}, "kappa": {}}
    for who, v in per.items():
        res["nguoi_duyet"][who] = summarize(queue, v)
    names = list(per)
    for a in range(len(names)):
        for b in range(a + 1, len(names)):
            k, m = kappa({i: r["verdict"] for i, r in per[names[a]].items()}, {i: r["verdict"] for i, r in per[names[b]].items()})
            res["kappa"][f"{names[a]}~{names[b]}"] = {"kappa": round(k, 3), "so_anh_chung": m}
    # gop: TOT khi moi nguoi da duyet anh do deu noi TOT; XAU khi co nguoi noi XAU
    good, bad = [], []
    for q in queue:
        vs = [per[w][q["image"]]["verdict"] for w in per if q["image"] in per[w]]
        if not vs or "unsure" in vs and "bad" not in vs:
            continue
        (bad if "bad" in vs else good).append(q["image"])
    (out / "good.txt").write_text("\n".join(good) + "\n", encoding="utf-8")
    (out / "bad.txt").write_text("\n".join(bad) + "\n", encoding="utf-8")
    res["gop"] = {"good": len(good), "bad": len(bad)}
    (out / "report.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(res, ensure_ascii=False, indent=2))
    print(f"[ok] {out / 'report.json'}, good.txt ({len(good)}), bad.txt ({len(bad)})")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True, help="ten phien duyet -> work/review_auto/<name>/")
    ap.add_argument("--root", default="../firesmoke_data/work/review_auto")
    ap.add_argument("--list", nargs="*", help="file danh sach anh (1 duong dan/dong)")
    ap.add_argument("--dir", nargs="*", help="thu muc anh (nhan .txt canh anh hoac images/->labels/)")
    ap.add_argument("--data", nargs="*", help="data.yaml co labels_clean (nhan sach/nhan gia cua pipeline)")
    ap.add_argument("--sample", type=int, default=0, help="so anh lay mau chia deu theo nguon (0 = tat ca)")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--reviewer", default="A")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    out = resolve(args.root) / args.name
    out.mkdir(parents=True, exist_ok=True)
    if args.report:
        return report(out)
    qpath = out / "queue.csv"
    if qpath.exists():  # hang doi da co -> giu nguyen (moi nguoi duyet cung 1 bo, cung thu tu)
        queue = list(csv.DictReader(open(qpath, encoding="utf-8", newline="")))
    else:
        queue = build_queue(args)
        with open(qpath, "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(queue[0]))
            w.writeheader()
            w.writerows(queue)
        print(f"[ok] hang doi {len(queue)} anh -> {qpath}  {dict(Counter(q['source'] for q in queue))}")
    serve(State(queue, out / f"verdicts_{args.reviewer}.csv", args.reviewer), args.port, not args.no_browser)


if __name__ == "__main__":
    main()
