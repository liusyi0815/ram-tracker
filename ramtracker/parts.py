"""把 CPU 與套裝機的商品標題解析成結構化規格。純函式，不碰網路與資料庫。"""
import html
import re

SOCKETS = [("AM5", r"AM5"), ("AM4", r"AM4"), ("LGA1851", r"1851|Ultra\s*200"), ("LGA1700", r"1700"),
           ("sTR5", r"TRX50|WRX90|sTR5")]
# 「高階」的定義：各家的 7、9 級與 Threadripper
HIGH = {"Ryzen 7", "Ryzen 9", "Threadripper", "Core i7", "Core i9", "Core Ultra 7", "Core Ultra 9"}
PC_BRANDS = ("酷！PC", "華碩", "技嘉", "微星", "威剛", "華擎", "宏碁", "聯想")
RAM_SIZES = {4, 8, 12, 16, 24, 32, 48, 64, 96, 128, 192, 256}


def cpu_model(text):
    """回傳 (品牌, 系列, 型號全名)；認不出來時回傳 None。"""
    m = re.search(r"(?:Threadripper|\bTR)\s*(PRO)?\s*(\d{4}W?X)(?![A-Z0-9])", text, re.I)
    if m:
        return "AMD", "Threadripper", f"Threadripper {'PRO ' if m[1] else ''}{m[2].upper()}"
    m = re.search(r"(?<![A-Z0-9])(?:Ryzen\s*|R)([3579])[\s/-]*(\d{4}(?:X3D2|X3D?|XD|XT|GT|GE|[XFG])?)(?![A-Z0-9])", text, re.I)
    if m:
        # 店家偶爾把 9850X3D 寫成 9850X3 或 9850XD
        return "AMD", f"Ryzen {m[1]}", f"Ryzen {m[1]} " + re.sub(r"X3$|XD$", "X3D", m[2].upper())
    m = re.search(r"(?<![A-Z0-9])(?:Ultra\s*|U)([3579])[\s/-]*(?:processor\s*)?(\d{3}(?:KF|KS|[KFT])?)(?![A-Z0-9])(\s*Plus)?", text, re.I)
    if m:
        return "Intel", f"Core Ultra {m[1]}", f"Core Ultra {m[1]} {m[2].upper()}{' Plus' if m[3] else ''}"
    m = re.search(r"(?<![A-Z0-9])i([3579])[\s/-]*(\d{4,5}(?:KF|KS|[KFT])?)(?![A-Z0-9])", text, re.I)
    if m:
        return "Intel", f"Core i{m[1]}", f"Core i{m[1]}-{m[2].upper()}"
    return None


def _socket(model):
    """標題沒寫腳位時，由型號世代推得。"""
    for pat, socket in ((r"^Threadripper", "sTR5"), (r"^Ryzen \d [789]\d{3}", "AM5"), (r"^Ryzen \d [2345]\d{3}", "AM4"),
                        (r"^Core Ultra \d 2\d\d", "LGA1851"), (r"^Core i\d-1[234]\d{3}", "LGA1700")):
        if re.match(pat, model):
            return socket
    return None


def parse_cpu(raw, group=""):
    """不是單顆 CPU（例如搭主機板的套餐）時回傳 None。"""
    t = html.unescape(raw)
    found = cpu_model(t)
    cores = re.search(r"(\d+|[四六八])\s*核", t)
    if not found or not cores or re.search(r"主機板|主板|顯示卡|限搭|須搭|搭購|限定板|=>|神罰|超值組|[+＋]\s*(?!\d)", t):
        return None
    brand, series, model = found
    variant = "MPK" if re.search(r"MPK", t, re.I) else "散裝" if re.search(r"散裝|tray", t, re.I) else "盒裝"
    n = {"四": 4, "六": 6, "八": 8}.get(cores[1]) or int(cores[1])
    threads = re.search(r"(\d+)\s*緒", t)
    clock = re.search(r"([\d.]+)\s*G(?:Hz)?\s*\(\s*↑\s*([\d.]+)", t, re.I)
    cache = re.search(r"(?<![\d.])(\d+(?:\.\d+)?)\s*M(?=\s*(?:/|,|【|~|$|\s))", t)
    tdp = re.search(r"(?<!\d)(\d{2,3})\s*W(?![A-Z0-9])", t, re.I)
    if re.search(r"無內顯", t) or re.search(r"\d(?:F|KF)$", model):
        igpu = 0
    else:
        igpu = 1 if re.search(r"內顯|UHD\s*\d|Xe-core", t) else None
    key = f"{model}|{variant}"
    return {
        "kind": "cpu", "name": f"{brand} {model}（{variant}）", "brand": brand, "series": series, "mpn": model,
        "mpn_key": "CPU" + re.sub(r"[^A-Z0-9]", "", model.upper()) + {"MPK": "MPK", "散裝": "TRAY", "盒裝": "BOX"}[variant],
        "attr_key": "cpu|" + key, "variant": variant, "high": int(series in HIGH), "cores": n,
        "threads": int(threads[1]) if threads else None,
        "base": float(clock[1]) if clock else None, "boost": float(clock[2]) if clock else None,
        "cache": float(cache[1]) if cache else None, "tdp": int(tdp[1]) if tdp else None, "igpu": igpu,
        "socket": next((s for s, pat in SOCKETS if re.search(pat, f"{group} {t}", re.I)), None) or _socket(model),
        "note": "原價屋標示為「任搭價」，需搭配其他商品購買" if "任搭價" in t else None,
    }


