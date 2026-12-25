// 每個類別的篩選、欄位、規格與說明。新增類別時，在這裡加一段並放進 MENU 即可。
import { money } from "./chart.js";
export const SHOP = { coolpc: "原價屋", pchome: "PChome 24h", "coolpc-bundle": "原價屋（組裝價）" };
export const kit = p => p.sticks > 1 ? `${p.capacity}GB（${p.size}G×${p.sticks}）` : `${p.capacity}GB`;
const uniq = (list, key) => [...new Set(list.map(p => p[key]))].filter(v => v != null).sort((a, b) => typeof a === "number" ? a - b : a.localeCompare(b, "zh-Hant", { numeric: true }));
const is = key => (p, v) => p[key] == v;
// 一般的下拉篩選：列出這個欄位出現過的所有值
const pick = (key, label, all, text = v => v, reverse) => ({ key, label, test: is(key), options: list => { const v = uniq(list, key); return [["", all], ...(reverse ? v.reverse() : v).map(x => [x, text(x)])] } });
const yes = v => v ? "支援" : "未標示";
const disk = v => v >= 1000 ? v / 1000 + "TB" : v + "GB";
const gpuName = p => p.gpu ? p.gpu + (p.vram ? ` ${p.vram}GB` : "") : "無獨立顯卡";
const FORMS = { UDIMM: "桌上型 UDIMM", "SO-DIMM": "筆電 SO-DIMM", RDIMM: "伺服器 RDIMM（ECC）", "ECC UDIMM": "ECC UDIMM" };
const BUDGET = [["", "不限預算"], ["0-30000", "3 萬以下"], ["30000-50000", "3–5 萬"], ["50000-80000", "5–8 萬"], ["80000-", "8 萬以上"]];

