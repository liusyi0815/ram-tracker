import { lineChart, money } from "./chart.js";
import { KINDS, MENU, SHOP, kit } from "./kinds.js";
const app = document.getElementById("app"), COLORS = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)"];
const MAX = 4;   // 同一類別最多比較幾款
let products = [], byId = new Map(), wasCrawling = false, token = 0;
let picked = JSON.parse(localStorage.getItem("compare") || "[]");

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
const ofKind = k => products.filter(p => p.kind === k), pickedOf = k => picked.map(i => byId.get(i)).filter(p => p?.kind === k);
const RANGES = [[90, "3 個月"], [180, "6 個月"], [365, "1 年"], [0, "全部"]];
function ranged(host, series, initial = 0) {
  const chart = h("div"), seg = h("div", { class: "seg", role: "group", "aria-label": "期間" });
  const set = d => { [...seg.children].forEach((b, i) => b.setAttribute("aria-pressed", RANGES[i][0] === d)); lineChart(chart, series, d) };
  seg.append(...RANGES.map(([d, t]) => h("button", { onclick: () => set(d) }, t)));
  host.append(h("div", { class: "bar" }, seg), chart); set(initial);
}
const pickBox = p => h("input", { type: "checkbox", "aria-label": "加入比較：" + p.name, checked: picked.includes(p.id), onchange: e => {
  if (e.target.checked && pickedOf(p.kind).length >= MAX) { e.target.checked = false; return alert(`${KINDS[p.kind].name}最多同時比較 ${MAX} 款`) }
  picked = e.target.checked ? [...picked, p.id] : picked.filter(i => i !== p.id); savePick();
} });
function savePick() {
  localStorage.setItem("compare", JSON.stringify(picked));
  document.querySelectorAll("[data-count]").forEach(b => { const n = pickedOf(b.dataset.count).length; b.textContent = n ? `（${n}）` : "" });
}
// 目前最便宜的報價若正在降價，附上原價
const cut = p => p.offers.find(o => o.was && o.price === p.price);
const isGift = p => p.offers.length > 0 && /贈|送|抽|兌換|索取/.test(p.note || "");
const priceCell = p => p.price ? [cut(p) && h("span", { class: "was" }, money(cut(p).was) + " "), money(p.price)] : h("span", { class: "mute" }, money(p.last_price), h("small", {}, "最後價 " + p.last_date));
const tags = p => [cut(p) && h("span", { class: "tag hot" }, "降價 " + money(cut(p).was - p.price)), isGift(p) && h("span", { class: "tag" }, "有贈品"), p.low && h("span", { class: "tag hot" }, "歷史低價")];
const link = p => h("a", { href: "#/p/" + p.id }, p.name);
const table = (rows, head) => h("div", { class: "panel scroll", style: "padding:0" }, h("table", {}, head && h("thead", {}, head), h("tbody", {}, rows)));
const tiles = market => h("div", { class: "tiles" }, market.map((m, i) => h("div", { class: "panel tile" }, h("div", { class: "lab" }, h("i", { class: "key", style: "background:" + COLORS[i] }), m.label),
  h("div", { class: "val" }, money(m.points.at(-1)[1])), h("div", { class: "d" }, delta(m.change30, "30 天"), delta(m.change365, "1 年")))));
// 陣列會展開、空值會略過，和 h() 的規則一致
const show = (...kids) => app.replaceChildren(...h("div", {}, kids).childNodes);
const none = text => show(h("p", { class: "empty" }, text));

// 首頁：三個類別的主流行情 + 目前的優惠
async function home(live) {
  const market = await get("/api/market"); if (!live()) return;
  if (!products.length) return none("還沒有價格資料。按右上角「更新價格」開始抓取，約需一分鐘。");
  const deals = products.filter(cut).sort((a, b) => cut(b).was - b.price - (cut(a).was - a.price)).slice(0, 8);
  show(h("h1", {}, "今日電腦行情"), h("p", { class: "sub" }, "原價屋的零售價中位數，不含組裝優惠價。滑到上方選單可直接跳到想看的規格。"),
    Object.entries(KINDS).map(([k, K]) => [h("div", { class: "more" }, h("h2", {}, K.name), h("a", { href: "#/" + k }, "看趨勢圖")), tiles(market.filter(m => m.kind === k))]),
    h("div", { class: "more" }, h("h2", {}, "目前降價"), h("a", { href: "#/deals" }, "所有優惠")),
    deals.length ? table(deals.map(p => h("tr", {}, h("td", {}, link(p), h("small", {}, KINDS[p.kind].name)), h("td", { class: "num" }, priceCell(p)), h("td", { class: "num down" }, "省 " + money(cut(p).was - p.price))))) : h("p", { class: "mute" }, "原價屋目前沒有標示降價的商品。"));
}

