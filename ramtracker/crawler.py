"""價格來源：原價屋、PChome 24h、以及用網際網路檔案館回補的原價屋歷史頁面。"""
import gzip
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from functools import lru_cache

from . import db
from .parser import parse, parse_coolpc
from .parts import attach_notes, parse_cpu, parse_pc

TPE = timezone(timedelta(hours=8))
UA = "Mozilla/5.0 (compatible; RamPriceTracker/1.0; personal use)"
COOLPC = "https://www.coolpc.com.tw/evaluate.php"
PCHOME = "https://ecshweb.pchome.com.tw/search/v4.3/all/results"
CACHE = db.DATA / "archive"
DELAY = 1.5          # 每次請求間隔秒數，避免造成對方負擔
PCHOME_PAGES = 15    # 每個關鍵字最多抓幾頁（每頁 20 筆）


def fetch(url, tries=3):
    for n in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=60) as r:
                body = r.read()
                return gzip.decompress(body) if body[:2] == b"\x1f\x8b" else body
        except (urllib.error.URLError, TimeoutError, ConnectionError, EOFError) as e:
            if n == tries - 1 or (isinstance(e, urllib.error.HTTPError) and e.code in (403, 404)):
                raise
            time.sleep(5 * (n + 1))


# 類別：(原價屋區塊標題, 解析函式, 少於幾筆就視為網站改版)
KINDS = {"ram": ("記憶體 RAM", parse, 20), "cpu": ("處理器 CPU", parse_cpu, 10), "pc": ("套裝產線", parse_pc, 15)}


def coolpc_items(raw, kind="ram"):
    heading, parser, least = KINDS[kind]
    items, rows, notes = [], [], []
    for title, group, price, bundle, was in parse_coolpc(raw.decode("cp950", "replace"), heading, notes):
        spec = parser(title, group)
        if spec:
            items.append((spec, price, bundle, COOLPC, was))
            rows.append((spec, group))
    if len(items) < least:
        raise ValueError(f"原價屋「{heading}」只解析出 {len(items)} 筆，疑似改版，本次不寫入")
    if kind != "ram":
        attach_notes(rows, notes)
    return items


def pchome_search(queries):
    """逐頁搜尋，產生不重複的 (品名, 價格, 網址)。"""
    seen = set()
    for q in queries:
        for page in range(1, PCHOME_PAGES + 1):
            data = json.loads(fetch(f"{PCHOME}?{urllib.parse.urlencode({'q': q, 'page': page})}"))
            for p in data.get("Prods") or []:
                name, price = p.get("Name", ""), p.get("Price")
                if p["Id"] not in seen and isinstance(price, int) and price >= 100 and "福利品" not in name:
                    seen.add(p["Id"])
                    yield name, price, "https://24h.pchome.com.tw/prod/" + p["Id"]
            time.sleep(DELAY)
            if page >= data.get("TotalPage", 0):
                break


def pchome_ram():
    items = []
    for name, price, url in pchome_search(("DDR5 記憶體", "DDR4 記憶體")):
        # 排除「主機板+記憶體」這類組合商品
        if "記憶體" not in name or any(w in name for w in ("主機板", "處理器", "+", "＋")):
            continue
        spec = parse(name)
        if spec and spec["brand"] != "其他":
            items.append((spec, price, False, url, None))
    if len(items) < 20:
        raise ValueError(f"PChome 記憶體只解析出 {len(items)} 筆，疑似改版，本次不寫入")
    return items


def pchome_cpu():
    items = []
    for name, price, url in pchome_search(("Ryzen 處理器", "Threadripper 處理器", "Intel Core 處理器")):
        # 整機與筆電的標題也會寫處理器型號，只收單顆的
        spec = parse_cpu(name) if "處理器" in name and not re.search(r"筆電|主機|桌機|電腦|顯卡|套餐|SSD|/\d+G/", name) else None
        if spec:
            items.append((spec, price, False, url, None))
    if len(items) < 10:
        raise ValueError(f"PChome CPU 只解析出 {len(items)} 筆，疑似改版，本次不寫入")
    return items