const ram = {
  name: "記憶體", title: "主流記憶體行情", intro: "同規格產品在原價屋的零售價中位數，不含組裝優惠價。",
  sort: "per_gb", defaults: { gen: "5" }, hint: "搜尋品牌、系列或型號", search: p => `${p.name} ${p.brand} ${p.series} ${p.mpn}`,
  brief: p => `DDR${p.gen}-${p.speed} · ${kit(p)} · ${p.form}`,
  filters: [pick("gen", "世代", "所有世代", v => "DDR" + v, true),
    { key: "form", label: "類型", test: is("form"), options: () => [["", "所有類型"], ["UDIMM", "桌上型"], ["SO-DIMM", "筆電"], ["ECC UDIMM", "ECC UDIMM"], ["RDIMM", "伺服器 RDIMM"]] },
    pick("capacity", "總容量", "所有容量", v => v + "GB"),
    { key: "speed", label: "最低速度", test: (p, v) => p.speed >= v, options: list => [["", "不限速度"], ...uniq(list, "speed").filter(v => v >= 3200).map(v => [v, v + " 以上"])] },
    pick("brand", "品牌", "所有品牌")],
  cols: [["per_gb", "每 GB", money], ["speed", "速度 MT/s"], ["cl", "CL"], ["latency", "延遲 ns"]],
  spec: [["品牌", p => p.brand], ["系列", p => p.series], ["型號", p => p.mpn], ["世代", p => "DDR" + p.gen], ["類型", p => FORMS[p.form] || p.form], ["容量", kit], ["速度", p => p.speed + " MT/s"],
    ["CL 時序", p => p.cl && "CL" + p.cl], ["主要時序", p => p.timings && p.timings + "（由型號推得）"], ["Intel XMP", p => yes(p.xmp)], ["AMD EXPO", p => yes(p.expo)], ["RGB 燈光", p => p.rgb ? "有" : "無"],
    ["顏色", p => p.color], ["矮版散熱片", p => p.low_profile ? "是" : null], ["顆粒", p => p.die], ["Rank", p => p.rank]],
  compare: [["每 GB", p => p.per_gb && money(p.per_gb)], ["單通道頻寬", p => p.bandwidth + " GB/s"], ["首字延遲", p => p.latency && p.latency + " ns"]],
  peer: (x, p) => x.gen === p.gen && x.form === p.form, peerName: p => `DDR${p.gen} ${p.form}`,
  metersTitle: "理論性能", meters: [{ key: "bandwidth", label: "單通道頻寬", unit: "GB/s" }, { key: "latency", label: "首字延遲", unit: "ns", low: true, missing: "商店沒有標示 CL 值，無法計算" }],
  metersNote: p => `由速度與 CL 換算，不是實測跑分。雙通道頻寬約 ${(p.bandwidth * 2).toFixed(1)} GB/s。`,
  alternative: (x, p) => x.capacity === p.capacity && x.sticks === p.sticks && x.speed >= p.speed, altTitle: () => "同容量、速度不低於它的產品", altInfo: x => `${x.speed} / CL${x.cl ?? "?"}`,
  guide: ({ h, T, li }) => [h("h1", {}, "看懂記憶體規格"), h("p", { class: "sub" }, "選購前先確認世代與類型，插槽不同就裝不上去。"),
    h("h2", {}, "各世代差異"), T(["", "DDR3", "DDR4", "DDR5"], [["標準電壓", "1.5V（DDR3L 1.35V）", "1.2V", "1.1V"], ["常見速度", "1333–1866 MT/s", "2133–3600 MT/s", "4800–8000 MT/s"], ["桌上型針腳", "240", "288（缺口與 DDR5 不同）", "288"], ["筆電針腳", "204", "260", "262"], ["單通道頻寬", "12.8 GB/s（1600）", "25.6 GB/s（3200）", "48 GB/s（6000）"], ["每條子通道", "1 × 64-bit", "1 × 64-bit", "2 × 32-bit"]]),
    h("p", { class: "mute" }, "三代互不相容。超頻套組的電壓通常高於標準值。"),
    h("h2", {}, "規格名詞"), li([["速度（MT/s）", "每秒傳輸次數，越高頻寬越大。店家常寫成 MHz，指的是同一個數字。"], ["CL", "讀取指令發出後要等幾個時脈週期。只看 CL 不準，必須連同速度換算成奈秒。"], ["首字延遲", "CL × 2000 ÷ 速度。DDR5-6000 CL30 和 DDR4-3200 CL16 都是 10 ns。"], ["XMP / EXPO", "Intel 與 AMD 的超頻設定檔。要在 BIOS 開啟，才會跑到標示速度。"], ["DDR5 on-die ECC", "只修正顆粒內部的錯誤，和伺服器用的完整 ECC 記憶體不同。"], ["RDIMM", "伺服器與工作站專用，一般主機板不能用。"]]),
    h("h2", {}, "怎麼選"), li([["優先組雙通道", "兩條 16GB 的頻寬是單條 32GB 的兩倍，內顯與遊戲差異明顯。"], ["AMD AM5 平台", "DDR5-6000 CL30 是常見的甜蜜點，再往上不一定更快。"], ["DDR5 插四條", "多數平台會降速，想要大容量時優先買兩條大容量。"], ["散熱器空間", "塔型空冷可能擋到高散熱片，可選標示「矮」的款式。"], ["筆電", "先確認有沒有插槽，不少輕薄機種的記憶體是焊死的。"]]),
    h("h2", {}, "資料怎麼來"), h("p", {}, "規格取自商店標題與產品型號。標題沒寫的欄位會顯示「未標示」或不顯示，下單前請以原廠規格為準。頻寬與延遲都是換算出來的理論值。")],
};