// 單一類別的總覽
async function overview(live, kind) {
  const K = KINDS[kind], market = (await get("/api/market")).filter(m => m.kind === kind); if (!live()) return;
  const stock = ofKind(kind).filter(p => p.offers.length && (!K.focus || K.focus(p)));
  const movers = stock.filter(p => p.change30).sort((a, b) => a.change30 - b.change30);
  const side = (title, list) => h("div", { class: "panel" }, h("h3", {}, title), list.length ? h("div", { class: "scroll" }, h("table", {}, h("tbody", {}, list.map(p =>
    h("tr", {}, h("td", {}, link(p)), h("td", { class: "num" }, money(p.price)), h("td", { class: "num" }, delta(p.change30, ""))))))) : h("p", { class: "mute" }, "近 30 天沒有符合的產品"));
  const chart = h("div", { class: "panel" });
  show(h("h1", {}, K.title), h("p", { class: "sub" }, K.intro), tiles(market), chart,
    h("div", { class: "more" }, h("h2", {}, "近 30 天漲跌"), h("a", { href: `#/${kind}/products` }, `所有${K.name}`)),
    h("div", { class: "two" }, side("跌最多", movers.filter(p => p.change30 < 0).slice(0, 6)), side("漲最多", movers.filter(p => p.change30 > 0).reverse().slice(0, 6))));
  if (market.length) ranged(chart, market.map((m, i) => ({ label: m.label, color: COLORS[i], points: m.points }))); else chart.append(h("p", { class: "empty" }, "還沒有價格紀錄"));
}

function list(kind, query) {
  const K = KINDS[kind], all = ofKind(kind), F = { q: "", stock: "1", sort: K.sort, dir: "1", ...K.defaults, ...Object.fromEntries(new URLSearchParams(query)) };
  const body = h("tbody"), count = h("p", { class: "mute" }), head = h("tr");
  // 篩選條件寫進網址，重新整理、按上一頁或分享連結都會保留
  const remember = () => history.replaceState(null, "", `#/${kind}/products?` + new URLSearchParams(F));
  const render = () => {
    const q = F.q.toLowerCase().split(/\s+/).filter(Boolean), dir = +F.dir;
    const rows = all.filter(p => (!F.stock || p.offers.length) && K.filters.every(f => !F[f.key] || f.test(p, F[f.key])) && q.every(w => K.search(p).toLowerCase().includes(w)));
    rows.sort((a, b) => { const x = a[F.sort], y = b[F.sort]; return x == null ? (y == null ? 0 : 1) : y == null ? -1 : dir * (typeof x === "number" ? x - y : x.localeCompare(y, "zh-Hant")) });
    count.textContent = `${rows.length} 款` + (rows.length > 200 ? "，顯示前 200 款，請用篩選縮小範圍" : "");
    const cols = [["", ""], ["name", "產品"], ["price", "最低價", 1], ["change30", "30 天", 1], ...K.cols.map(([k, t]) => [k, t, 1])];
    head.replaceChildren(...cols.map(([k, t, n]) => h("th", { class: n && "num", "aria-sort": F.sort === k ? (dir > 0 ? "ascending" : "descending") : null },
      k ? h("button", { onclick: () => { F.dir = F.sort === k ? -F.dir : 1; F.sort = k; remember(); render() } }, t + (F.sort === k ? (dir > 0 ? " ↑" : " ↓") : "")) : "比較")));
    body.replaceChildren(...rows.slice(0, 200).map(p => h("tr", {}, h("td", {}, pickBox(p)), h("td", {}, link(p), h("small", {}, K.brief(p)), tags(p)),
      h("td", { class: "num" }, priceCell(p)), h("td", { class: "num" }, delta(p.change30, "") || "–"), K.cols.map(([k, , f]) => h("td", { class: "num" }, p[k] == null ? "–" : f ? f(p[k], p) : p[k])))));
    if (!rows.length) body.append(h("tr", {}, h("td", { colspan: cols.length, class: "empty" }, "沒有符合條件的產品，請放寬篩選")));
  };
  const sel = (key, label, opts) => { const s = h("select", { "aria-label": label, onchange: e => { F[key] = e.target.value; remember(); render() } }, opts.map(([v, t]) => h("option", { value: v }, t))); s.value = F[key] ?? ""; return s };
  show(h("h1", {}, "所有" + K.name), h("p", { class: "sub" }, "點欄位標題可排序，勾選後可到「", h("a", { href: `#/${kind}/compare` }, "比較"), `」並排查看，最多 ${MAX} 款。`),
    h("div", { class: "bar" }, h("input", { type: "search", placeholder: K.hint, "aria-label": "搜尋", value: F.q, oninput: e => { F.q = e.target.value; remember(); render() } }),
      K.filters.map(f => sel(f.key, f.label, f.options(all))), sel("stock", "供貨", [["1", "目前有賣"], ["", "含已下架"]])),
    count, h("div", { class: "panel scroll list", style: "padding:0" }, h("table", {}, h("thead", {}, head), body)));
  render();
}

