"""把商店的商品標題解析成結構化規格。純函式，不碰網路與資料庫。"""
import html
import re

SIZES = {1, 2, 4, 8, 12, 16, 24, 32, 48, 64, 96, 128, 256, 512}
SPEEDS = {
    3: {1066, 1333, 1600, 1866, 2133, 2400},
    4: {2133, 2400, 2666, 2933, 3000, 3200, 3333, 3466, 3600, 3733, 3800, 4000,
        4133, 4266, 4400, 4600, 4800, 5000, 5066, 5333},
    5: {4000, 4800, 5200, 5600, 6000, 6200, 6400, 6600, 6800, 7000, 7200, 7400, 7600, 7800,
        8000, 8200, 8400, 8600, 8800, 9000, 9200, 9600, 10000},
}

BRANDS = [
    ("UMAX", r"UMAX"), ("威剛 ADATA", r"威剛|ADATA|XPG"), ("金士頓 Kingston", r"金士頓|Kingston"),
    ("美光 Crucial", r"美光|Micron|Crucial"), ("芝奇 G.SKILL", r"芝奇|G\.?SKILL"),
    ("海盜船 CORSAIR", r"海盜船|CORSAIR"), ("十銓 TEAM", r"十銓|T-FORCE|T-CREATE|\bTeam"),
    ("科賦 KLEVV", r"KLEVV|科賦"), ("宏碁 Acer", r"\bAcer|宏碁|Predator"), ("佰維 Biwin", r"Biwin|佰維"),
    ("Origin Code", r"Origin\s*code"), ("廣穎 SP", r"廣穎|Silicon\s*Power|^sp\b"),
    ("宇瞻 Apacer", r"宇瞻|Apacer"), ("創見 Transcend", r"創見|Transcend"),
    ("全何 V-Color", r"V-?Color|全何"), ("博帝 Patriot", r"Patriot|博帝"),
    ("威力鯨 ORCA", r"ORCA|威力鯨"), ("巨蟒 ANACOMDA", r"ANACOMDA|巨蟒"),
    ("立達 Gigastone", r"Gigastone|立達"), ("三星 Samsung", r"三星|Samsung"),
    ("海力士 SK hynix", r"^(?:SK\s*)?(?:hynix|海力士)"), ("技嘉 GIGABYTE", r"技嘉|GIGABYTE|AORUS"),
    ("Lexar", r"Lexar|雷克沙"), ("PNY", r"\bPNY\b"), ("Neo Forza", r"Neo\s*Forza|凌航"),
]

