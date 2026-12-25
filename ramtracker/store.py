"""資料庫與純文字檔互轉，讓價格紀錄能放進 Git（每天只多幾百行，依月份分檔）。"""
import json
from itertools import groupby

from . import db

STORE = db.DATA.parent / "store"
PRICE_COLS = "date source product_id bundle price url was".split()
RUN_COLS = "source date at ok items message".split()
PRODUCT_COLS = ["id", "mpn_key", "attr_key", *db.COLS]


def _write(path, cols, rows):
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        for row in (cols, *rows):
            f.write(json.dumps(list(row), ensure_ascii=False, separators=(",", ":")) + "\n")
    tmp.replace(path)


def _insert(con, table, path):
    with path.open(encoding="utf-8") as f:
        cols = json.loads(next(f))
        con.executemany(f"INSERT INTO {table}({','.join(cols)}) VALUES({','.join('?' * len(cols))})", map(json.loads, f))


def dump(store=STORE, con=None, log=print):
    own = con is None
    con = con or db.connect()
    try:
        n = con.execute("SELECT COUNT(*) FROM prices").fetchone()[0]
        if not n:
            raise SystemExit("資料庫是空的，不覆蓋既有紀錄")
        store.mkdir(parents=True, exist_ok=True)
        _write(store / "products.jsonl", PRODUCT_COLS, con.execute(f"SELECT {','.join(PRODUCT_COLS)} FROM products ORDER BY id"))
        # 錯誤細節不寫出，只保留程式需要的 archive 標記
        _write(store / "runs.jsonl", RUN_COLS, con.execute(
            "SELECT source, date, at, ok, items, CASE message WHEN 'archive' THEN message ELSE '' END FROM runs ORDER BY date, source"))
        rows = con.execute(f"SELECT {','.join(PRICE_COLS)} FROM prices ORDER BY date, source, product_id, bundle")
        for month, group in groupby(rows, lambda r: r["date"][:7]):
            _write(store / f"prices-{month}.jsonl", PRICE_COLS, group)
        log(f"已寫出 {n} 筆價格到 {store}")
    finally:
        if own:
            con.close()


def load(store=STORE, con=None, log=print):
    """只匯入空的資料庫，避免蓋掉本機既有資料。"""
    if not (store / "products.jsonl").exists():
        raise SystemExit(f"找不到 {store} 裡的紀錄，請先在有資料的電腦執行 python app.py dump")
    own = con is None
    con = con or db.connect()
    try:
        if con.execute("SELECT EXISTS(SELECT 1 FROM products)").fetchone()[0]:
            raise SystemExit("資料庫已有資料，不匯入；要重來請先移走 data/prices.db")
        with con:
            _insert(con, "products", store / "products.jsonl")
            _insert(con, "runs", store / "runs.jsonl")
            for path in sorted(store.glob("prices-*.jsonl")):
                _insert(con, "prices", path)
            con.execute("UPDATE products SET kind='ram' WHERE kind IS NULL")  # 舊紀錄沒有類別欄位
        log(f"已匯入 {con.execute('SELECT COUNT(*) FROM prices').fetchone()[0]} 筆價格")
    finally:
        if own:
            con.close()