async function detail(live, id) {
  const p = byId.get(+id); if (!p) return none("找不到這個產品");
  const K = KINDS[p.kind], hist = (await get("/api/history?ids=" + id))[id]; if (!live()) return;
  const src = hist.coolpc ? "coolpc" : hist.pchome ? "pchome" : "coolpc-bundle", main = hist[src];
  const prices = main.map(x => x[1]), lo = Math.min(...prices), hi = Math.max(...prices);
  const peers = ofKind(p.kind).filter(x => x.offers.length && K.peer(x, p));
  const meter = ({ key, label, unit = "", low, missing, format }) => {
    const val = p[key]; if (val == null) return h("p", { class: "mute" }, `${label}：${missing || "商店沒有標示"}`);
    const arr = peers.map(x => x[key]).filter(x => x != null), max = Math.max(val, ...arr), better = arr.filter(x => low ? x > val : x < val).length;
    return h("div", { class: "meter" }, h("p", {}, label, h("b", {}, format ? format(val) : `${val} ${unit}`)), h("div", { class: "track" }, h("i", { style: `width:${val / max * 100}%` })),
      h("small", {}, `${low ? "越低越好" : "越高越好"}，優於 ${Math.round(better / Math.max(arr.length, 1) * 100)}% 的同類產品（${K.peerName(p)}，${arr.length} 款）`));
  };
  const alt = peers.filter(x => x.id !== p.id && K.alternative(x, p)).sort((a, b) => a.price - b.price).slice(0, 8);
  const cpu = p.kind === "pc" && ofKind("cpu").filter(c => c.price && (c.mpn === p.cpu || c.mpn === p.cpu + " Plus")).sort((a, b) => a.price - b.price)[0];
  const chart = h("div", { class: "panel" });
  show(h("h1", {}, p.name), h("p", { class: "sub" }, K.brief(p)), p.note && p.offers.length > 0 && h("p", { class: "note" }, p.note),
    h("div", { class: "offers" }, p.offers.length ? [...p.offers].sort((a, b) => a.bundle - b.bundle || a.price - b.price).map(o => h("div", {}, h("div", { class: "lab" }, SHOP[o.source + (o.bundle ? "-bundle" : "")], o.was && h("span", { class: "was", style: "margin-left:8px" }, money(o.was))), h("div", { class: "val" }, money(o.price)), h("a", { href: o.url, target: "_blank", rel: "noopener noreferrer" }, "前往商店")))
      : h("div", {}, h("div", { class: "lab" }, "目前沒有店家販售，最後價格 " + p.last_date), h("div", { class: "val" }, money(p.last_price))),
      h("label", {}, pickBox(p), " 加入比較")),
    chart, h("p", { class: "mute" }, `${SHOP[src]}紀錄期間（${main[0][0]} 起，共 ${main.length} 次）最低 ${money(lo)}，最高 ${money(hi)}。`),
    h("div", { class: "two" }, h("section", {}, h("h2", {}, "規格"), h("div", { class: "panel spec", style: "padding:0" }, h("table", {}, h("tbody", {}, K.spec.map(([k, f]) => [k, f(p)]).filter(x => x[1]).map(([k, v]) => h("tr", {}, h("th", { scope: "row" }, k), h("td", {}, v))))))),
      h("section", {}, h("h2", {}, K.metersTitle), h("div", { class: "panel" }, K.meters.map(meter),
        cpu && h("p", {}, "同款處理器單買：", h("a", { href: "#/p/" + cpu.id }, `${cpu.mpn} ${money(cpu.price)}`)), h("p", { class: "mute", style: "margin:0" }, K.metersNote(p))))),
    alt.length ? h("section", {}, h("h2", {}, K.altTitle(p)), table(alt.map(x => h("tr", {}, h("td", {}, link(x)), h("td", { class: "num" }, K.altInfo(x)), h("td", { class: "num" }, money(x.price)))))) : "");
  ranged(chart, Object.entries(hist).sort().map(([k, pts]) => ({ label: SHOP[k], color: COLORS[Object.keys(SHOP).indexOf(k)], points: pts })));
}

