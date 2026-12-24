import { lineChart, money } from "./chart.js";
const app = document.getElementById("app"), COLORS = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)"];
const SHOP = { coolpc: "原價屋", pchome: "PChome 24h", "coolpc-bundle": "原價屋（組裝價）" };
let products = [], byId = new Map(), wasCrawling = false, token = 0;
let picked = JSON.parse(localStorage.getItem("compare") || "[]");
const F = { q: "", gen: "5", form: "", brand: "", cap: "", speed: "", stock: "1", sort: "per_gb", dir: 1 };

// 小型 DOM 工具：字串一律變成文字節點，不經過 innerHTML
function h(tag, props, ...kids) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props || {})) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) e.addEventListener(k.slice(2), v); else if (k === "class") e.className = v;
    else if (k === "style") e.style.cssText = v; else e.setAttribute(k, v === true ? "" : v);
  }
  e.append(...kids.flat(9).filter(k => k != null && k !== false)); return e;
}
// 靜態版（GitHub Pages）沒有伺服器，改讀匯出的 JSON；用相對路徑才能放在子目錄下
const STATIC = "static" in document.documentElement.dataset;
let allHistory;
const get = async u => {
  if (!STATIC) return getJSON(u);
  const url = new URL(u, "http://x"), name = url.pathname.split("/").pop();
  if (name !== "history") return getJSON(`data/${name}.json`);
  allHistory ||= getJSON("data/history.json").catch(e => { allHistory = null; throw e });
  const all = await allHistory; return Object.fromEntries(url.searchParams.get("ids").split(",").map(i => [i, all[i] || {}]));
};
const getJSON = async u => { const r = await fetch(u); if (!r.ok) throw Error("伺服器回應 " + r.status); return r.json() };
const delta = (v, label) => v == null ? null : h("span", {}, h("b", { class: v > 0 ? "up" : v < 0 ? "down" : "" }, `${v > 0 ? "▲" : v < 0 ? "▼" : ""} ${Math.abs(v)}%`), " " + label);
const kit = p => p.sticks > 1 ? `${p.capacity}GB（${p.size}G×${p.sticks}）` : `${p.capacity}GB`;
const RANGES = [[90, "3 個月"], [180, "6 個月"], [365, "1 年"], [0, "全部"]];
function ranged(host, series, initial = 0) {
  const chart = h("div"), seg = h("div", { class: "seg", role: "group", "aria-label": "期間" });
  const set = d => { [...seg.children].forEach((b, i) => b.setAttribute("aria-pressed", RANGES[i][0] === d)); lineChart(chart, series, d) };
  seg.append(...RANGES.map(([d, t]) => h("button", { onclick: () => set(d) }, t)));
  host.append(h("div", { class: "bar" }, seg), chart); set(initial);
}
const pickBox = p => h("input", { type: "checkbox", "aria-label": "加入比較：" + p.name, checked: picked.includes(p.id), onchange: e => {
  if (e.target.checked && picked.length >= 4) { e.target.checked = false; return alert("最多同時比較 4 款") }
  picked = e.target.checked ? [...picked, p.id] : picked.filter(i => i !== p.id); savePick();
} });
function savePick() { localStorage.setItem("compare", JSON.stringify(picked)); document.getElementById("cmpn").textContent = picked.length || "" }

async function home(live) {
  const market = await get("/api/market"); if (!live()) return;
  if (!products.length) return app.replaceChildren(h("p", { class: "empty" }, "還沒有價格資料。按右上角「更新價格」開始抓取，約需一分鐘。"));
  const stock = products.filter(p => p.offers.length);
  const movers = stock.filter(p => p.change30).sort((a, b) => a.change30 - b.change30);
  const side = (title, list) => h("div", { class: "panel" }, h("h3", {}, title), list.length ? h("div", { class: "scroll" }, h("table", {}, h("tbody", {}, list.map(p =>
    h("tr", {}, h("td", {}, h("a", { href: "#/p/" + p.id }, p.name)), h("td", { class: "num" }, money(p.price)), h("td", { class: "num" }, delta(p.change30, ""))))))) : h("p", { class: "mute" }, "近 30 天沒有符合的產品"));
  const chart = h("div", { class: "panel" });
  app.replaceChildren(h("h1", {}, "主流記憶體行情"), h("p", { class: "sub" }, "同規格產品在原價屋的零售價中位數，不含組裝優惠價。"),
    h("div", { class: "tiles" }, market.map((m, i) => h("div", { class: "panel tile" }, h("div", { class: "lab" }, h("i", { class: "key", style: "background:" + COLORS[i] }), m.label),
      h("div", { class: "val" }, money(m.points.at(-1)[1])), h("div", { class: "d" }, delta(m.change30, "30 天"), delta(m.change365, "1 年"))))),
    chart, h("h2", {}, "近 30 天漲跌"), h("div", { class: "two" }, side("跌最多", movers.filter(p => p.change30 < 0).slice(0, 6)), side("漲最多", movers.filter(p => p.change30 > 0).reverse().slice(0, 6))));
  ranged(chart, market.map((m, i) => ({ label: m.label, color: COLORS[i], points: m.points })));
}