def parse_gpu(text):
    m = re.search(r"(?<![A-Z0-9])(?:(PRO)\s*R(\d{4})|(RTX|GTX|RX)\s*(\d{3,4})\s*((?:TI|SUPER|XTX|XT|GRE|\s)*))(?![A-Z])", text, re.I)
    if not m:
        return None, None
    if m[1]:
        return f"Radeon AI PRO R{m[2]}", None
    tail = " ".join(w.capitalize() if w.lower() in ("ti", "super") else w.upper()
                    for w in re.findall(r"TI|SUPER|XTX|XT|GRE", m[5], re.I))
    vram = re.match(r"\s*(\d{1,2})\s*GB?(?![A-Z0-9])", text[m.end():], re.I)
    return f"{m[3].upper()} {m[4]} {tail}".strip(), int(vram[1]) if vram else None


def parse_pc(raw, group=""):
    """不是整台主機（例如加購的鍵盤滑鼠）時回傳 None。"""
    t = re.sub(r"\s+", " ", html.unescape(raw)).strip()
    t = re.sub(r"~[^~]*~|加贈.*$", "", t).strip()
    live = "直播VIP" in t
    t = re.sub(r"^\[[^\]]*\]\s*", "", t)
    tag = re.search(r"【([^】]+)】", t)
    if not tag:
        return None
    body = t[:tag.start()] + " " + t[tag.end():]
    found = cpu_model(body)
    if not found:
        return None
    capacity = gen = ssd = psu = board = gpu = vram = None
    extra = []
    first = True
    for part in (p.strip() for p in re.split(r"/", re.sub(r"(R[3579])/(?=\d{4})", r"\1 ", body))):
        g, v = parse_gpu(part)
        ram = re.match(r"(\d{1,3})\s*GB?(?:\s*(?:DDR|D)\s*([345]))?(?:\s*(?:記憶體|RAM))?$", part, re.I)
        disk = re.match(r"(?:(\d)\s*TB?|(\d{3,4})\s*GB?)(?:\s*(?:SSD|M\.2|PCI-?E).*)?$", part, re.I)
        if first:
            first = False
            c = re.search(r"黑|白", re.sub(r"黑豹", "", part))
            extra += [c[0]] if c else []
        elif g:
            gpu, vram = gpu or g, vram or v
        elif ram and int(ram[1]) in RAM_SIZES and capacity is None:
            capacity, gen = int(ram[1]), int(ram[2]) if ram[2] else None
        elif disk and ssd is None:
            ssd = int(disk[1]) * 1000 if disk[1] else int(disk[2])
        elif re.match(r"\d{3,4}\s*W", part, re.I):
            psu = int(re.match(r"\d+", part)[0])
        elif re.match(r"(?:[ABHXZ]\d{3}|TRX50|WRX90)", part, re.I):
            board = part
        elif part and part != "原廠機殼":
            extra.append(part)
    if not capacity or not ssd:
        return None
    brand = next((b for b in PC_BRANDS if t.startswith(b)), "其他")
    win = bool(re.search(r"含\s*Win", tag[1], re.I))
    series = re.sub(r"\s*含\s*Win\s*\d*", "", tag[1], flags=re.I).strip()
    pc = {
        "kind": "pc", "name": re.sub(r"\s*/\s*", " / ", re.sub(r"(R[3579])/(?=\d{4})", r"\1 ", t)), "brand": brand, "series": series, "cpu": found[2],
        "board": board, "capacity": capacity, "gen": gen, "ssd": ssd, "gpu": gpu, "vram": vram, "psu": psu,
        "extra": "、".join(extra) or None, "win": int(win or "預載最新 Windows" in group), "live": int(live),
    }
    # 同名主機換了主要零件就是不同產品；電供與世代的寫法常變，不列入
    pc["attr_key"] = "pc|" + "|".join(str(x) for x in (
        brand, series, found[2], (board or "")[:4].upper(), capacity, ssd, gpu, vram, "win" if win else "-", pc["extra"]))
    return pc


def attach_notes(rows, notes):
    """把「購買【某主機】加碼贈…」「凡購買 250K Plus…」這類公告掛到對應的產品。rows: (spec, group)。"""
    for text in notes:
        if not re.search(r"贈|送|抽|兌換|索取", text):
            continue
        named = re.findall(r"【([^】]+)】", text)
        m = re.search(r"購買\s*([^\s【】，,]+?)(?:任一)?專案機", text)
        terms = named or ([m[1]] if m else [])
        for spec, group in rows:
            if spec["kind"] == "cpu":
                hit = re.search(r"購買", text) and re.search(
                    r"(?<![A-Z0-9])" + re.escape(re.split(r"[ -](?=\d)", spec["mpn"])[-1]) + r"(?![A-Z0-9])(?!\s*Plus)", text, re.I)
            else:
                hit = any(w == spec["series"] or spec["series"].startswith(w + "-") or (not named and w in group) for w in terms)
            if hit and text not in (spec.get("note") or ""):
                spec["note"] = "；".join(filter(None, (spec.get("note"), text)))
