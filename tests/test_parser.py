import json
import tempfile
import unittest
from pathlib import Path

from ramtracker import db, server, store
from ramtracker.export import export
from ramtracker.parser import parse, parse_coolpc
from ramtracker.server import change, perf


class ParserTest(unittest.TestCase):
    def check(self, title, group="", **want):
        s = parse(title, group)
        self.assertIsNotNone(s, title)
        self.assertEqual({k: s[k] for k in want}, want, title)

    def test_titles(self):
        self.check("威剛 32G(雙通16G*2)D5-6000/CL30 LancerBlade矮RGB黑｛AX5U6000C3016G-DTLABRBK｝", gen=5, sticks=2, size=16,
                   speed=6000, cl=30, series="Lancer Blade", rgb=True, color="黑", low_profile=True, mpn="AX5U6000C3016G-DTLABRBK")
        self.check("芝奇 焰鋒戟RGB(雙通16GB*2) D5-6000 C30黑(F5-6000J3038F16GX2-TZ5NR)EXPO", capacity=32, cl=30, expo=True, timings="30-38-38")
        self.check("｛UMAX 16GB DDR4-3200｝(1024*8)CL22", sticks=1, size=16, speed=3200, cl=22, gen=4)
        self.check("｛UMAX NB 8GB DDR3L-1600｝低電壓(512*8)", "筆記型記憶體 DDR3", gen=3, form="SO-DIMM", size=8)
        self.check("金士頓64G 5600MT/s D5 ECC Reg CL46 DIMM 2R*4 Micron H｛KSM56R46BD4/64MH｝", form="RDIMM", size=64, die="Micron H-die", rank="2Rx4")
        self.check("CORSAIR 海盜船 VENGEANCE DDR5 6000 32GB(2x 16GB) 桌上型記憶體", sticks=2, size=16, speed=6000)
        self.check("Kingston 金士頓 FURY Beast 獸獵者 DDR5 6000 64GB(32GBx2) 桌上型超頻記憶體(KF560C30BBEK2-64)", capacity=64, cl=30)

        self.check("Apacer 宇瞻 DDR5 5600 16GB 桌上型記憶體 (2048*8)", brand="宇瞻 Apacer")
        self.check("Samsung 三星 DDR5 5600 64GB ECC R-DIMM 伺服器記憶體", form="RDIMM")
        self.check("ADATA 威剛 XPG Lancer DDR5 6000 32GB (16Gx2) (AX5U6000C3016G-DTLABBK)", series="Lancer Blade")

    def test_not_memory(self):
        self.assertIsNone(parse("威剛 記憶體散熱片"))

    def test_page(self):
        page = """記憶體 RAM<SELECT name=n6><OPTION value=0>共有商品 2 樣<OPTGROUP LABEL='桌上型記憶體 DDR5 單條'>
<OPTION disabled value=1>公告, $1</OPTION><OPTION value=2>A DDR5, $3990↗$4200 ◆ ★</OPTION>
<OPTION value=3>B~組裝價~, $5499 ◆ ★ 熱賣</OPTION></SELECT>"""
        self.assertEqual([(t, p, b, w) for t, _, p, b, w in parse_coolpc(page)],
                         [("A DDR5", 4200, False, None), ("B~組裝價~", 5499, True, None)])


class StoreTest(unittest.TestCase):
    def test_same_product_across_title_styles(self):
        with tempfile.TemporaryDirectory() as d:
            con = db.connect(Path(d) / "t.db")
            a = db.resolve(con, parse("威剛 32GB(雙通16GB*2) DDR5 6000 XPG Lancer/CL30 白"))
            b = db.resolve(con, parse("威剛 32G(雙通16G*2)D5-6000/CL30 Lancer白｛AX5U6000C3016G-DCLAWH｝"))
            c = db.resolve(con, parse("威剛 32G(雙通16G*2)D5-6000/CL30 Lancer黑｛AX5U6000C3016G-DCLABK｝"))
            con.close()
        self.assertEqual(a, b)
        self.assertNotEqual(b, c)

    def test_export_matches_api(self):
        with tempfile.TemporaryDirectory() as d:
            con = db.connect(Path(d) / "t.db")
            spec = parse("威剛 32G(雙通16G*2)D5-6000/CL30 Lancer白｛AX5U6000C3016G-DCLAWH｝")
            for day, price in (("2026-01-01", 100), ("2026-01-02", 120)):
                db.save(con, "coolpc", day, [(spec, price, False, "u"), (spec, price - 10, True, "u")], day + "T00:00:00+08:00")
            out = Path(d) / "site"
            export(out, con, log=lambda *_: None)
            load = lambda n: json.loads((out / "data" / f"{n}.json").read_text(encoding="utf-8"))
            same = lambda x: json.loads(json.dumps(x))
            self.assertEqual(load("history"), same(server.api_history(con, {"ids": ["1"]})))
            self.assertEqual(load("products"), same(server.api_products(con, {})))
            self.assertEqual(load("market"), same(server.api_market(con, {})))
            self.assertIn("data-static", (out / "index.html").read_text(encoding="utf-8"))
            con.close()

    def test_store_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            a, b = db.connect(Path(d) / "a.db"), db.connect(Path(d) / "b.db")
            spec = parse("威剛 32G(雙通16G*2)D5-6000/CL30 Lancer白｛AX5U6000C3016G-DCLAWH｝")
            for day in ("2026-01-31", "2026-02-01"):
                db.save(a, "coolpc", day, [(spec, 100, False, "u")], day + "T00:00:00+08:00")
            quiet = lambda *_: None
            store.dump(Path(d) / "s", a, quiet)
            store.load(Path(d) / "s", b, quiet)
            for t in ("products", "prices", "runs"):
                q = f"SELECT * FROM {t} ORDER BY 1, 2, 3, 4"
                self.assertEqual([tuple(r) for r in a.execute(q)], [tuple(r) for r in b.execute(q)])
            with self.assertRaises(SystemExit):  # 不可覆蓋已有資料的資料庫
                store.load(Path(d) / "s", b, quiet)
            a.close(), b.close()

    def test_numbers(self):
        self.assertEqual(perf({"speed": 6000, "cl": 30}), {"bandwidth": 48.0, "latency": 10.0})
        self.assertEqual(change([("2026-01-01", 100), ("2026-01-31", 150)], 30), 50.0)
        self.assertIsNone(change([("2025-01-01", 100), ("2026-01-31", 150)], 30))


if __name__ == "__main__":
    unittest.main()
