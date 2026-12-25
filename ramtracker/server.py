"""JSON API + 靜態檔案伺服器，只監聽本機。"""
import json
import mimetypes
import re
import threading
import time
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from statistics import median
from urllib.parse import parse_qs, urlparse

from . import crawler, db

STATIC = Path(__file__).resolve().parent.parent / "static"
CRAWL_EVERY = 12 * 3600

# 總覽頁追蹤的主流規格：(代號, 類別, 名稱, 條件)；價格取原價屋同規格所有產品的中位數
SEGMENTS = [
    ("d5-32", "ram", "DDR5-6000 32GB（16G×2）", "gen=5 AND form='UDIMM' AND speed=6000 AND sticks=2 AND size=16"),
    ("d5-64", "ram", "DDR5-6000 64GB（32G×2）", "gen=5 AND form='UDIMM' AND speed=6000 AND sticks=2 AND size=32"),
    ("d5-nb16", "ram", "筆電 DDR5-5600 16GB", "gen=5 AND form='SO-DIMM' AND speed=5600 AND sticks=1 AND size=16"),
    ("d4-32", "ram", "DDR4-3200 32GB（16G×2）", "gen=4 AND form='UDIMM' AND speed=3200 AND sticks=2 AND size=16"),
    ("c-9800x3d", "cpu", "Ryzen 7 9800X3D", "p.mpn='Ryzen 7 9800X3D' AND variant='盒裝'"),
    ("c-7800x3d", "cpu", "Ryzen 7 7800X3D（散裝）", "p.mpn='Ryzen 7 7800X3D' AND variant='散裝'"),
    ("c-9950x3d", "cpu", "Ryzen 9 9950X3D", "p.mpn='Ryzen 9 9950X3D' AND variant='盒裝'"),
    ("c-270k", "cpu", "Core Ultra 7 270K Plus", "p.mpn='Core Ultra 7 270K Plus' AND variant='盒裝'"),
    ("p-5060", "pc", "搭 RTX 5060", "gpu='RTX 5060'"),
    ("p-5060ti", "pc", "搭 RTX 5060 Ti", "gpu='RTX 5060 Ti'"),
    ("p-5070", "pc", "搭 RTX 5070", "gpu='RTX 5070'"),
    ("p-5070ti", "pc", "搭 RTX 5070 Ti", "gpu='RTX 5070 Ti'"),
]


def perf(p):
    """由規格換算的理論值（非實測），只有記憶體適用。"""
    mt, cl = p["speed"], p["cl"]
    if not mt:
        return {}
    return {"bandwidth": round(mt * 8 / 1000, 1),           # 單通道 GB/s（64-bit）
            "latency": round(cl * 2000 / mt, 2) if cl else None}  # 首字延遲 ns


