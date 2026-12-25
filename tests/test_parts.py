import tempfile
import unittest
from pathlib import Path

from ramtracker import crawler, db, server
from ramtracker.parts import attach_notes, parse_cpu, parse_pc


class CpuTest(unittest.TestCase):
    def check(self, title, group="", **want):
        s = parse_cpu(title, group)
        self.assertIsNotNone(s, title)
        self.assertEqual({k: s[k] for k in want}, want, title)

    def test_titles(self):
        self.check("｛AMD R7 9800X3D｝代理盒裝【8核/16緒】4.7G(↑5.2G)120W /96M /帶內顯~任搭價~", "AMD AM5 9000系列", mpn="Ryzen 7 9800X3D",
                   variant="盒裝", cores=8, threads=16, base=4.7, boost=5.2, tdp=120, cache=96, igpu=1, socket="AM5", high=1)
        self.check("｛Intel Core Ultra 7 270K Plus｝【24核】3.7G(↑5.4G) /36M /帶內顯.K版無扇【代理盒裝】", "Intel Core Ultra 200S系列1851 腳位",
                   mpn="Core Ultra 7 270K Plus", cores=24, threads=None, cache=36, socket="LGA1851", high=1)
        self.check("｛Intel i5-14400F｝【10核/16緒】2.5GHz(↑4.7G) /20M /無內顯 /65W 【代理盒裝】", mpn="Core i5-14400F", igpu=0, high=0)
        self.check("｛AMD R5 5600X MPK｝代理散裝含風扇【6核/12緒】3.7G(↑4.6G)/無內顯", variant="MPK")
        self.check("｛AMD R7 7800X3D｝代理散裝無扇【8核/16緒】4.2G(↑5.0G)96M/120W/帶內顯", variant="散裝")
        self.check("｛AMD Ryzen TR PRO 9965WX｝代理盒裝【24核/48緒】4.2G(↑5.4G)350W/128M/4nm", mpn="Threadripper PRO 9965WX", series="Threadripper")

    def test_shops_agree(self):
        a = parse_cpu("｛AMD R9 9950X3D2｝代理盒裝【16核/32緒】4.3G(↑5.6G)200W /帶內顯")
        b = parse_cpu("AMD 超微 Ryzen 9-9950X3D2 Dual Edition 4.3GHz 16核心 中央處理器")
        self.assertEqual(a["mpn_key"], b["mpn_key"])

    def test_not_a_single_cpu(self):
        for t in ("【神罰】ASUS B760M-E D4+十銓 Delta 16GBx2", "【搭7800X3D省$500】技嘉 B850 GAMING X WIFI6E(須跟CPU在同一張發票開立)",
                  "[精選78X3D] AMD R7 7800X3D盒【8核/16緒】4.2G =>任搭技嘉 X870主板 6/21止", "i7-14700K 任搭一 Z700主機板 現折$450元",
                  "【A+A超值組】技嘉 RX 9070 GRE 顯示卡 + AMD Ryzen 7-9800X3D 4.7GHz 8核心 處理器"):
            self.assertIsNone(parse_cpu(t), t)


