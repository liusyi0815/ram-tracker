"""用法：python app.py [serve|crawl|backfill|rebuild|export|dump|load]"""
import argparse
import sys
from datetime import datetime

from ramtracker import crawler

if __name__ == "__main__":
    if sys.stdout is None:  # pythonw（工作排程器）沒有主控台，改寫到記錄檔
        crawler.db.DATA.mkdir(exist_ok=True)
        sys.stdout = sys.stderr = open(crawler.db.DATA / "crawl.log", "a", encoding="utf-8")
        print(f"--- {datetime.now():%Y-%m-%d %H:%M:%S}")
    for s in (sys.stdout, sys.stderr):
        s.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    ap = argparse.ArgumentParser(description="記憶體價格追蹤")
    ap.add_argument("command", nargs="?", default="serve", choices=["serve", "crawl", "backfill", "rebuild", "export", "dump", "load"])
    ap.add_argument("--port", type=int, default=8000)
    ap.add_argument("--no-auto", action="store_true", help="serve 時不自動定期抓價")
    a = ap.parse_args()
    if a.command == "crawl":
        sys.exit(0 if crawler.crawl() else 1)
    elif a.command == "backfill":
        crawler.backfill()
    elif a.command == "rebuild":
        crawler.rebuild()
    elif a.command == "export":
        from ramtracker.export import export
        export()
    elif a.command in ("dump", "load"):
        from ramtracker import store
        getattr(store, a.command)()
    else:
        from ramtracker.server import serve
        serve(a.port, auto=not a.no_auto)