const cpu = {
  name: "CPU", title: "高階 CPU 行情", intro: "原價屋的零售價。標示「任搭價」的要搭配其他商品購買，產品頁會註明。",
  focus: p => p.high,
  sort: "price", defaults: { tier: "high" }, hint: "搜尋型號，例如 9800X3D", search: p => `${p.name} ${p.socket}`,
  brief: p => [p.cores && `${p.cores} 核${p.threads ? ` ${p.threads} 緒` : ""}`, p.boost && `最高 ${p.boost} GHz`, p.socket].filter(Boolean).join(" · "),
  filters: [{ key: "tier", label: "級別", test: (p, v) => v !== "high" || p.high, options: () => [["high", "只看高階"], ["", "所有級別"]] },
    pick("brand", "品牌", "所有品牌"), pick("series", "系列", "所有系列"), pick("socket", "腳位", "所有腳位"),
    { key: "cores", label: "最少核心數", test: (p, v) => p.cores >= v, options: () => [["", "不限核心"], ...[8, 12, 16, 24, 32].map(v => [v, v + " 核以上"])] },
    { key: "x3d", label: "3D 快取", test: p => /X3D/.test(p.mpn), options: () => [["", "不限快取"], ["1", "只看 X3D"]] },
    pick("variant", "包裝", "所有包裝")],
  cols: [["cores", "核心"], ["threads", "執行緒"], ["boost", "最高 GHz"], ["per_core", "每核心", money]],
  spec: [["品牌", p => p.brand], ["系列", p => p.series], ["型號", p => p.mpn], ["包裝", p => ({ 盒裝: "盒裝", MPK: "MPK（散裝附風扇）", 散裝: "散裝，不含風扇" })[p.variant]], ["腳位", p => p.socket],
    ["核心 / 執行緒", p => p.cores && p.cores + (p.threads ? " / " + p.threads : " 核")], ["基礎時脈", p => p.base && p.base + " GHz"], ["最高時脈", p => p.boost && p.boost + " GHz"],
    ["快取", p => p.cache && p.cache + " MB（店家標示）"], ["功耗", p => p.tdp && p.tdp + " W"], ["內建顯示", p => p.igpu == null ? null : p.igpu ? "有" : "無，需另購顯示卡"]],
  compare: [["每核心價格", p => p.per_core && money(p.per_core)]],
  peer: (x, p) => x.high === p.high, peerName: p => p.high ? "高階 CPU" : "中階與入門 CPU",
  metersTitle: "規格比較", meters: [{ key: "cores", label: "核心數", unit: "核" }, { key: "boost", label: "最高時脈", unit: "GHz" }, { key: "per_core", label: "每核心價格", low: true, format: money, missing: "目前沒有販售" }],
  metersNote: () => "只比較規格，不是實測跑分。遊戲表現和核心數沒有絕對關係，X3D 的大快取通常更有幫助。",
  alternative: (x, p) => x.socket === p.socket, altTitle: p => `其他 ${p.socket || "同腳位"} 高階選擇`, altInfo: x => `${x.cores} 核${x.boost ? ` / ${x.boost} GHz` : ""}`,
  guide: ({ h, T, li }) => [h("h1", {}, "看懂 CPU 規格"), h("p", { class: "sub" }, "先決定腳位，因為它決定主機板和記憶體能不能共用。"),
    h("h2", {}, "常見腳位"), T(["腳位", "處理器", "記憶體"], [["AM5", "Ryzen 7000 / 8000 / 9000", "DDR5"], ["AM4", "Ryzen 5000 以前", "DDR4"], ["LGA1851", "Core Ultra 200S", "DDR5"], ["LGA1700", "Core 12 / 13 / 14 代", "DDR4 或 DDR5，看主機板"], ["sTR5", "Threadripper 7000 / 9000", "DDR5 RDIMM"]]),
    h("h2", {}, "型號字尾"), li([["X3D", "AMD 加大 L3 快取的版本，遊戲表現突出。"], ["X", "AMD 時脈較高的版本。"], ["G", "AMD 內顯較強的版本，適合不裝顯示卡。"], ["K", "Intel 可超頻，盒裝不附風扇。"], ["F", "沒有內建顯示，一定要裝顯示卡。"], ["MPK", "散裝但附原廠風扇，通常比盒裝便宜。"]]),
    h("h2", {}, "怎麼選"), li([["以遊戲為主", "優先看 X3D，把省下的核心預算放到顯示卡。"], ["剪輯、算圖、編譯", "核心數越多越有幫助，可看 Ryzen 9 或 Core Ultra 7、9。"], ["散熱", "120W 以上建議用雙塔空冷或水冷。"], ["保固", "盒裝、散裝的保固條件可能不同，下單前先問店家。"]]),
    h("h2", {}, "這裡的「高階」"), h("p", {}, "Ryzen 7、Ryzen 9、Threadripper、Core i7、i9 與 Core Ultra 7、9。其他型號也有紀錄，在產品列表把級別改成「所有級別」就看得到。"),
    h("p", {}, "規格取自商店標題，沒寫的欄位不顯示。必須搭主機板才有的專案價不列入，避免和單買價混在一起。")],
};