function list() {
  const uniq = k => [...new Set(products.map(p => p[k]))].filter(v => v != null).sort((a, b) => typeof a === "number" ? a - b : a.localeCompare(b, "zh-Hant"));
  const body = h("tbody"), count = h("p", { class: "mute" }), head = h("tr");
  const cols = [["", ""], ["name", "產品"], ["price", "最低價", 1], ["per_gb", "每 GB", 1], ["change30", "30 天", 1], ["speed", "速度 MT/s", 1], ["cl", "CL", 1], ["latency", "延遲 ns", 1]];
  const render = () => {
    const q = F.q.toLowerCase().split(/\s+/).filter(Boolean);
    const rows = products.filter(p => (!F.gen || p.gen == F.gen) && (!F.form || p.form === F.form) && (!F.brand || p.brand === F.brand) && (!F.cap || p.capacity == F.cap)
      && (!F.speed || p.speed >= F.speed) && (!F.stock || p.offers.length) && q.every(w => `${p.name} ${p.brand} ${p.series} ${p.mpn}`.toLowerCase().includes(w)));
    rows.sort((a, b) => { const x = a[F.sort], y = b[F.sort]; return x == null ? (y == null ? 0 : 1) : y == null ? -1 : F.dir * (typeof x === "number" ? x - y : x.localeCompare(y, "zh-Hant")) });
    count.textContent = `${rows.length} 款` + (rows.length > 200 ? "，顯示前 200 款，請用篩選縮小範圍" : "");
    head.replaceChildren(...cols.map(([k, t, n]) => h("th", { class: n && "num", "aria-sort": F.sort === k ? (F.dir > 0 ? "ascending" : "descending") : null },
      k ? h("button", { onclick: () => { F.dir = F.sort === k ? -F.dir : 1; F.sort = k; render() } }, t + (F.sort === k ? (F.dir > 0 ? " ↑" : " ↓") : "")) : "比較")));
    body.replaceChildren(...rows.slice(0, 200).map(p => h("tr", {}, h("td", {}, pickBox(p)),
      h("td", {}, h("a", { href: "#/p/" + p.id }, p.name), h("small", {}, `DDR${p.gen} ${p.form} · ${kit(p)}`)),
      h("td", { class: "num" }, p.price ? money(p.price) : h("span", { class: "mute" }, money(p.last_price), h("small", {}, "最後價 " + p.last_date))),
      h("td", { class: "num" }, money(p.per_gb)), h("td", { class: "num" }, delta(p.change30, "") || "–"), h("td", { class: "num" }, p.speed), h("td", { class: "num" }, p.cl ?? "–"), h("td", { class: "num" }, p.latency ?? "–"))));
    if (!rows.length) body.append(h("tr", {}, h("td", { colspan: 8, class: "empty" }, "沒有符合條件的產品，請放寬篩選")));
  };
  const sel = (k, label, opts) => { const s = h("select", { "aria-label": label, onchange: e => { F[k] = e.target.value; render() } }, opts.map(([v, t]) => h("option", { value: v }, t))); s.value = F[k]; return s };
  app.replaceChildren(h("h1", {}, "所有產品"), h("p", { class: "sub" }, "點欄位標題可排序，勾選後可到「比較」並排查看，最多 4 款。"),
    h("div", { class: "bar" }, h("input", { type: "search", placeholder: "搜尋品牌、系列或型號", "aria-label": "搜尋", value: F.q, oninput: e => { F.q = e.target.value; render() } }),
      sel("gen", "世代", [["", "所有世代"], ...uniq("gen").reverse().map(v => [v, "DDR" + v])]),
      sel("form", "類型", [["", "所有類型"], ["UDIMM", "桌上型"], ["SO-DIMM", "筆電"], ["ECC UDIMM", "ECC UDIMM"], ["RDIMM", "伺服器 RDIMM"]]),
      sel("cap", "總容量", [["", "所有容量"], ...uniq("capacity").map(v => [v, v + "GB"])]), sel("speed", "最低速度", [["", "不限速度"], ...uniq("speed").filter(v => v >= 3200).map(v => [v, v + " 以上"])]),
      sel("brand", "品牌", [["", "所有品牌"], ...uniq("brand").map(v => [v, v])]), sel("stock", "供貨", [["1", "目前有賣"], ["", "含已下架"]])),
    count, h("div", { class: "panel scroll list", style: "padding:0" }, h("table", {}, h("thead", {}, head), body)));
  render();
}