# 順序有意義：越具體的放越前面
SERIES = [
    ("Lancer Blade", r"Lancer\s*Blade|-(?:DT|S)LAB"), ("Lancer", r"Lancer"), ("GAMMIX D10", r"\bD10\b|DB10|DW10"),
    ("SPECTRIX D50", r"\bD50\b"), ("GAMMIX D35", r"\bD35"), ("SPECTRIX D45", r"\bD45"), ("CASTER", r"Caster"),
    ("FURY Beast", r"FURY\s*Beast|獸獵者"), ("FURY Renegade", r"Renegade|叛徒"), ("FURY Impact", r"FURY\s*Impact"),
    ("Crucial Pro", r"(?:Crucial|美光).{0,4}PRO\b"), ("Trident Z5 Royal Neo", r"TR5N"),
    ("Trident Z5 Royal", r"TR5|皇家戟"), ("Trident Z5 Neo", r"TZ5N|焰鋒戟"), ("Trident Z5", r"TZ5|幻鋒戟"),
    ("Ripjaws M5 Neo", r"RM5N"), ("Ripjaws M5", r"Ripjaws\s*M5|RM5"), ("Ripjaws S5", r"Ripjaws\s*S5|RS5"),
    ("Flare X5", r"Flare\s*X5|FX5"), ("Trident Z Neo", r"GTZN|[焰燄]光戟"), ("Trident Z RGB", r"GTZR|幻光戟"),
    ("Ripjaws V", r"Ripjaws\s*V|GVK"), ("Zeta R5", r"ZETA\s*R5|ZR5"), ("G5", r"-G5N?\b|\bG5\b"),
    ("Dominator Titanium", r"DOMINATOR|統治者"), ("Vengeance", r"VENGEANCE|復仇者|CM[KH]\d"),
    ("SHUGO", r"SHUGO"), ("CRAS V", r"CRAS\s*V"), ("CRAS X", r"CRAS\s*X"), ("BOLT V", r"BOLT\s*V"),
    ("URBANE V", r"URBANE"), ("FIT V", r"FIT\s*V"), ("T-Create Expert", r"T-?CREATE\s*EXPERT|引領者"),
    ("T-Create Classic", r"T-?CREATE\s*CLASSIC"), ("T-Force Delta", r"Delta|炫光"),
    ("T-Force Vulcan", r"Vulcan|火神"), ("T-Force Xtreem", r"XTREEM"), ("T-Force Dark", r"T-?Force\s*Dark|DARK\s*Z"),
    ("ELITE", r"ELITE"), ("Pallas II", r"Pallas\s*II"), ("Pallas", r"Pallas"), ("Vesta II", r"Vesta\s*II"),
    ("Vesta", r"Vesta"), ("Hermes", r"Hermes"), ("Hera", r"Hera\b"), ("Black Opal DW100", r"DW100"),
    ("Black Opal HX100", r"HX100"), ("Vortex", r"Vortex"), ("MANTA XPrism", r"XPrism"), ("MANTA XSky", r"XSky"),
    ("XFinity", r"XFinity"), ("KingSnake", r"KingSnake"), ("JetRam", r"JetRam"), ("Game Pro", r"Game\s*Pro"),
    ("NOX", r"\bNOX\b"), ("PANTHER", r"PANTHER"), ("Viper", r"Viper"),
]

MPN_RE = re.compile(
    r"(?<![A-Z0-9])(?:"
    r"F[345]-\d{4,5}[A-Z]\d[A-Z0-9]+(?:-[A-Z0-9]+)?"          # G.SKILL
    r"|A[XD][345][USERO]\d[A-Z0-9]+(?:-[A-Z0-9]+)?"             # ADATA
    r"|K(?:F|VR|SM|CP)\d[A-Z0-9]+(?:[-/][A-Z0-9]+)*"           # Kingston
    r"|CM[A-Z]\d+GX[A-Z0-9]+"                                  # CORSAIR
    r"|C[TP]\d+G\d[A-Z0-9]+"                                   # Crucial
    r"|SP\d{3}G[A-Z0-9]+|JM\d{4}[A-Z]+-\d+G[A-Z]*"             # SP / Transcend
    r")", re.I)

COLORS = [("黑", r"黑|Black"), ("白", r"白|White"), ("銀", r"銀|Silver"), ("金", r"金(?!士頓|屬)|Gold"),
          ("灰", r"灰"), ("紅", r"紅"), ("粉", r"粉")]


def _first(table, text):
    for name, pat in table:
        if re.search(pat, text, re.I):
            return name
    return None


def norm_mpn(mpn):
    return re.sub(r"[^A-Z0-9]", "", mpn.upper()) if mpn else None


def clean_title(raw):
    t = html.unescape(raw)
    t = re.sub(r"宏(?:\ufffd|[\ue000-\uf8ff])?\s*Acer", "宏碁 Acer", t)
    t = re.sub(r"▼.*$", "", t)
    t = re.sub(r"~?(?:組裝價|搭機價|限組裝)~?", "", t)
    t = re.sub(r"【[^】]*】|\[?雙參數?\]?", "", t)
    # 只包著型號的 ｛｝ 改成括號，其餘的裝飾性大括號拿掉
    t = re.sub(r"｛\s*([A-Za-z0-9/\- ]+?)\s*｝",
               lambda m: f" ({m[1]})" if MPN_RE.fullmatch(m[1].strip()) else f" {m[1]} ", t)
    t = re.sub(r"[｛｝]", " ", t)
    t = re.sub(r"\(\s+", "(", t)
    return re.sub(r"\s+", " ", t).strip(" ,/")


