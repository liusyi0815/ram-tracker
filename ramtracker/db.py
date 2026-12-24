import json
import sqlite3
from pathlib import Path

from .parser import norm_mpn

DATA = Path(__file__).resolve().parent.parent / "data"
PATH = DATA / "prices.db"
COLS = ("name brand series mpn gen form sticks size capacity speed cl rgb color low_profile "
        "heatsink xmp expo die rank timings").split()

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS products(
  id INTEGER PRIMARY KEY, mpn_key TEXT, attr_key TEXT NOT NULL, {', '.join(COLS)});
CREATE UNIQUE INDEX IF NOT EXISTS ix_mpn ON products(mpn_key) WHERE mpn_key IS NOT NULL;
CREATE INDEX IF NOT EXISTS ix_attr ON products(attr_key);
CREATE TABLE IF NOT EXISTS prices(
  product_id INTEGER NOT NULL REFERENCES products(id), source TEXT NOT NULL, bundle INTEGER NOT NULL,
  date TEXT NOT NULL, price INTEGER NOT NULL, url TEXT,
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
    return con


def resolve(con, s):
    """找出規格對應的產品；商店改寫品名或漏寫型號時仍歸到同一產品。"""
    key = norm_mpn(s["mpn"])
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
    fill = {c: s[c] for c in COLS if c not in ("name", "rgb") and row[c] is None and s[c] is not None}
    if key and not row["mpn_key"]:
        fill["mpn_key"] = key
    if fill:
        con.execute(f"UPDATE products SET {','.join(k + '=?' for k in fill)} WHERE id=?", [*fill.values(), row["id"]])
    return row["id"]


def save(con, source, date, items, at):
    """items: (spec, price, bundle, url)。同一天重跑會覆蓋該來源當日資料。"""
    best, names = {}, {}
    for spec, price, bundle, url in items:
        k = (resolve(con, spec), int(bundle))
        names[k[0]] = spec["name"]
        if k not in best or price < best[k][0]:
            best[k] = (price, url)
    con.execute("DELETE FROM prices WHERE source=? AND date=?", (source, date))
    con.executemany("INSERT INTO prices VALUES(?,?,?,?,?,?)",
                    [(pid, source, b, date, p, u) for (pid, b), (p, u) in best.items()])
    if source == "coolpc":  # 品名以原價屋最新寫法為準
        con.executemany("UPDATE products SET name=? WHERE id=?", [(n, i) for i, n in names.items()])
    con.execute("INSERT OR REPLACE INTO runs VALUES(?,?,?,1,?,'')", (source, date, at, len(best)))
    con.commit()
    return len(best)