const yes = v => v ? "支援" : "未標示";
const SPEC = [["品牌", p => p.brand], ["系列", p => p.series], ["型號", p => p.mpn], ["世代", p => "DDR" + p.gen], ["類型", p => ({ UDIMM: "桌上型 UDIMM", "SO-DIMM": "筆電 SO-DIMM", RDIMM: "伺服器 RDIMM（ECC）", "ECC UDIMM": "ECC UDIMM" })[p.form] || p.form],
  ["容量", kit], ["速度", p => p.speed + " MT/s"], ["CL 時序", p => p.cl && "CL" + p.cl], ["主要時序", p => p.timings && p.timings + "（由型號推得）"], ["Intel XMP", p => yes(p.xmp)], ["AMD EXPO", p => yes(p.expo)],
  ["RGB 燈光", p => p.rgb ? "有" : "無"], ["顏色", p => p.color], ["矮版散熱片", p => p.low_profile ? "是" : null], ["顆粒", p => p.die], ["Rank", p => p.rank]];

async function detail(live, id) {
  const p = byId.get(+id); if (!p) return app.replaceChildren(h("p", { class: "empty" }, "找不到這個產品"));
  const hist = (await get("/api/history?ids=" + id))[id]; if (!live()) return;
  const peers = products.filter(x => x.gen === p.gen && x.form === p.form && x.offers.length);
  const main = hist.coolpc || hist.pchome || Object.values(hist)[0], prices = main.map(x => x[1]), lo = Math.min(...prices), hi = Math.max(...prices);
  const src = hist.coolpc ? "coolpc" : hist.pchome ? "pchome" : "coolpc-bundle";
  const meter = (label, val, unit, arr, low) => { if (val == null) return h("p", { class: "mute" }, `${label}：商店沒有標示 CL 值，無法計算`);
    const max = Math.max(val, ...arr), better = arr.filter(x => low ? x > val : x < val).length;
    return h("div", { class: "meter" }, h("p", {}, label, h("b", {}, val + " " + unit)), h("div", { class: "track" }, h("i", { style: `width:${val / max * 100}%` })),
      h("small", {}, `${low ? "越低越好" : "越高越好"}，優於 ${Math.round(better / Math.max(arr.length, 1) * 100)}% 的同類產品（DDR${p.gen} ${p.form}）`)) };
  const alt = peers.filter(x => x.id !== p.id && x.capacity === p.capacity && x.sticks === p.sticks && x.speed >= p.speed).sort((a, b) => a.price - b.price).slice(0, 6);
  const chart = h("div", { class: "panel" });
  app.replaceChildren(h("h1", {}, p.name), h("p", { class: "sub" }, `DDR${p.gen}-${p.speed} · ${kit(p)} · ${p.form}`),
    h("div", { class: "offers" }, p.offers.length ? [...p.offers].sort((a, b) => a.bundle - b.bundle || a.price - b.price).map(o => h("div", {}, h("div", { class: "lab" }, SHOP[o.source + (o.bundle ? "-bundle" : "")]), h("div", { class: "val" }, money(o.price)), h("a", { href: o.url, target: "_blank", rel: "noopener noreferrer" }, "前往商店")))
      : h("div", {}, h("div", { class: "lab" }, "目前沒有店家販售，最後價格 " + p.last_date), h("div", { class: "val" }, money(p.last_price))),
      h("label", {}, pickBox(p), " 加入比較")),
    chart, h("p", { class: "mute" }, `${SHOP[src]}紀錄期間（${main[0][0]} 起，共 ${main.length} 次）最低 ${money(lo)}，最高 ${money(hi)}。`),
    h("div", { class: "two" }, h("section", {}, h("h2", {}, "規格"), h("div", { class: "panel spec", style: "padding:0" }, h("table", {}, h("tbody", {}, SPEC.map(([k, f]) => [k, f(p)]).filter(x => x[1]).map(([k, v]) => h("tr", {}, h("th", { scope: "row" }, k), h("td", {}, v))))))),
      h("section", {}, h("h2", {}, "理論性能"), h("div", { class: "panel" }, meter("單通道頻寬", p.bandwidth, "GB/s", peers.map(x => x.bandwidth)), meter("首字延遲", p.latency, "ns", peers.map(x => x.latency).filter(Boolean), true),
        h("p", { class: "mute", style: "margin:0" }, `由速度與 CL 換算，不是實測跑分。雙通道頻寬約 ${(p.bandwidth * 2).toFixed(1)} GB/s。`)))),
    alt.length ? h("section", {}, h("h2", {}, "同容量、速度不低於它的產品"), h("div", { class: "panel scroll", style: "padding:0" }, h("table", {}, h("tbody", {}, alt.map(x => h("tr", {}, h("td", {}, h("a", { href: "#/p/" + x.id }, x.name)), h("td", { class: "num" }, `${x.speed} / CL${x.cl ?? "?"}`), h("td", { class: "num" }, money(x.price)))))))) : "");
  ranged(chart, Object.entries(hist).sort().map(([k, pts]) => ({ label: SHOP[k], color: COLORS[Object.keys(SHOP).indexOf(k)], points: pts })));
}

