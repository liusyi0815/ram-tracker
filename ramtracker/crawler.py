"""價格來源：原價屋、PChome 24h、以及用網際網路檔案館回補的原價屋歷史頁面。"""
import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from . import db
from .parser import parse, parse_coolpc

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


def coolpc_items(raw):
    items = []
    for title, group, price, bundle in parse_coolpc(raw.decode("cp950", "replace")):
        spec = parse(title, group)
        if spec:
            items.append((spec, price, bundle, COOLPC))
    if len(items) < 20:
        raise ValueError(f"原價屋只解析出 {len(items)} 筆，疑似改版，本次不寫入")
    return items


def crawl_coolpc():
    return coolpc_items(fetch(COOLPC))


def crawl_pchome():
    items, seen = [], set()
    for q in ("DDR5 記憶體", "DDR4 記憶體"):
        for page in range(1, PCHOME_PAGES + 1):
            data = json.loads(fetch(f"{PCHOME}?{urllib.parse.urlencode({'q': q, 'page': page})}"))
            for p in data.get("Prods") or []:
                name, price = p.get("Name", ""), p.get("Price")
                if p["Id"] in seen or "記憶體" not in name or not isinstance(price, int) or price < 100:
                    continue
                seen.add(p["Id"])
                spec = parse(name)
                # 排除「主機板+記憶體」這類組合商品
                if spec and spec["brand"] != "其他" and not any(w in name for w in ("主機板", "處理器", "+", "＋", "福利品")):
                    items.append((spec, price, False, "https://24h.pchome.com.tw/prod/" + p["Id"]))
            time.sleep(DELAY)
            if page >= data.get("TotalPage", 0):
                break
    if len(items) < 20:
        raise ValueError(f"PChome 只解析出 {len(items)} 筆，疑似改版，本次不寫入")
    return items


SOURCES = {"coolpc": crawl_coolpc, "pchome": crawl_pchome}


def crawl(log=print):
    """抓今天的價格。單一來源失敗不影響其他來源。"""
    ok = True
    for source, fn in SOURCES.items():
        now = datetime.now(TPE)
        con = db.connect()
        try:
            n = db.save(con, source, f"{now:%Y-%m-%d}", fn(), now.isoformat(timespec="seconds"))
            log(f"{source}: 寫入 {n} 筆")
        except Exception as e:
            ok = False
            con.rollback()
            con.execute("INSERT INTO runs VALUES(?,?,?,0,0,?) ON CONFLICT DO UPDATE SET at=excluded.at, "
                        "message=excluded.message", (source, f"{now:%Y-%m-%d}", now.isoformat(timespec="seconds"), str(e)))
            con.commit()
            log(f"{source}: 失敗 - {e}")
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
    rebuild(log)


def rebuild(log=print):
    """用已下載的存檔重新匯入歷史價（改過解析規則後用）。不會動到爬蟲自己抓的日期。"""
    con = db.connect()
    live = {r[0] for r in con.execute("SELECT date FROM runs WHERE source='coolpc' AND ok=1 AND message!='archive'")}
    done = bad = 0
    for path in sorted(CACHE.glob("*.html.gz")):
        when = datetime.strptime(path.name[:14], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc).astimezone(TPE)
        date = f"{when:%Y-%m-%d}"
        if date in live:
            continue
        try:
            db.save(con, "coolpc", date, coolpc_items(gzip.decompress(path.read_bytes())), when.isoformat())
            con.execute("UPDATE runs SET message='archive' WHERE source='coolpc' AND date=?", (date,))
            con.commit()
            done += 1
        except ValueError as e:
            bad += 1
            log(f"{date}: 略過 - {e}")
    log(f"匯入 {done} 天歷史價，略過 {bad} 天")
    con.close()