async function compare(live, kind) {
  const K = KINDS[kind], ps = pickedOf(kind);
  if (!ps.length) return show(h("h1", {}, "比較" + K.name), h("p", { class: "empty" }, "還沒有選擇產品。到", h("a", { href: `#/${kind}/products` }, "產品列表"), `勾選最多 ${MAX} 款。`));
  const hist = await get("/api/history?ids=" + ps.map(p => p.id)); if (!live()) return;
  const chart = h("div", { class: "panel" }), rows = [["目前最低價", p => p.price ? money(p.price) : "已下架"], ...K.compare, ...K.spec, ["優惠或限制", p => p.offers.length && p.note]];
  show(h("h1", {}, "比較" + K.name), h("p", { class: "sub" }, "每款優先採用原價屋的零售價紀錄，沒有時改用 PChome。"), chart, h("h2", {}, "規格對照"),
    table(rows.map(([k, f]) => [k, ps.map(p => f(p) || "–")]).filter(r => r[1].some(v => v !== "–")).map(([k, v]) => h("tr", {}, h("th", { scope: "row" }, k), v.map(x => h("td", {}, x)))),
      h("tr", {}, h("th"), ps.map((p, i) => h("th", { style: "white-space:normal;min-width:170px" }, h("i", { class: "key", style: "margin-right:7px;vertical-align:middle;background:" + COLORS[i] }), link(p), h("br"),
        h("button", { style: "margin-top:4px;text-decoration:underline", onclick: () => { picked = picked.filter(x => x !== p.id); savePick(); route() } }, "移除"))))));
  ranged(chart, ps.map((p, i) => { const x = hist[p.id]; return { label: p.name, color: COLORS[i], points: x.coolpc || x.pchome || Object.values(x)[0] } }));
}

function deals(only) {
  const rows = (list, extra) => table(list.map(p => h("tr", {}, h("td", {}, link(p), h("small", {}, KINDS[p.kind].name + (extra ? "・" + extra(p) : ""))), h("td", { class: "num" }, priceCell(p)))));
  const stock = products.filter(p => p.offers.length), order = Object.keys(KINDS), byKind = (a, b) => order.indexOf(a.kind) - order.indexOf(b.kind) || a.price - b.price;
  const parts = [["cut", "目前降價", "原價屋標示「原價↘特價」的商品，省最多的排前面。", stock.filter(cut).sort((a, b) => cut(b).was - b.price - (cut(a).was - a.price)), p => "省 " + money(cut(p).was - p.price)],
    ["gift", "買就送、登錄抽獎", "活動內容取自原價屋公告，送完為止，下單前請先向店家確認。", stock.filter(isGift).sort((a, b) => b.kind.localeCompare(a.kind) || a.price - b.price), p => p.note],
    ["low", "歷史低價", "目前價格等於這款產品開始有紀錄以來的最低價，至少要有 10 次紀錄才會列入。", stock.filter(p => p.low).sort(byKind)]];
  show(h("h1", {}, "目前優惠"), h("p", { class: "sub" }, "店家不定時推出，每天更新價格時一起整理。"),
    parts.filter(x => !parts.some(y => y[0] === only) || x[0] === only).map(([, title, text, list, extra]) => [h("h2", {}, `${title}（${list.length}）`), h("p", { class: "mute" }, text), list.length ? rows(list, extra) : h("p", { class: "empty" }, "目前沒有")]));
}

const T = (head, rows) => table(rows.map(r => h("tr", {}, r.map(x => h("td", {}, x)))), h("tr", {}, head.map(x => h("th", {}, x))));
const li = a => h("ul", {}, a.map(([b, t]) => h("li", {}, h("b", {}, b), "：" + t)));
function guide(kind) { show(h("article", { class: "guide" }, KINDS[kind].guide({ h, T, li }))) }