async function compare(live) {
  const ps = picked.map(i => byId.get(i)).filter(Boolean);
  if (!ps.length) return app.replaceChildren(h("h1", {}, "比較"), h("p", { class: "empty" }, "還沒有選擇產品。到", h("a", { href: "#/products" }, "產品列表"), "勾選最多 4 款。"));
  const hist = await get("/api/history?ids=" + ps.map(p => p.id)); if (!live()) return;
  const chart = h("div", { class: "panel" }), rows = [["目前最低價", p => p.price ? money(p.price) : "已下架"], ["每 GB", p => money(p.per_gb)], ...SPEC, ["單通道頻寬", p => p.bandwidth + " GB/s"], ["首字延遲", p => p.latency && p.latency + " ns"]];
  app.replaceChildren(h("h1", {}, "比較"), h("p", { class: "sub" }, "每款優先採用原價屋的零售價紀錄，沒有時改用 PChome。"), chart, h("h2", {}, "規格對照"),
    h("div", { class: "panel scroll", style: "padding:0" }, h("table", {}, h("thead", {}, h("tr", {}, h("th"), ps.map((p, i) => h("th", { style: "white-space:normal;min-width:170px" }, h("i", { class: "key", style: "margin-right:7px;vertical-align:middle;background:" + COLORS[i] }), h("a", { href: "#/p/" + p.id }, p.name), h("br"),
      h("button", { style: "margin-top:4px;text-decoration:underline", onclick: () => { picked = picked.filter(x => x !== p.id); savePick(); route() } }, "移除"))))),
      h("tbody", {}, rows.map(([k, f]) => [k, ps.map(p => f(p) || "–")]).filter(r => r[1].some(v => v !== "–")).map(([k, v]) => h("tr", {}, h("th", { scope: "row" }, k), v.map(x => h("td", {}, x))))))));
  ranged(chart, ps.map((p, i) => { const x = hist[p.id]; return { label: p.name, color: COLORS[i], points: x.coolpc || x.pchome || Object.values(x)[0] } }));
}

