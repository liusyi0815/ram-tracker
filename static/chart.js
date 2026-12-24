// 折線圖：十字準線 + 提示框 + 鍵盤操作 + 資料表。文字一律用 textContent，商品名稱視為不可信資料。
const NS = "http://www.w3.org/2000/svg", DAY = 864e5;
const svg = (t, a, text) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); if (text != null) e.textContent = text; return e };
const el = (t, c, text) => { const e = document.createElement(t); if (c) e.className = c; if (text != null) e.textContent = text; return e };
const ms = d => Date.parse(d + "T00:00:00Z");
export const money = n => n == null ? "–" : "$" + n.toLocaleString("en-US");

function niceTicks(lo, hi) {
  if (lo === hi) { lo *= .9; hi *= 1.1 }
  const raw = (hi - lo) / 4, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].find(m => m * p >= raw) * p;
  const out = []; for (let v = Math.max(0, Math.floor(lo / step) * step); ; v += step) { out.push(v); if (v >= hi) return out }
}

// series: [{label, color, points:[[YYYY-MM-DD, price]]}]
export function lineChart(host, series, days) {
  host.replaceChildren();
  const end = Math.max(...series.flatMap(s => s.points.map(p => ms(p[0]))));
  const from = days ? end - days * DAY : -Infinity;
  series = series.map(s => ({ ...s, pts: s.points.map(([d, v]) => ({ d, t: ms(d), v })).filter(p => p.t >= from) })).filter(s => s.pts.length);
  if (!series.length) return host.append(el("p", "empty", "這段期間沒有價格紀錄"));
  if (series.length > 1) {
    const lg = el("div", "legend");
    for (const s of series) { const x = el("span"), k = el("i", "key"); k.style.background = s.color; x.append(k, s.label); lg.append(x) }
    host.append(lg);
  }
  const box = el("div", "chart"); host.append(box);
  const all = series.flatMap(s => s.pts), dates = [...new Set(all.map(p => p.d))].sort();
  const table = el("details"), wrap = el("div", "scroll"), tb = el("table");
  table.append(el("summary", "", "以表格檢視"), wrap); wrap.append(tb); host.append(table);
  table.addEventListener("toggle", () => {
    if (tb.childElementCount) return;
    const row = (cells, tag) => { const r = el("tr"); cells.forEach((c, i) => r.append(el(tag, i ? "num" : "", c))); return r };
    const h = el("thead"), b = el("tbody"); h.append(row(["日期", ...series.map(s => s.label)], "th"));
    for (const d of [...dates].reverse()) b.append(row([d, ...series.map(s => money(s.pts.find(p => p.d === d)?.v))], "td"));
    tb.append(h, b);
  });

  const draw = () => {
    const W = box.clientWidth; if (!W) return;
    box.replaceChildren();
    const H = 300, L = 62, R = 16, T = 12, B = 28;
    let t0 = Math.min(...all.map(p => p.t)), t1 = Math.max(...all.map(p => p.t));
    if (t0 === t1) { t0 -= 3 * DAY; t1 += 3 * DAY }
    const ticks = niceTicks(Math.min(...all.map(p => p.v)), Math.max(...all.map(p => p.v))), y0 = ticks[0], y1 = ticks.at(-1);
    const X = t => L + (t - t0) / (t1 - t0) * (W - L - R), Y = v => T + (y1 - v) / (y1 - y0) * (H - T - B);
    const g = svg("svg", { viewBox: `0 0 ${W} ${H}`, height: H, tabindex: 0, role: "img", "aria-label": "價格趨勢圖：" + series.map(s => s.label).join("、") + "。可用左右方向鍵逐日檢視" });
    for (const v of ticks) g.append(svg("line", { x1: L, x2: W - R, y1: Y(v), y2: Y(v), stroke: "var(--grid)" }), svg("text", { x: L - 8, y: Y(v) + 4, "text-anchor": "end" }, money(v)));
    const span = (t1 - t0) / DAY, n = Math.min(Math.floor((W - L) / 95), 7);
    if (span > 120) {
      const a = new Date(t0), months = []; let m = new Date(Date.UTC(a.getUTCFullYear(), a.getUTCMonth() + 1, 1));
      for (; +m <= t1; m = new Date(Date.UTC(m.getUTCFullYear(), m.getUTCMonth() + 1, 1))) months.push(m);
      const k = Math.ceil(months.length / n);
      months.filter((_, i) => i % k === 0).forEach(m => g.append(svg("text", { x: X(+m), y: H - 7, "text-anchor": "middle" }, m.toISOString().slice(0, 7).replace("-", "/"))));
    } else for (let i = 0; i <= n; i++) {
      const t = t0 + Math.round(span * i / n) * DAY;
      g.append(svg("text", { x: X(t), y: H - 7, "text-anchor": i === n ? "end" : i ? "middle" : "start" }, new Date(t).toISOString().slice(5, 10).replace("-", "/")));
    }
    for (const s of series) {
      let d = "", prev;
      // 超過 75 天沒紀錄就斷線，不假裝知道中間的價格
      for (const p of s.pts) { d += (prev && p.t - prev.t <= 75 * DAY ? "L" : "M") + X(p.t).toFixed(1) + " " + Y(p.v).toFixed(1); prev = p }
      g.append(svg("path", { d, fill: "none", stroke: s.color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }));
      g.append(svg("circle", { cx: X(prev.t), cy: Y(prev.v), r: 4, fill: s.color, stroke: "var(--surface)", "stroke-width": 2 }));
    }
    const hair = svg("line", { y1: T, y2: H - B, stroke: "var(--ink2)", visibility: "hidden" }), dots = svg("g", {}); g.append(hair, dots);
    const tip = el("div", "tip"); tip.hidden = true; box.append(g, tip);
    let cur = dates.length - 1;
    const hide = () => { tip.hidden = true; hair.setAttribute("visibility", "hidden"); dots.replaceChildren() };
    const show = i => {
      cur = Math.max(0, Math.min(dates.length - 1, i));
      const d = dates[cur], x = X(ms(d)); hair.setAttribute("x1", x); hair.setAttribute("x2", x); hair.setAttribute("visibility", "visible");
      dots.replaceChildren(); tip.replaceChildren(el("div", "mute", d));
      for (const s of series) {
        const p = s.pts.find(p => p.d === d); if (!p) continue;
        dots.append(svg("circle", { cx: x, cy: Y(p.v), r: 5, fill: s.color, stroke: "var(--surface)", "stroke-width": 2 }));
        const r = el("div"), k = el("i", "key"); k.style.background = s.color; r.append(k, el("b", "", money(p.v)), el("span", "", s.label)); tip.append(r);
      }
      tip.hidden = false; tip.style.left = (x > W / 2 ? Math.max(0, x - tip.offsetWidth - 12) : Math.min(x + 12, W - tip.offsetWidth)) + "px";
    };
    g.addEventListener("pointermove", e => {
      const px = (e.clientX - g.getBoundingClientRect().left); let best = 0;
      dates.forEach((d, i) => { if (Math.abs(X(ms(d)) - px) < Math.abs(X(ms(dates[best])) - px)) best = i }); show(best);
    });
    g.addEventListener("pointerleave", hide); g.addEventListener("blur", hide);
    g.addEventListener("focus", () => { if (g.matches(":focus-visible")) show(cur) });
    g.addEventListener("keydown", e => { const s = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (s) { e.preventDefault(); show(cur + s) } });
  };
  let w = 0; new ResizeObserver(() => { if (box.clientWidth !== w) { w = box.clientWidth; draw() } }).observe(box);
}
