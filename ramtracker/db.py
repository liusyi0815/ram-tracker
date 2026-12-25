import json
import sqlite3
from pathlib import Path

from .parser import norm_mpn

DATA = Path(__file__).resolve().parent.parent / "data"
PATH = DATA / "prices.db"
COLS = ("name brand series mpn gen form sticks size capacity speed cl rgb color low_profile "
        "heatsink xmp expo die rank timings "
        "kind variant high cores threads base boost cache tdp igpu socket "       # CPU
        "cpu board ssd gpu vram psu extra win live note").split()                  # 套裝機；note 是目前的贈品或限制

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS products(
  id INTEGER PRIMARY KEY, mpn_key TEXT, attr_key TEXT NOT NULL, {', '.join(COLS)});
CREATE UNIQUE INDEX IF NOT EXISTS ix_mpn ON products(mpn_key) WHERE mpn_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_attr ON products(attr_key);
CREATE TABLE IF NOT EXISTS prices(
  product_id INTEGER NOT NULL REFERENCES products(id), source TEXT NOT NULL, bundle INTEGER NOT NULL,
  date TEXT NOT NULL, price INTEGER NOT NULL, url TEXT, was INTEGER,
  PRIMARY KEY(product_id, source, bundle, date)) WITHOUT ROWID;
CREATE INDEX IF NOT EXISTS ix_date ON prices(source, date);
CREATE TABLE IF NOT EXISTS runs(
  source TEXT, date TEXT, at TEXT, ok INTEGER, items INTEGER, message TEXT, PRIMARY KEY(source, date));
"""


def connect(path=None):
    path = Path(path or PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    for table, cols in (("products", COLS), ("prices", ["was"])):  # 舊資料庫補上後來新增的欄位
        have = {r["name"] for r in con.execute(f"PRAGMA table_info({table})")}
        for c in cols:
            if c not in have:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {c}")
    con.execute("UPDATE products SET kind='ram' WHERE kind IS NULL")  # 只有記憶體時期的紀錄沒有類別
    con.commit()
    return con


def run_name(source, kind):
    """每個來源的每個類別分開記錄成敗，一類解析失敗才不會讓其他類別看起來下架。"""
    return source if kind == "ram" else f"{source}/{kind}"


def resolve(con, s, refresh=False):
    """找出規格對應的產品；商店改寫品名或漏寫型號時仍歸到同一產品。

    refresh：CPU 與套裝機以這次的規格為準，否則只補空白欄位。"""
    s = {**dict.fromkeys(COLS), "kind": "ram", **s}
    key = s.get("mpn_key") or norm_mpn(s["mpn"])
    row = None
    if key:
        row = con.execute("SELECT * FROM products WHERE mpn_key=?", (key,)).fetchone()
    # 沒有 CL 的標題資訊不足，只能和同樣寫法的標題配對（CL=None 已在 attr_key 裡）
    if not row:
        same = con.execute("SELECT * FROM products WHERE attr_key=?", (s["attr_key"],)).fetchall()
        if key:  # 有新型號：只能認領尚未有型號的產品
            same = [r for r in same if r["mpn_key"] is None]
        if len(same) == 1:
            row = same[0]
        elif not key:
            row = next((r for r in same if r["mpn_key"] is None), None)
    if not row:
        cur = con.execute(
            f"INSERT INTO products(mpn_key, attr_key, {','.join(COLS)}) VALUES({','.join('?' * (len(COLS) + 2))})",
            [key, s["attr_key"]] + [s[c] for c in COLS])
        return cur.lastrowid
    fill = {c: s[c] for c in COLS if c not in ("name", "rgb") and s[c] is not None and s[c] != row[c]
            and (row[c] is None or refresh and s["kind"] != "ram")}
    if key and not row["mpn_key"]:
        fill["mpn_key"] = key
    if fill:
        con.execute(f"UPDATE products SET {','.join(k + '=?' for k in fill)} WHERE id=?", [*fill.values(), row["id"]])
    return row["id"]


def save(con, source, date, items, at, kind="ram"):
    """items: (spec, price, bundle, url, was)。同一天重跑會覆蓋該來源當日同類別的資料。"""
    run = run_name(source, kind)
    newest = not con.execute("SELECT 1 FROM runs WHERE source=? AND ok=1 AND date>?", (run, date)).fetchone()
    main = source == "coolpc" and newest  # 品名、規格與贈品以原價屋最新寫法為準
    best, names = {}, {}
    for spec, price, bundle, url, *was in items:
        k = (resolve(con, spec, main), int(bundle))
        names[k[0]] = (spec["name"], spec.get("note"))
        if k not in best or price < best[k][0]:
            best[k] = (price, url, was[0] if was else None)
    con.execute("DELETE FROM prices WHERE source=? AND date=? AND product_id IN "
                "(SELECT id FROM products WHERE kind=?)", (source, date, kind))
    con.executemany("INSERT INTO prices(product_id,source,bundle,date,price,url,was) VALUES(?,?,?,?,?,?,?)",
                    [(pid, source, b, date, *v) for (pid, b), v in best.items()])
    if main:
        con.execute("UPDATE products SET note=NULL WHERE kind=? AND note IS NOT NULL", (kind,))
        con.executemany("UPDATE products SET name=?, note=? WHERE id=?", [(n, t, i) for i, (n, t) in names.items()])
    con.execute("INSERT OR REPLACE INTO runs VALUES(?,?,?,1,?,'')", (run, date, at, len(best)))
    con.commit()
    return len(best)