const pc = {
  name: "套裝機", title: "原價屋套裝機行情", intro: "搭載同款顯示卡的套裝機價格中位數。機種會輪替，處理器和容量也不同，請當成大致行情。",
  sort: "price", defaults: {}, hint: "搜尋機種、處理器或顯示卡", search: p => `${p.name} ${p.cpu} ${p.gpu} ${(p.gpu || "").replaceAll(" ", "")}`,
  brief: p => [p.cpu, gpuName(p), p.capacity + "GB", disk(p.ssd)].join(" · "),
  filters: [{ key: "budget", label: "預算", test: (p, v) => { const [lo, hi] = v.split("-"), x = p.price ?? p.last_price; return x >= +lo && (!hi || x < +hi) }, options: () => BUDGET },
    { key: "gpu", label: "顯示卡", test: (p, v) => (p.gpu || "none") === v, options: list => [["", "所有顯示卡"], ["none", "無獨立顯卡"], ...uniq(list, "gpu").map(v => [v, v])] },
    pick("cpu", "處理器", "所有處理器"), pick("capacity", "記憶體", "所有記憶體", v => v + "GB"), pick("ssd", "硬碟", "所有硬碟", disk), pick("brand", "品牌", "所有品牌"),
    { key: "win", label: "Windows", test: is("win"), options: () => [["", "系統不限"], ["1", "標示含 Windows"]] }],
  cols: [["gpu", "顯示卡", (v, p) => gpuName(p)], ["cpu", "處理器"], ["capacity", "記憶體", v => v + "GB"], ["ssd", "硬碟", disk]],
  spec: [["品牌", p => p.brand], ["機種", p => p.series], ["處理器", p => p.cpu], ["顯示卡", gpuName], ["主機板", p => p.board], ["記憶體", p => `${p.capacity}GB${p.gen ? " DDR" + p.gen : ""}`], ["SSD", p => disk(p.ssd)],
    ["電源供應器", p => p.psu && p.psu + " W"], ["其他", p => p.extra], ["Windows", p => p.win ? "標示已預載或包含" : "未標示"], ["直播VIP 專案", p => p.live ? "是，購買條件請洽店家" : null]],
  compare: [],
  peer: (x, p) => (x.gpu || "") === (p.gpu || ""), peerName: p => p.gpu ? "搭 " + p.gpu : "無獨立顯卡",
  metersTitle: "和同顯示卡的套裝機比", meters: [{ key: "price", label: "價格", low: true, format: money, missing: "目前沒有販售" }, { key: "capacity", label: "記憶體", unit: "GB" }],
  metersNote: () => "只看標題列出的規格，沒有計入機殼、散熱、保固和贈品的差異。",
  alternative: () => true, altTitle: p => p.gpu ? `其他搭 ${p.gpu} 的套裝機` : "其他無獨立顯卡的套裝機", altInfo: x => `${x.cpu} / ${x.capacity}GB / ${disk(x.ssd)}`,
  guide: ({ h, T, li }) => [h("h1", {}, "怎麼看套裝機"), h("p", { class: "sub" }, "先看顯示卡，再看處理器，最後比記憶體和硬碟。"),
    h("h2", {}, "比價步驟"), li([["同顯示卡互比", "顯示卡通常占整台價格最多，產品頁會列出搭同一張卡的其他機種。"], ["注意顯示卡記憶體", "RTX 5060 Ti 有 8GB 和 16GB 兩種，價差不小。標題沒寫的請向店家確認。"], ["記憶體容量", "玩遊戲 16GB 是低標，多工或剪輯建議 32GB。"], ["含不含 Windows", "有的機種預載，有的要另購，比價前先看規格表的 Windows 欄。"], ["贈品", "把螢幕或鍵鼠的價值算進去，再決定哪台划算。"]]),
    h("h2", {}, "優惠怎麼判讀"), li([["降價", "原價屋標示「原價↘特價」時，會顯示原價和省下的金額。"], ["有贈品", "公告有寫明機種的加碼贈品、登錄抽獎或送遊戲活動。"], ["歷史低價", "目前價格等於這款產品開始有紀錄以來的最低價。"]]),
    h("h2", {}, "資料怎麼來"), h("p", {}, "每天讀取原價屋「酷！PC 套裝產線」區。同名主機換了處理器、顯示卡、主機板、記憶體或硬碟，就視為不同產品，所以新機種的趨勢圖會比較短。加購的鍵盤滑鼠和福袋不列入。")],
};