# (來源, 類別, 取得商品的函式)；page() 讓原價屋三個類別共用同一次下載
SOURCES = [("coolpc", kind, lambda page, kind=kind: coolpc_items(page(), kind)) for kind in KINDS] + [
    ("pchome", "ram", lambda page: pchome_ram()), ("pchome", "cpu", lambda page: pchome_cpu())]


def crawl(log=print):
    """抓今天的價格。單一來源失敗不影響其他來源。"""
    ok = True
    page = lru_cache(maxsize=1)(lambda: fetch(COOLPC))
    for source, kind, fn in SOURCES:
        run = db.run_name(source, kind)
        now = datetime.now(TPE)
        con = db.connect()
        try:
            n = db.save(con, source, f"{now:%Y-%m-%d}", fn(page), now.isoformat(timespec="seconds"), kind)
            log(f"{run}: 寫入 {n} 筆")
        except Exception as e:
            ok = False
            con.rollback()
            con.execute("INSERT INTO runs VALUES(?,?,?,0,0,?) ON CONFLICT DO UPDATE SET at=excluded.at, "
                        "message=excluded.message", (run, f"{now:%Y-%m-%d}", now.isoformat(timespec="seconds"), str(e)))
            con.commit()
            log(f"{run}: 失敗 - {e}")
        finally:
            con.close()
    return ok


def _snapshot(ts):
    path = CACHE / f"{ts}.html.gz"
    if not path.exists():
        try:
            raw = fetch(f"https://web.archive.org/web/{ts}id_/{COOLPC}")
        except Exception as e:
            return ts, f"下載失敗 {e}"
        tmp = path.with_suffix(".tmp")
        tmp.write_bytes(gzip.compress(raw))
        tmp.replace(path)
        time.sleep(1)
    return ts, None


def backfill(since="2025", log=print):
    """下載歷史存檔（已下載的會略過，可重複執行續傳），再依時間順序匯入。"""
    CACHE.mkdir(parents=True, exist_ok=True)
    q = urllib.parse.urlencode({"url": "coolpc.com.tw/evaluate.php", "from": since, "output": "txt",
                                "filter": "statuscode:200", "collapse": "timestamp:8", "fl": "timestamp"})
    stamps = fetch("https://web.archive.org/cdx/search/cdx?" + q).decode().split()
    log(f"檔案館共有 {len(stamps)} 天的存檔")
    with ThreadPoolExecutor(3) as pool:
        for i, (ts, err) in enumerate(pool.map(_snapshot, stamps), 1):
            if err or i % 20 == 0:
                log(f"[{i}/{len(stamps)}] {ts} {err or 'ok'}")
    rebuild(log, missing_only=True)


def rebuild(log=print, missing_only=False):
    """用已下載的存檔重新匯入歷史價（改過解析規則後用）。不會動到爬蟲自己抓的日期。

    missing_only：只補還沒有紀錄的日期與類別。"""
    con = db.connect()
    keep = {(r[0], r[1]) for r in con.execute(
        "SELECT source, date FROM runs WHERE ok=1" + ("" if missing_only else " AND message!='archive'"))}
    done = bad = 0
    for path in sorted(CACHE.glob("*.html.gz")):
        when = datetime.strptime(path.name[:14], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc).astimezone(TPE)
        date = f"{when:%Y-%m-%d}"
        todo = [k for k in KINDS if (db.run_name("coolpc", k), date) not in keep]
        raw = gzip.decompress(path.read_bytes()) if todo else b""
        for kind in todo:
            try:
                db.save(con, "coolpc", date, coolpc_items(raw, kind), when.isoformat(), kind)
                con.execute("UPDATE runs SET message='archive' WHERE source=? AND date=?", (db.run_name("coolpc", kind), date))
                con.commit()
                done += 1
            except ValueError as e:
                bad += 1
                log(f"{date}: 略過 - {e}")
    log(f"匯入 {done} 份歷史價，略過 {bad} 份")
    con.close()