def _cl_from_mpn(mpn, gen):
    if not mpn:
        return None
    m = re.search(
        r"^F5-?\d{4,5}[A-Z](\d\d)|^F[34]-?\d{4}C(\d\d)|^AX\dU\d{4}(?:C|\d{1,3}G)(\d\d)"
        r"|^KF\d{3}C(\d\d)|^K(?:VR|SM)\d\d[A-Z]{1,2}(\d\d)|^C[TP]\d+G\d\dC(\d\d)"
        r"|^CM[A-Z]\d+GX\dM\d[A-Z]\d{4}[CZ](\d\d)$", mpn.upper())
    if not m:
        return None
    cl = int(next(g for g in m.groups() if g))
    return cl if _cl_ok(cl, gen) else None


def _cl_ok(cl, gen):
    return {3: (7, 14), 4: (12, 26), 5: (24, 64)}[gen][0] <= cl <= {3: (7, 14), 4: (12, 26), 5: (24, 64)}[gen][1]


def parse(raw_title, group=""):
    """回傳規格 dict；不是記憶體（或資訊不足）時回傳 None。"""
    title = clean_title(raw_title)
    ctx = f"{group} {title}"

    mm = MPN_RE.search(title)
    mpn = mm[0].upper().rstrip("-/") if mm else None
    body = title.replace(mm[0], " ") if mm else title

    g = re.search(r"DDR\s*([345])", title, re.I) or re.search(r"(?<![A-Z0-9])D([345])(?=[-\s]*\d{4}|\s)", title, re.I) \
        or re.search(r"DDR\s*([345])", group, re.I)
    if not g:
        return None
    gen = int(g[1])

    # 容量：先找「16G*2」「2x16GB」，再退回單一容量
    sticks = size = None
    for a, b in re.findall(r"(?<![A-Z0-9])(\d{1,3})\s*GB?\s*[*xX×]\s*(\d)(?!\d)", body, re.I):
        if int(a) in SIZES and 1 <= int(b) <= 8:
            size, sticks = int(a), int(b)
            break
    if not size:
        m = re.search(r"(?<!\d)([1-8])\s*[*xX×]\s*(\d{1,3})\s*GB?\b", body, re.I)
        if m and int(m[2]) in SIZES:
            size, sticks = int(m[2]), int(m[1])
    if not size:
        for a in re.findall(r"(?<![A-Z0-9])(\d{1,3})\s*GB?(?![A-Z0-9])", body, re.I):
            if int(a) in SIZES:
                size, sticks = int(a), 1
                break
        if not size:
            return None
        if sticks == 1 and re.search(r"雙通(?!道?\s*四)", ctx) and size >= 8:
            sticks, size = 2, size // 2

    speed = None
    for pat in (r"D(?:DR)?[345]L?[-\s]*(\d{4,5})(?!\d)", r"(\d{4,5})\s*(?:MT|MHz)", r"^F[345]-(\d{4,5})"):
        m = re.search(pat, mpn if pat[0] == "^" and mpn else body, re.I)
        if m and int(m[1]) in SPEEDS[gen]:
            speed = int(m[1])
            break
    if not speed:
        speed = next((int(n) for n in re.findall(r"(?<![A-Z0-9*])(\d{4,5})(?![0-9*])", body, re.I)
                      if int(n) in SPEEDS[gen]), None)
    if not speed:
        return None

    cl = None
    m = re.search(r"CL\s*(\d{1,2})(?!\d)", body, re.I) or re.search(r"(?<![A-Z0-9])C(\d\d)(?!\d)", body, re.I)
    if m and _cl_ok(int(m[1]), gen):
        cl = int(m[1])
    cl = cl or _cl_from_mpn(mpn, gen)

    if re.search(r"R-?DIMM|ECC\s*REG|\bREG\b", ctx, re.I):
        form = "RDIMM"
    elif re.search(r"\bECC\b", ctx, re.I):
        form = "ECC UDIMM"
    elif re.search(r"CAMM", ctx, re.I):
        form = "CAMM2"
    elif re.search(r"筆記型|筆電|SO-?DIMM|\bNB\b", ctx, re.I):
        form = "SO-DIMM"
    else:
        form = "UDIMM"

    spec = {
        "brand": _first(BRANDS, title) or "其他", "series": _first(SERIES, title), "mpn": mpn,
        "gen": gen, "form": form, "sticks": sticks, "size": size, "capacity": sticks * size,
        "speed": speed, "cl": cl,
        "rgb": bool(re.search(r"RGB|炫光|炫彩|幻光|TZ5RK|TR5", title, re.I)),
        "color": _first(COLORS, re.sub(r"Black\s*Opal", "", body, flags=re.I)),
        "low_profile": bool(re.search(r"矮", title)) or None,
        "heatsink": True if re.search(r"散熱", title) else None,
        "xmp": True if re.search(r"XMP|雙參|超頻", raw_title, re.I) else None,
        "expo": True if re.search(r"EXPO|雙參|FOR\s*(?:AMD|R5000)", raw_title, re.I) else None,
        "die": None, "rank": None, "timings": None,
    }
    m = re.search(r"(Hynix|Micron|Samsung)\s+([A-Z])(?![A-Za-z])", body)
    if m and form in ("RDIMM", "ECC UDIMM"):
        spec["die"] = f"{m[1]} {m[2]}-die"
    m = re.search(r"([12])R\s*[*xX]\s*([48])", body)
    if m:
        spec["rank"] = f"{m[1]}Rx{m[2]}"
    m = re.match(r"F5-?\d{4,5}[A-Z](\d\d)(\d\d)", mpn or "")
    if m:  # 芝奇 DDR5 型號直接編入 CL 與 tRCD
        spec["timings"] = f"{m[1]}-{m[2]}-{m[2]}"

    spec["name"] = title
    spec["attr_key"] = "|".join(str(x) for x in (
        spec["brand"], spec["series"], gen, form, f"{sticks}x{size}", speed, cl,
        "rgb" if spec["rgb"] else "-", spec["color"]))
    return spec