def change(series, days):
    """series: 依日期排序的 (date, price)。與 N 天前最近一筆比較的漲跌幅 %。"""
    if len(series) < 2:
        return None
    target = date.fromisoformat(series[-1][0]) - timedelta(days=days)
    old = [p for d, p in series if date.fromisoformat(d) <= target]
    # 基準點離目標日太遠就不算，以免把很久以前的價格當成 N 天前
    base = [d for d, _ in series if date.fromisoformat(d) <= target]
    if not old or (target - date.fromisoformat(base[-1])).days > max(14, days // 12):
        return None
    return round((series[-1][1] / old[-1] - 1) * 100, 1)


def latest_dates(con):
    return {r["source"]: r["d"] for r in con.execute(
        "SELECT source, MAX(date) d FROM runs WHERE ok=1 AND items>0 GROUP BY source")}


def api_status(con, _):
    rows = con.execute("SELECT source, date, at, ok, message FROM runs r WHERE date="
                       "(SELECT MAX(date) FROM runs WHERE source=r.source)").fetchall()
    n = con.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
    return {"sources": [dict(r) for r in rows], "records": n, "crawling": crawl_lock.locked()}


def api_products(con, _):
    last = latest_dates(con)
    hist = {}
    for r in con.execute("SELECT product_id, source, bundle, date, price, url, was FROM prices ORDER BY date"):
        hist.setdefault(r["product_id"], {}).setdefault((r["source"], r["bundle"]), []).append(
            (r["date"], r["price"], r["url"], r["was"]))
    out = []
    for p in con.execute("SELECT * FROM products"):
        h = hist.get(p["id"])
        if not h:
            continue
        kind = p["kind"]
        offers = [{"source": s, "bundle": b, "price": v[-1][1], "url": v[-1][2], **({"was": v[-1][3]} if v[-1][3] else {})}
                  for (s, b), v in h.items() if v[-1][0] == last.get(db.run_name(s, kind))]
        retail = [o for o in offers if not o["bundle"]] or offers
        main = h.get(("coolpc", 0)) or h.get(("pchome", 0)) or next(iter(h.values()))
        pairs = [(d, x) for d, x, *_ in main]
        seen = [x for _, x in pairs]
        item = {k: p[k] for k in ("id", *db.COLS)}
        price = min(o["price"] for o in retail) if retail else None
        item.update(perf(p), offers=offers, price=price, last_price=pairs[-1][1], last_date=pairs[-1][0],
                    per_gb=round(price / p["capacity"]) if price and kind == "ram" else None,
                    per_core=round(price / p["cores"]) if price and p["cores"] else None,
                    change30=change(pairs, 30) if offers else None, points=len(pairs), kind=kind,
                    # 紀錄夠多、價格真的變動過，才稱得上歷史低價
                    low=1 if offers and len(seen) >= 10 and seen[-1] == min(seen) < max(seen) else None)
        out.append({k: v for k, v in item.items() if v is not None})
    return out


def api_history(con, q):
    ids = [int(i) for i in q.get("ids", [""])[0].split(",") if i.isdigit()][:8]
    out = {}
    for i in ids:
        s = {}
        for r in con.execute("SELECT source, bundle, date, price FROM prices WHERE product_id=? ORDER BY date", (i,)):
            s.setdefault(f"{r['source']}{'-bundle' if r['bundle'] else ''}", []).append([r["date"], r["price"]])
        out[i] = s
    return out


def api_market(con, _):
    out = []
    for key, kind, label, where in SEGMENTS:
        by = {}
        for r in con.execute(f"SELECT date, price FROM prices JOIN products p ON p.id=product_id "
                             f"WHERE source='coolpc' AND bundle=0 AND p.kind='{kind}' AND {where} ORDER BY date"):
            by.setdefault(r["date"], []).append(r["price"])
        pts = [(d, round(median(v))) for d, v in by.items()]
        if pts:
            out.append({"key": key, "kind": kind, "label": label, "points": pts, "count": len(by[pts[-1][0]]),
                        "change30": change(pts, 30), "change365": change(pts, 365)})
    return out


ROUTES = {"/api/status": api_status, "/api/products": api_products,
          "/api/history": api_history, "/api/market": api_market}
crawl_lock = threading.Lock()


def run_crawl():
    if crawl_lock.acquire(blocking=False):
        try:
            crawler.crawl()
        finally:
            crawl_lock.release()


def start_crawl():
    if not crawl_lock.locked():
        threading.Thread(target=run_crawl, daemon=True).start()


def scheduler():
    while True:
        con = db.connect()
        row = con.execute("SELECT MAX(at) FROM runs WHERE message!='archive'").fetchone()[0]
        con.close()
        if not row or (datetime.now(crawler.TPE) - datetime.fromisoformat(row)).total_seconds() > CRAWL_EVERY:
            run_crawl()
        time.sleep(600)


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, ctype="application/json; charset=utf-8"):
        if not isinstance(body, bytes):
            body = json.dumps(body, ensure_ascii=False, separators=(",", ":")).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        url = urlparse(self.path)
        if url.path in ROUTES:
            con = db.connect()
            try:
                return self.send(200, ROUTES[url.path](con, parse_qs(url.query)))
            except Exception as e:
                self.log_error("API error: %r", e)
                return self.send(500, {"error": "伺服器發生錯誤"})
            finally:
                con.close()
        f = (STATIC / (url.path.lstrip("/") or "index.html")).resolve()
        if not f.is_relative_to(STATIC) or not f.is_file():
            return self.send(404, {"error": "找不到頁面"})
        ctype = {".js": "text/javascript"}.get(f.suffix) or mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        self.send(200, f.read_bytes(), ctype + "; charset=utf-8")

    def do_POST(self):
        # 自訂標頭可擋掉其他網站偷偷觸發抓價
        if self.path != "/api/crawl" or self.headers.get("X-Requested-With") != "ram-tracker":
            return self.send(404, {"error": "找不到頁面"})
        con = db.connect()
        row = con.execute("SELECT MAX(at) FROM runs WHERE message!='archive' AND ok=1").fetchone()[0]
        con.close()
        if row and (datetime.now(crawler.TPE) - datetime.fromisoformat(row)).total_seconds() < 600:
            return self.send(429, {"error": "10 分鐘內剛更新過，請稍後再試"})
        start_crawl()
        self.send(202, {"started": True})

    def log_message(self, fmt, *args):
        if not re.search(r'" 2\d\d ', fmt % args):
            super().log_message(fmt, *args)


def serve(port, auto=True):
    db.connect().close()
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    if auto:
        threading.Thread(target=scheduler, daemon=True).start()
    print(f"網站已啟動：http://localhost:{port}  （Ctrl+C 結束）")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
