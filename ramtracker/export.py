"""匯出不需要伺服器的靜態網站，可放在 GitHub Pages 之類的任何靜態空間。"""
import json
import shutil

from . import db, server

OUT = server.STATIC.parent / "site"


def export(out=OUT, con=None, log=print):
    own = con is None
    con = con or db.connect()
    try:
        products = server.api_products(con, {})
        if not products:
            raise SystemExit("資料庫還沒有價格，請先執行 python app.py crawl")
        history = {}
        for r in con.execute("SELECT product_id, source, bundle, date, price FROM prices ORDER BY product_id, date"):
            key = r["source"] + ("-bundle" if r["bundle"] else "")
            history.setdefault(r["product_id"], {}).setdefault(key, []).append([r["date"], r["price"]])
        status = server.api_status(con, {})
        # 錯誤細節只留在本機，公開版只需要知道成功與否
        status = {"crawling": False, "sources": [{**s, "message": ""} for s in status["sources"]]}
        files = {"products": products, "market": server.api_market(con, {}), "history": history, "status": status}
    finally:
        if own:
            con.close()

    (out / "data").mkdir(parents=True, exist_ok=True)
    for f in server.STATIC.iterdir():
        if f.is_file():
            shutil.copyfile(f, out / f.name)
    index = out / "index.html"
    page = index.read_text(encoding="utf-8")
    marked = page.replace('<html lang="zh-Hant">', '<html lang="zh-Hant" data-static>')
    if marked == page:
        raise RuntimeError("index.html 的 <html> 標籤改過，無法標記為靜態版")
    index.write_text(marked, encoding="utf-8", newline="\n")
    (out / ".nojekyll").touch()
    for name, data in files.items():
        (out / "data" / f"{name}.json").write_text(
            json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8", newline="\n")
    log(f"已匯出 {len(products)} 款產品到 {out}")