function guide() {
  const T = (head, rows) => h("div", { class: "panel scroll", style: "padding:0" }, h("table", {}, h("thead", {}, h("tr", {}, head.map(x => h("th", {}, x)))), h("tbody", {}, rows.map(r => h("tr", {}, r.map(x => h("td", {}, x)))))));
  const li = a => h("ul", {}, a.map(([b, t]) => h("li", {}, h("b", {}, b), "：" + t)));
  app.replaceChildren(h("article", { class: "guide" }, h("h1", {}, "看懂記憶體規格"), h("p", { class: "sub" }, "選購前先確認世代與類型，插槽不同就裝不上去。"),
    h("h2", {}, "各世代差異"), T(["", "DDR3", "DDR4", "DDR5"], [["標準電壓", "1.5V（DDR3L 1.35V）", "1.2V", "1.1V"], ["常見速度", "1333–1866 MT/s", "2133–3600 MT/s", "4800–8000 MT/s"], ["桌上型針腳", "240", "288（缺口與 DDR5 不同）", "288"], ["筆電針腳", "204", "260", "262"], ["單通道頻寬", "12.8 GB/s（1600）", "25.6 GB/s（3200）", "48 GB/s（6000）"], ["每條子通道", "1 × 64-bit", "1 × 64-bit", "2 × 32-bit"]]),
    h("p", { class: "mute" }, "三代互不相容。超頻套組的電壓通常高於標準值。"),
    h("h2", {}, "規格名詞"), li([["速度（MT/s）", "每秒傳輸次數，越高頻寬越大。店家常寫成 MHz，指的是同一個數字。"], ["CL", "讀取指令發出後要等幾個時脈週期。只看 CL 不準，必須連同速度換算成奈秒。"], ["首字延遲", "CL × 2000 ÷ 速度。DDR5-6000 CL30 和 DDR4-3200 CL16 都是 10 ns。"], ["XMP / EXPO", "Intel 與 AMD 的超頻設定檔。要在 BIOS 開啟，才會跑到標示速度。"], ["DDR5 on-die ECC", "只修正顆粒內部的錯誤，和伺服器用的完整 ECC 記憶體不同。"], ["RDIMM", "伺服器與工作站專用，一般主機板不能用。"]]),
    h("h2", {}, "怎麼選"), li([["優先組雙通道", "兩條 16GB 的頻寬是單條 32GB 的兩倍，內顯與遊戲差異明顯。"], ["AMD AM5 平台", "DDR5-6000 CL30 是常見的甜蜜點，再往上不一定更快。"], ["DDR5 插四條", "多數平台會降速，想要大容量時優先買兩條大容量。"], ["散熱器空間", "塔型空冷可能擋到高散熱片，可選標示「矮」的款式。"], ["筆電", "先確認有沒有插槽，不少輕薄機種的記憶體是焊死的。"]]),
    h("h2", {}, "資料怎麼來"), h("p", {}, "規格取自商店標題與產品型號。標題沒寫的欄位會顯示「未標示」或不顯示，下單前請以原廠規格為準。頻寬與延遲都是換算出來的理論值。")));
}

async function route() {
  const t = ++token, live = () => t === token, [, page = "", id] = location.hash.split("/");
  document.querySelectorAll("nav a").forEach(a => a.classList.toggle("on", a.getAttribute("href") === "#/" + (page === "p" ? "products" : page)));
  try { await ({ "": home, products: list, p: detail, compare, guide }[page] || home)(live, id) }
  catch (e) { if (live()) app.replaceChildren(h("p", { class: "empty" }, "載入失敗：" + e.message + "。" + (STATIC ? "請稍後重新整理。" : "請確認伺服器仍在執行，再重新整理。"))) }
}
async function load() { products = await get("/api/products"); byId = new Map(products.map(p => [p.id, p])) }
const btn = document.getElementById("refresh"), status = document.getElementById("status");
async function poll() {
  const s = await get("/api/status"), bad = s.sources.filter(x => !x.ok), at = s.sources.filter(x => x.ok).map(x => x.at).sort().at(-1);
  btn.disabled = s.crawling; btn.textContent = s.crawling ? "更新中…" : "更新價格";
  status.textContent = bad.length ? bad.map(b => SHOP[b.source]).join("、") + " 抓取失敗" : at ? "更新於 " + at.slice(5, 16).replace("T", " ").replace("-", "/") : "";
  status.title = bad.map(b => b.message).join("\n");
  if (wasCrawling && !s.crawling) { await load(); route() }
  wasCrawling = s.crawling; if (s.crawling) setTimeout(poll, 3000);
}
btn.onclick = async () => { const r = await fetch("/api/crawl", { method: "POST", headers: { "X-Requested-With": "ram-tracker" } }); if (!r.ok) return alert((await r.json()).error); wasCrawling = true; btn.disabled = true; btn.textContent = "更新中…"; setTimeout(poll, 1500) };
addEventListener("hashchange", () => { scrollTo(0, 0); route() });
btn.hidden = STATIC;
savePick();
load().then(() => { route(); poll() }).catch(e => app.replaceChildren(h("p", { class: "empty" }, "載入失敗：" + e.message)));