def parse_coolpc(page, heading="記憶體 RAM", notes=None):
    """解析原價屋估價頁的一個區塊，產生 (標題, 分類, 價格, 是否為組裝價, 降價前的原價)。

    notes 傳入 list 時，會把區塊裡的公告（贈品、活動）收集進去。"""
    i = page.find(heading)
    if i < 0:
        raise ValueError(f"原價屋頁面找不到「{heading}」區塊，網站可能改版了")
    block = re.search(r"<SELECT[^>]*>(.*?)</SELECT>", page[i:], re.I | re.S)
    if not block:
        raise ValueError(f"原價屋「{heading}」選單解析失敗，網站可能改版了")
    group = ""
    for line in re.split(r"(?=<OPT)", block[1], flags=re.I):
        m = re.match(r"<OPTGROUP\s+LABEL='([^']*)'", line, re.I)
        if m:
            group = m[1]
            continue
        m = re.match(r"<OPTION([^>]*)>([^<]*)", line, re.I)
        if m and notes is not None and "disabled" in m[1].lower():
            notes.append(re.sub(r"^[\s❤↪\ufe0f]+", "", html.unescape(m[2])).strip())
        if not m or "disabled" in m[1].lower() or ", $" not in m[2]:
            continue
        title, tail = m[2].rsplit(", $", 1)
        shown = re.split(r"[◆★]", tail)[0]
        prices = re.findall(r"\d+", shown)
        # 「$3990↗$4200」是 舊價→新價，取最後一個
        if prices and int(prices[-1]) >= 100:
            now, before = int(prices[-1]), int(prices[0])
            yield (title, group, now, bool(re.search(r"組裝價|搭機價|限組裝", title)),
                   before if "↘" in shown and before > now else None)