// 下拉式大選單
const menu = document.getElementById("menu"), heads = h("div", { class: "heads" });
let timer;
function openMenu(i) {
  clearTimeout(timer);
  heads.querySelectorAll("button").forEach(b => b.setAttribute("aria-expanded", b.dataset.i == i));
  menu.querySelectorAll(".drop").forEach(d => { d.hidden = d.dataset.i != i });
}
const closeMenu = () => openMenu(-1);
MENU.forEach(([id, name, cols], i) => {
  heads.append(h("button", { "data-i": i, "data-id": id, "aria-expanded": "false", "aria-controls": "drop" + i,
    onpointerenter: e => { if (e.pointerType === "mouse") { clearTimeout(timer); timer = setTimeout(openMenu, 60, i) } },
    // 滑鼠移入時已展開，點擊只負責觸控與鍵盤的開關
    onclick: e => { if (e.pointerType === "mouse" || e.currentTarget.getAttribute("aria-expanded") !== "true") openMenu(i); else closeMenu() } }, name));
  menu.append(h("div", { class: "drop", id: "drop" + i, "data-i": i, hidden: true, onpointerenter: () => clearTimeout(timer) },
    cols.map(([title, links]) => h("div", {}, h("p", {}, title), links.map(([t, to]) => h("a", { href: "#/" + to }, t, to.endsWith("/compare") && h("span", { "data-count": to.split("/")[0] })))))));
});
menu.prepend(heads);
menu.addEventListener("pointerleave", e => { if (e.pointerType === "mouse") { clearTimeout(timer); timer = setTimeout(closeMenu, 180) } });
menu.addEventListener("click", e => { if (e.target.closest("a")) closeMenu() });
menu.addEventListener("focusout", e => { if (e.relatedTarget && !menu.contains(e.relatedTarget)) closeMenu() });
document.addEventListener("pointerdown", e => { if (!menu.contains(e.target)) closeMenu() });
document.addEventListener("keydown", e => {
  if (e.key !== "Escape") return;
  const open = heads.querySelector("[aria-expanded=true]"); closeMenu(); if (open && menu.contains(document.activeElement)) open.focus();
});

const LEGACY = { products: "ram/products", compare: "ram/compare", guide: "ram/guide" };   // 改版前的網址
async function route() {
  const t = ++token, live = () => t === token, [path, query = ""] = location.hash.slice(2).split("?");
  const [first = "", second = ""] = (LEGACY[path] || path).split("/");
  const at = first === "p" ? byId.get(+second)?.kind : first;
  heads.querySelectorAll("button").forEach(b => b.classList.toggle("on", b.dataset.id === at));
  try {
    if (first === "p") await detail(live, second);
    else if (first === "deals") deals(second);
    else if (!KINDS[first]) await home(live);
    else await ({ products: () => list(first, query), compare: () => compare(live, first), guide: () => guide(first) }[second] || (() => overview(live, first)))();
  } catch (e) { if (live()) none("載入失敗：" + e.message + "。" + (STATIC ? "請稍後重新整理。" : "請確認伺服器仍在執行，再重新整理。")) }
}
async function load() { products = await get("/api/products"); byId = new Map(products.map(p => [p.id, p])) }
const btn = document.getElementById("refresh"), status = document.getElementById("status");
async function poll() {
  const s = await get("/api/status"), bad = s.sources.filter(x => !x.ok), at = s.sources.filter(x => x.ok).map(x => x.at).sort().at(-1);
  btn.disabled = s.crawling; btn.textContent = s.crawling ? "更新中…" : "更新價格";
  status.textContent = bad.length ? bad.map(b => { const [s, k = "ram"] = b.source.split("/"); return SHOP[s] + KINDS[k].name }).join("、") + "抓取失敗" : at ? "更新於 " + at.slice(5, 16).replace("T", " ").replace("-", "/") : "";
  status.title = bad.map(b => b.message).join("\n");
  if (wasCrawling && !s.crawling) { await load(); route() }
  wasCrawling = s.crawling; if (s.crawling) setTimeout(poll, 3000);
}
btn.onclick = async () => { const r = await fetch("/api/crawl", { method: "POST", headers: { "X-Requested-With": "ram-tracker" } }); if (!r.ok) return alert((await r.json()).error); wasCrawling = true; btn.disabled = true; btn.textContent = "更新中…"; setTimeout(poll, 1500) };
addEventListener("hashchange", () => { closeMenu(); scrollTo(0, 0); route() });
btn.hidden = STATIC;
load().then(() => { savePick(); route(); poll() }).catch(e => show(h("p", { class: "empty" }, "載入失敗：" + e.message)));