class PcTest(unittest.TestCase):
    def check(self, title, group="", **want):
        s = parse_pc(title, group)
        self.assertIsNotNone(s, title)
        self.assertEqual({k: s[k] for k in want}, want, title)

    def test_titles(self):
        self.check("酷！PC【英豪】- 黑 I5-14400/B760/16G DDR4/1TB SSD/RX5060Ti 8G/750W電供", "…【預載最新 Windows 11！】", brand="酷！PC", series="英豪",
                   cpu="Core i5-14400", board="B760", capacity=16, gen=4, ssd=1000, gpu="RX 5060 Ti", vram=8, psu=750, extra="黑", win=1)
        self.check("[直播VIP]酷！PC【大風吹】U7 270K/Z890/32G/1TB/RTX5070TI/850W電供/墨菲斯(黑)", cpu="Core Ultra 7 270K", gpu="RTX 5070 Ti", live=1, win=0)
        self.check("酷！PC【王蟲】R5/9600X/B650/16G/1TB/RTX5060TI 16G/原廠機殼/650W電供", cpu="Ryzen 5 9600X", vram=16, capacity=16, extra=None)
        self.check("華碩【AGENT-赤焰】R7 9850X3/X870/64G/2TB/RTX5080/1000W電供", cpu="Ryzen 7 9850X3D", ssd=2000, gpu="RTX 5080")
        self.check("華碩【14代-i3管理者含Win11】I3-14100 / H610 / 8G DDR4 / 512G", series="14代-i3管理者", ssd=512, gpu=None, win=1)
        self.check("技嘉【冰霜】R5 8500G / B650 / 16G DDR5 / 1TB SSD / 750W電供 加贈機械式鍵盤", psu=750)

    def test_accessory(self):
        self.assertIsNone(parse_pc("【套裝搭購優惠】羅技 G512 機械式鍵盤"))
        self.assertIsNone(parse_pc("【套裝加購1台限購1】海盜船 Vengeance 16G D4-3200 (CMK16GX4M1E3200C16)"))

    def test_different_gpu_is_different_product(self):
        a, b = (parse_pc(f"酷！PC【亞瑟】R7 7700/B650/16G/1TB SSD/{g}/650W電供") for g in ("RTX5060", "RTX5060TI 8G"))
        self.assertNotEqual(a["attr_key"], b["attr_key"])

    def test_notes(self):
        rows = [(parse_pc(f"酷！PC【{n}】R7 7700/B650/16G/1TB SSD/RTX5060/650W電供"), g) for n, g in
                (("山獸神", ""), ("亞瑟", ""), ("鬼武者-天雷劍", ""), ("布加迪", "地平線六專案酷！PC"))]
        cpu = [(parse_cpu(f"Intel Core Ultra 7 {m}【24核】3.7G(↑5.4G)"), "") for m in ("270K Plus", "270K")]
        attach_notes(rows + cpu, ["購買【山獸神】、【王蟲】任一專案機，加碼贈微星鍵盤", "購買鬼武者任一專案機，即可索取遊戲", "購買地平線六專案機完成登記，即抽手把",
                                  "近期因零組件價格上漲，套裝主機售價將隨時調漲。", "凡購買250K Plus/270K Plus即可進行遊戲兌換活動"])
        got = [bool(s.get("note")) for s, _ in rows + cpu]
        self.assertEqual(got, [True, False, True, True, True, False])


class SaveTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.con = db.connect(Path(self.dir.name) / "t.db")

    def tearDown(self):
        self.con.close()
        self.dir.cleanup()

    def save(self, day, title, price, was=None, kind="cpu"):
        spec = {"cpu": parse_cpu, "pc": parse_pc}[kind](title)
        db.save(self.con, "coolpc", day, [(spec, price, False, "u", was)], day + "T00:00:00+08:00", kind)

    def test_kinds_do_not_erase_each_other(self):
        self.save("2026-01-01", "AMD R7 7700【8核】", 7000)
        self.save("2026-01-01", "酷！PC【亞瑟】R7 7700/B650/16G/1TB/RTX5060", 30000, 32000, "pc")
        self.save("2026-01-01", "AMD R7 7700【8核】", 6900)
        got = {p["kind"]: p for p in server.api_products(self.con, {})}
        self.assertEqual((got["cpu"]["price"], got["cpu"]["per_core"], got["pc"]["price"]), (6900, 862, 30000))
        self.assertEqual(got["pc"]["offers"][0]["was"], 32000)

    def test_backfill_does_not_overwrite_current_note(self):
        self.save("2026-01-02", "AMD R7 7700【8核】~任搭價~", 7000)
        self.save("2026-01-01", "AMD R7 7700【8核】", 7000)
        self.assertIn("任搭價", self.con.execute("SELECT note FROM products").fetchone()[0])
        self.save("2026-01-03", "AMD R7 7700【8核】", 7000)
        self.assertIsNone(self.con.execute("SELECT note FROM products").fetchone()[0])

    def test_changed_page_is_rejected(self):
        with self.assertRaises(ValueError):
            crawler.coolpc_items("處理器 CPU<SELECT name=n4><OPTION value=1>AMD R7 7700【8核】, $7000</OPTION></SELECT>".encode("cp950"), "cpu")


if __name__ == "__main__":
    unittest.main()