export const KINDS = { ram, cpu, pc };

const common = k => ["看行情", [["價格總覽", k], ["所有" + KINDS[k].name, k + "/products"], ["比較", k + "/compare"], ["規格指南", k + "/guide"]]];
const to = (k, q) => `${k}/products?${new URLSearchParams(q)}`;
export const MENU = [
  ["ram", "記憶體", [common("ram"),
    ["桌上型", [["DDR5 全部", to("ram", { gen: 5, form: "UDIMM" })], ["DDR5 32GB", to("ram", { gen: 5, form: "UDIMM", capacity: 32 })], ["DDR5 64GB", to("ram", { gen: 5, form: "UDIMM", capacity: 64 })], ["DDR4 全部", to("ram", { gen: 4, form: "UDIMM" })]]],
    ["筆電與伺服器", [["筆電 DDR5", to("ram", { gen: 5, form: "SO-DIMM" })], ["筆電 DDR4", to("ram", { gen: 4, form: "SO-DIMM" })], ["伺服器 RDIMM", to("ram", { gen: "", form: "RDIMM" })]]],
    ["熱門品牌", ["金士頓 Kingston", "芝奇 G.SKILL", "威剛 ADATA", "美光 Crucial", "十銓 TEAM"].map(b => [b, to("ram", { gen: "", brand: b })])]]],
  ["cpu", "高階 CPU", [common("cpu"),
    ["AMD", [["Ryzen 9", to("cpu", { series: "Ryzen 9" })], ["Ryzen 7", to("cpu", { series: "Ryzen 7" })], ["X3D 大快取", to("cpu", { x3d: 1 })], ["Threadripper", to("cpu", { series: "Threadripper" })]]],
    ["Intel", [["Core Ultra 9", to("cpu", { series: "Core Ultra 9", stock: "" })], ["Core Ultra 7", to("cpu", { series: "Core Ultra 7" })], ["Core i9", to("cpu", { series: "Core i9", stock: "" })], ["Core i7", to("cpu", { series: "Core i7" })]]],
    ["依腳位", ["AM5", "AM4", "LGA1851", "LGA1700"].map(s => [s, to("cpu", { socket: s })])]]],
  ["pc", "套裝機", [common("pc"),
    ["依預算", BUDGET.slice(1).map(([v, t]) => [t, to("pc", { budget: v })])],
    ["NVIDIA 顯示卡", ["RTX 5060", "RTX 5060 Ti", "RTX 5070", "RTX 5070 Ti", "RTX 5080"].map(g => [g, to("pc", { gpu: g })])],
    ["其他選擇", [["RX 9060 XT", to("pc", { gpu: "RX 9060 XT" })], ["RX 9070", to("pc", { gpu: "RX 9070" })], ["無獨立顯卡", to("pc", { gpu: "none" })], ["9800X3D 機種", to("pc", { cpu: "Ryzen 7 9800X3D" })], ["7800X3D 機種", to("pc", { cpu: "Ryzen 7 7800X3D" })]]]]],
  ["deals", "優惠", [["目前優惠", [["全部優惠", "deals"], ["目前降價", "deals/cut"], ["買就送、抽獎", "deals/gift"], ["歷史低價", "deals/low"]]]]],
];
