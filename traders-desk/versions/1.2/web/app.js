"use strict";
// ------------------------------------------------------------------ basics
const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
class Raw { constructor(s) { this.s = s } toString() { return this.s } }
const esc = v => v == null || v === false ? "" : v instanceof Raw ? v.s : Array.isArray(v) ? v.map(esc).join("") : String(v).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
const html = (s, ...v) => new Raw(s.reduce((a, x, i) => a + esc(v[i - 1]) + x));
const put = (el, h) => { el.innerHTML = esc(h); return el };
const TOKEN = $('meta[name="desk-token"]').content;
async function api(path, body) {
  let r;
  try {
    r = await fetch("/api/" + path, { method: body ? "POST" : "GET", headers: { "X-Desk": TOKEN }, body: body ? JSON.stringify(body) : undefined });
  } catch { throw Error("The desk has stopped. Open it again from the icon on your desktop.") }
  const j = await r.json();
  if (j && j.reload) { location.reload(); throw Error(j.error) }
  if (!r.ok) throw Error(j.error || "Something went wrong.");
  return j;
}
let toastT; const toast = m => { const t = $("#toast"); t.textContent = m; t.classList.add("on"); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove("on"), 5000) };
const guard = f => async (...a) => { try { return await f(...a) } catch (e) { toast(e.message) } };
const mem = { get(k, d) { try { return JSON.parse(localStorage.getItem("desk." + k)) ?? d } catch { return d } }, set(k, v) { try { localStorage.setItem("desk." + k, JSON.stringify(v)) } catch { } } };
const css = k => getComputedStyle(document.documentElement).getPropertyValue(k).trim();
const mcol = m => css("--" + m) || "#b9a37e";

let S, LIVE = null, NEWS = null, BOTS = null, CAL = null;
const mname = m => S.markets[m]?.name ?? m;
const px = (v, m) => v == null ? "" : v.toLocaleString("en-GB", { minimumFractionDigits: S.markets[m]?.digits ?? 2, maximumFractionDigits: S.markets[m]?.digits ?? 2 });
const nf = (v, d = 0) => v == null ? "–" : v.toLocaleString("en-GB", { minimumFractionDigits: d, maximumFractionDigits: d }).replace("-", "−");
const sg = (v, d = 2, u = "R") => v == null ? "–" : (v < 0 ? "−" : v > 0 ? "+" : "") + nf(Math.abs(v), d) + u;
const cls = v => v > 0 ? "up" : v < 0 ? "dn" : "";
const day = t => new Date(t * 1000).toISOString().slice(0, 10);                                   // server time
const dmy = t => new Date(t * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });
const stampS = t => dmy(t) + " " + new Date(t * 1000).toISOString().slice(11, 16);
const hm = t => new Date(t * 1000).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" });      // your time
const days = n => n + (n === 1 ? " day" : " days");
const ago = t => { const m = Math.max(0, Math.round((Date.now() / 1000 - t) / 60)); return m < 1 ? "just now" : m < 60 ? m + " min ago" : m < 1440 ? Math.round(m / 60) + " h ago" : days(Math.round(m / 1440)) + " ago" };
const until = t => { const m = Math.round((t - Date.now() / 1000) / 60); return m < 0 ? "done" : m < 60 ? `in ${m} min` : m < 1440 ? `in ${Math.floor(m / 60)} h ${m % 60} min` : `in ${days(Math.floor(m / 1440))}` };
const seg = (name, items, cur) => html`<div class="seg" role="group">${items.map(([v, t]) => html`<button data-${new Raw(name)}="${v}" aria-pressed="${v === cur}">${t}</button>`)}</div>`;
const spark = (v, w = 110, h = 26) => { const a = Math.min(...v), b = Math.max(...v), y = x => h - 2 - (x - a) / (b - a || 1) * (h - 4); return html`<svg width="${w}" height="${h}" aria-hidden="true"><path d="M${v.map((x, i) => (i / (v.length - 1) * w).toFixed(1) + " " + y(x).toFixed(1)).join("L")}" fill="none" stroke="${v.at(-1) >= v[0] ? css("--up") : css("--dn")}" stroke-width="1.5"/></svg>` };

function ask(h, buttons) {                                                                      // a dialog built into the page
  return new Promise(res => {
    const d = document.createElement("dialog"); let out = null;
    put(d, html`${h}<div class="row">${buttons.map(([v, t, c]) => html`<button value="${v}" class="${c || ""}">${t}</button>`)}</div>`);
    d.onclick = e => { if (e.target.tagName === "BUTTON") { out = { v: e.target.value, text: $("textarea", d)?.value }; d.close() } };
    d.onclose = () => { d.remove(); res(out || { v: "" }) };
    document.body.append(d); d.showModal();
  });
}
async function follow(job, box) {                                                               // watch a running test
  put(box, html`<p><span class="jt">Starting</span></p><div class="prog"><i></i></div><button data-stop>Stop</button>`);
  $("[data-stop]", box).onclick = () => api("stop", { id: job });
  for (;;) {
    const j = await api("job?id=" + job);
    if (j.done) { put(box, ""); if (j.error) throw Error(j.error); return j.out }
    if (box.isConnected) { $(".jt", box).textContent = `${j.text} (${Math.round(j.p * 100)}%)`; $(".prog i", box).style.width = j.p * 100 + "%" }
    await new Promise(r => setTimeout(r, 300));
  }
}
const chartLook = () => ({
  autoSize: true, layout: { background: { color: css("--pan") }, textColor: css("--mut"), fontFamily: "Plex, Segoe UI, sans-serif", fontSize: 12 },
  grid: { vertLines: { color: "#1c1f25" }, horzLines: { color: "#1c1f25" } }, rightPriceScale: { borderColor: css("--line") },
  timeScale: { borderColor: css("--line"), timeVisible: true, secondsVisible: false, rightOffset: 4 }, crosshair: { mode: 0 }, localization: { locale: "en-GB" }
});
const LC = LightweightCharts;

// ------------------------------------------------------------------ areas
const AREAS = [["home", "Home"], ["charts", "Charts"], ["lab", "Test lab"], ["results", "Results"], ["record", "Track record"], ["calendar", "Calendar"], ["news", "News"], ["bots", "Bots"], ["research", "Research"], ["notes", "Notes"], ["settings", "Settings"]];
const altKey = i => i < 9 ? "Alt " + (i + 1) : i === 9 ? "Alt 0" : "";
const AREA = {}, made = {};
let here = "";
function go(id, arg) {
  if (!AREA[id]) id = "home";
  if (!made[id]) { const el = made[id] = document.createElement("section"); el.className = "area"; el.id = "a-" + id; $("#main").append(el); AREA[id].build(el) }
  for (const k in made) made[k].hidden = k !== id;
  here = id; location.hash = id; mem.set("area", id);
  $$("#nav button").forEach(b => b.dataset.a === id ? b.setAttribute("aria-current", "page") : b.removeAttribute("aria-current"));
  AREA[id].show?.(made[id], arg);
}
const redraw = id => { if (here === id) AREA[id].show?.(made[id]) };

// ------------------------------------------------------------------ home
AREA.home = {
  build(el) {
    put(el, html`<div class="grid home"><div class="col"><section class="pan" id="h-mk"></section><section class="pan" id="h-news"></section></div>
      <div class="col"><section class="pan" id="h-day"></section><section class="pan" id="h-bots"></section><section class="pan" id="h-cal"></section><section class="pan" id="h-tests"></section></div></div>`);
    el.onclick = e => { const m = e.target.closest("[data-m]"), r = e.target.closest("[data-r]"), a = e.target.closest("[data-go]"); if (m) go("charts", { m: m.dataset.m }); else if (r) go("results", { id: r.dataset.r }); else if (a) go(a.dataset.go, a.dataset.tp ? { topic: a.dataset.tp } : undefined) };
    $("#h-news").onclick = e => { const b = e.target.closest("button"); if (!b) return; if (b.dataset.hn) { H.tab = b.dataset.hn; mem.set("homeNews", H.tab); H.more = 0 } else if (b.dataset.more != null) H.more += 6; else return; homeNews($("#h-news")) };
  },
  show(el) {
    const L = LIVE?.ok ? Object.entries(LIVE.markets) : [];
    const near = L.map(([m, v]) => { const q = v.levels.t55, mid = (v.bid + 0); return { m, v, up: q.high - mid, dn: mid - q.low } }).sort((a, b) => Math.min(a.up, a.dn) / a.v.atr - Math.min(b.up, b.dn) / b.v.atr);
    put($("#h-mk"), html`<header><h2>Markets, nearest to a 55-hour breakout first</h2><span class="mut sm">ATR is the usual hourly move</span></header>
      ${near.length ? html`<div class="scroll"><table><tr><th>Market</th><th class="num">Price</th><th class="num">Today</th><th>Last 3 days</th><th>Sell level to buy level</th><th>Nearest level</th></tr>
      ${near.map(({ m, v, up, dn }) => { const c = (v.bid / v.prev - 1) * 100, q = v.levels.t55, g = Math.min(up, dn); return html`<tr class="pick" data-m="${m}"><td><b>${mname(m)}</b></td><td class="num">${px(v.bid, m)}</td><td class="num ${cls(c)}">${sg(c, 2, "%")}</td><td>${spark(v.spark)}</td>
        <td><div class="rng" title="${px(q.low, m)} to ${px(q.high, m)}"><i style="left:${Math.max(0, Math.min(100, (v.bid - q.low) / (q.high - q.low) * 100))}%"></i></div></td>
        <td>${g <= 0 ? html`<b class="acc">${up <= 0 ? "Above the buy level" : "Below the sell level"}</b>` : html`${up < dn ? "Buy above" : "Sell below"} ${px(up < dn ? q.high : q.low, m)}, <span class="mut">${nf(g / v.atr, 1)} ATR away</span>`}</td></tr>` })}</table></div>`
        : html`<div class="empty">${LIVE ? LIVE.why : "Looking for MetaTrader."}</div>`}`);
    homeNews($("#h-news"));
    homeDays($("#h-day"));
    const pos = LIVE?.positions || [];
    put($("#h-bots"), html`<header><h2>Bots and open trades</h2><button class="lk sm" data-go="bots">Details</button></header>
      ${(BOTS || []).map(b => html`<div class="row" style="justify-content:space-between;padding:4px 0"><span>${b.name}</span>${botState(b)}</div>`)}
      ${pos.length ? html`<table style="margin-top:8px">${pos.map(p => html`<tr><td>${mname(p.market)}</td><td>${p.d > 0 ? "Buy" : "Sell"} ${p.volume}</td><td class="num">${px(p.open, p.market)}</td><td class="num ${cls(p.profit)}">${sg(p.profit, 2, "")}</td></tr>`)}</table>` : html`<p class="mut" style="margin-top:8px">${LIVE?.ok ? "No open trades." : "Open trades show here when MetaTrader is open."}</p>`}
      ${LIVE?.account ? html`<p class="mut sm" style="margin-top:8px">${LIVE.account.demo ? "Demo" : "LIVE"} account, equity ${nf(LIVE.account.equity, 2)} ${LIVE.account.currency}</p>` : ""}`);
    const ev = (NEWS?.calendar || []).filter(c => c.at > Date.now() / 1000 - 900 && (c.impact === "High" || c.country === "USD" && c.impact === "Medium")).slice(0, 6);
    put($("#h-cal"), html`<header><h2>Next events</h2><button class="lk sm" data-go="news">All events</button></header>${ev.length ? html`<table>${ev.map(eventRow)}</table>` : html`<div class="empty">${NEWS?.cal_ok ? "Nothing big left this week." : "The calendar hasn't loaded."}</div>`}`);
    put($("#h-tests"), html`<header><h2>Latest tests</h2><button class="lk sm" data-go="lab">New test</button></header>${S.results.length ? html`<table>${S.results.slice(0, 6).map(r => html`<tr class="pick" data-r="${r.id}"><td>${r.name}<br><span class="mut sm">${r.markets.map(mname).join(", ")}, ${r.tf}</span></td><td class="num ${cls(r.avg)}">${sg(r.avg)}</td><td>${badge(r)}</td></tr>`)}</table>` : html`<div class="empty">No tests yet.<br><button data-go="lab">Run your first test</button></div>`}`);
  }
};
const badge = r => r.unseen ? (r.unseen.ok ? html`<span class="tag up">Held up</span>` : html`<span class="tag dn">Failed unseen</span>`) : r.ok ? html`<span class="tag acc">Passes so far</span>` : r.avg > 0 ? html`<span class="tag">Not proven</span>` : html`<span class="tag dn">Loses</span>`;
const eventRow = c => html`<tr title="${c.title}"><td><span class="imp ${c.impact}" title="${c.impact} impact"></span></td><td class="mut">${c.country}</td><td>${c.title}</td><td class="num">${new Date(c.at * 1000).toLocaleDateString("en-GB", { weekday: "short" })} ${hm(c.at)}</td><td class="num ${c.at * 1000 - Date.now() < 36e5 && c.at * 1000 > Date.now() ? "acc" : "mut"}">${until(c.at)}</td></tr>`;
const H = { tab: mem.get("homeNews", "all"), more: 0, drawn: "" };
const WAYS = { 1: ["up", "\u25b2", "tends to rise"], "-1": ["dn", "\u25bc", "tends to fall"], 0: ["mut", "\u25c6", "could go either way"] };
const effect = say => html`<div class="fx">${Object.entries(say.move).map(([m, d]) => html`<span><b>${mname(m)}</b> <span class="${WAYS[d][0]}">${WAYS[d][1]} ${WAYS[d][2]}</span></span>`)}</div>`;
const title = x => x.link ? html`<a href="${x.link}" target="_blank" rel="noopener noreferrer">${x.title}</a>` : html`<b>${x.title}</b>`;
const when = x => x.day ? (x.day === new Date().toISOString().slice(0, 10) ? "today" : new Date(x.day).toLocaleDateString("en-GB", { day: "numeric", month: "short" })) : ago(x.at);
const headline = x => html`<div class="item">${title(x)}<div class="row sm mut" style="margin-top:3px"><span>${x.source}</span><span>${when(x)}</span>${x.topics.map(t => html`<span class="tag">${S.topics[t]?.name}</span>`)}</div>${x.say ? html`${effect(x.say)}<p class="why">${x.say.why}</p>` : ""}</div>`;
const isBreaking = x => x.say?.big && !x.day && Date.now() / 1000 - x.at < 7200;
// headlines with the same cause are one story, so the explanation shows once with the other headlines under it
function stories(list, m) {
  const by = new Map();
  for (const x of list) { const k = x.say.key + (m ? x.say.move[m] : JSON.stringify(x.say.move)); if (by.has(k)) by.get(k).push(x); else by.set(k, [x]) }
  return [...by.values()].map(g => m ? [...g.filter(x => x.say.about.includes(m)), ...g.filter(x => !x.say.about.includes(m))] : g);
}
function homeNews(el) {
  const key = [H.tab, H.more, NEWS?.at, NEWS?.items?.length, Math.floor(Date.now() / 60000)].join();
  if (H.drawn === key) return;             // home redraws every 3 seconds, this part only when something changed
  H.drawn = key;
  const m = H.tab === "all" ? "" : H.tab, name = m && mname(m);
  const says = x => m ? html`<div class="fx"><span><b>${name}</b> <span class="${WAYS[x.say.move[m]][0]}">${WAYS[x.say.move[m]][1]} ${WAYS[x.say.move[m]][2]}</span></span></div><p class="why">${x.say.each[m]}</p>` : html`${effect(x.say)}<p class="why">${x.say.why}</p>`;
  const story = ([x, ...rest]) => html`<article class="story"><h3>${x.say.name}</h3>${title(x)} <span class="mut sm">${x.source}, ${when(x)}</span>${says(x)}
      ${rest.length ? html`<ul class="also sm">${rest.slice(0, 3).map(r => html`<li>${title(r)} <span class="mut">${r.source}, ${when(r)}</span></li>`)}</ul>${rest.length > 3 ? html`<p class="mut sm">and ${rest.length - 3} more like this</p>` : ""}` : ""}</article>`;
  const fit = (NEWS?.items || []).filter(x => x.say && (!m || m in x.say.move) && Date.now() / 1000 - x.at < 3 * 86400);
  const hot = fit.filter(isBreaking).slice(0, 3), all = stories(fit.filter(x => !hot.includes(x)), m);
  // on a market's tab, stories about that market come first and wider news that also moves it goes underneath
  const own = m ? all.filter(g => g[0].say.about.includes(m)) : all, wide = m ? all.filter(g => !g[0].say.about.includes(m)) : [];
  const show = own.slice(0, 6 + H.more), also = wide.slice(0, 3 + H.more);
  put(el, html`<header><h2>News that moves ${name || "your markets"}</h2><div class="row">${seg("hn", [["all", "All"], ["gold", "Gold"], ["btc", "Bitcoin"], ["brent", "Brent"]], H.tab)}<button class="lk sm" data-go="news" data-tp="${m}">All news</button></div></header>
    <section class="hot ${hot.length ? "on" : ""}" aria-label="Breaking news"><h3>Breaking</h3>${hot.length ? hot.map(x => html`<div>${title(x)} <span class="mut sm">${x.source}, ${when(x)}</span>${says(x)}</div>`) : html`<span class="mut">Nothing big${m ? " for " + name : ""} in the last 2 hours.</span>`}</section>
    ${show.length ? show.map(story) : html`<div class="empty">${m && fit.length ? `No headlines about ${name} itself in the last 3 days.` : newsWhy()}</div>`}
    ${also.length ? html`<h3 class="wide">Wider news that also moves ${name}</h3>${also.map(story)}` : ""}
    ${own.length > show.length || wide.length > also.length ? html`<button data-more>Show more</button>` : ""}
    <p class="mut sm" style="margin-top:10px">Effects come from fixed rules that read the words of each headline. They say what usually happens, not what will happen, and the price may have moved already.</p>`);
}
const newsWhy = () => !NEWS ? "Loading the news." : Object.values(NEWS.feeds || {}).some(f => !f.error) ? "No matching headlines right now." : "No news source answered. Check your internet connection.";
const botState = b => b.run == null ? html`<span class="mut"><span class="dot"></span>Can't tell</span>` : b.run.copies > 1 ? html`<span class="dn"><span class="dot bad"></span>${b.run.copies} copies running</span>` : b.run.copies ? html`<span><span class="dot ok"></span>Running${b.run.dry ? ", dry run" : ""}</span>` : html`<span class="mut"><span class="dot"></span>Not running</span>`;

// ------------------------------------------------------------------ charts
const LINES = [["t55", "55-candle range", ["highest:55", "lowest:55"], "#ffae42"], ["t24", "24-candle range", ["highest:24", "lowest:24"], "#8f7be0"], ["avg", "50 and 200 averages", ["sma:50", "sma:200"], "#4a90d0"], ["bb", "Bollinger bands", ["bbu:20", "bbl:20"], "#4fa79a"]];
const CH = Object.assign({ m: "gold", tf: "H1", on: ["t55"], res: "" }, mem.get("chart", {}));
AREA.charts = {
  build(el) {
    put(el, html`<div class="head" id="c-bar"></div><div class="pan"><div class="read" id="c-read"></div><div id="chart"></div></div><p class="mut sm" id="c-note" style="margin-top:8px"></p>`);
    CH.chart = LC.createChart($("#chart"), chartLook());
    CH.candles = CH.chart.addSeries(LC.CandlestickSeries, { upColor: css("--up"), downColor: css("--dn"), wickUpColor: css("--up"), wickDownColor: css("--dn"), borderVisible: false });
    CH.marks = LC.createSeriesMarkers(CH.candles, []); CH.lines = [];
    CH.chart.subscribeCrosshairMove(p => { const c = p.seriesData?.get(CH.candles) || CH.last; if (c) readout(c) });
    el.onclick = e => { const b = e.target.closest("button"); if (!b) return; const d = b.dataset; if (d.cm) CH.m = d.cm; else if (d.ctf) CH.tf = d.ctf; else if (d.ln) CH.on = CH.on.includes(d.ln) ? CH.on.filter(x => x !== d.ln) : [...CH.on, d.ln]; else if (d.now != null) { } else return; CH.end = null; CH.focus = null; this.show(el) };
    el.onchange = e => { if (e.target.id === "c-res") { CH.res = e.target.value; this.show(el) } };
  },
  show: guard(async function (el, a) {
    if (a) { Object.assign(CH, { end: null, focus: null }, a) }
    if (!S.markets[CH.m]) CH.m = "gold";
    mem.set("chart", { m: CH.m, tf: CH.tf, on: CH.on });
    const rs = S.results.filter(r => r.markets.includes(CH.m));
    put($("#c-bar"), html`${seg("cm", Object.entries(S.markets).map(([k, v]) => [k, v.name]), CH.m)}${seg("ctf", S.tfs.map(t => [t, t]), CH.tf)}<div class="row">${LINES.map(l => html`<button data-ln="${l[0]}" aria-pressed="${CH.on.includes(l[0])}">${l[1]}</button>`)}</div>
      <label class="row">Trades from <select id="c-res"><option value="">no test</option>${rs.map(r => html`<option value="${r.id}" ${r.id === CH.res ? new Raw("selected") : ""}>${r.name}, ${r.tf}, ${ago(r.made)}</option>`)}</select></label>${CH.end ? html`<button data-now>Back to now</button>` : ""}`);
    const key = CH.key = `${CH.m}|${CH.tf}|${CH.end}|${CH.on}|${CH.res}`;
    const want = CH.on.flatMap(k => LINES.find(l => l[0] === k)?.[2] || []);
    const d = await api(`bars?m=${CH.m}&tf=${CH.tf}&n=2500&lines=${want}${CH.end ? "&end=" + CH.end : ""}`);
    if (key !== CH.key) return;
    const dig = S.markets[CH.m].digits; CH.candles.applyOptions({ priceFormat: { type: "price", precision: dig, minMove: 10 ** -dig } });
    CH.candles.setData(d.rows.map(r => ({ time: r[0], open: r[1], high: r[2], low: r[3], close: r[4] })));
    CH.lines.forEach(s => CH.chart.removeSeries(s));
    CH.lines = want.map(w => { const l = LINES.find(l => l[2].includes(w)), s = CH.chart.addSeries(LC.LineSeries, { color: l[3], lineWidth: 1, lineStyle: w === "sma:200" ? 2 : 0, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: false }); s.setData(d.rows.map((r, i) => d.lines[w]?.[i] == null ? { time: r[0] } : { time: r[0], value: d.lines[w][i] })); return s });
    CH.last = d.rows.length ? { open: d.rows.at(-1)[1], high: d.rows.at(-1)[2], low: d.rows.at(-1)[3], close: d.rows.at(-1)[4], time: d.rows.at(-1)[0] } : null;
    if (CH.last) readout(CH.last); else $("#c-read").textContent = "";
    CH.live = d.src === "live" && !CH.end;
    put($("#c-note"), d.src === "none" ? html`There are no ${mname(CH.m)} prices yet. Open MetaTrader, or press Update prices in Settings.` : `Times are broker server time, the same as in MetaTrader. ${d.src === "live" ? "Live from MetaTrader." : "Stored prices, ending " + (CH.last ? stampS(CH.last.time) : "") + "."}`);
    let mk = [];
    if (CH.res) { const r = await getResult(CH.res), a0 = d.rows[0]?.[0] ?? 0, a1 = d.rows.at(-1)?.[0] ?? 0, T = d.rows.map(r => r[0]);
      const snap = t => { let lo = 0, hi = T.length - 1; while (lo < hi) { const m = (lo + hi + 1) >> 1; T[m] <= t ? lo = m : hi = m - 1 } return T[lo] };
      for (const t of allTrades(r)) if (t[8] === CH.m && t[1] >= a0 && t[0] <= a1) { const up = t[2] > 0; if (t[0] >= a0) mk.push({ time: snap(t[0]), position: up ? "belowBar" : "aboveBar", shape: up ? "arrowUp" : "arrowDown", color: css("--acc"), text: up ? "Buy" : "Sell" }); if (t[1] <= a1 + 86400) mk.push({ time: snap(t[1]), position: up ? "aboveBar" : "belowBar", shape: "circle", color: t[6] > 0 ? css("--up") : css("--dn"), text: sg(t[6], 1) }) }
      mk.sort((a, b) => a.time - b.time) }
    CH.marks.setMarkers(mk);
    const n = d.rows.length;
    if (CH.focus) { const i0 = d.rows.findIndex(r => r[0] >= CH.focus[0]), i1 = d.rows.findIndex(r => r[0] >= CH.focus[1]); CH.chart.timeScale().setVisibleLogicalRange({ from: Math.max(0, i0 - 40), to: (i1 < 0 ? n : i1) + 25 }) }
    else if (key.split("|").slice(0, 3).join() !== CH.view) CH.chart.timeScale().setVisibleLogicalRange({ from: n - 160, to: n + 5 });
    CH.view = key.split("|").slice(0, 3).join();
  }),
  tick: guard(async () => {
    if (!CH.live || CH.end) return; const key = CH.key, d = await api(`bars?m=${CH.m}&tf=${CH.tf}&n=2`);
    if (key !== CH.key || d.src !== "live") return;
    for (const r of d.rows) if (!CH.last || r[0] >= CH.last.time) CH.candles.update(CH.last = { time: r[0], open: r[1], high: r[2], low: r[3], close: r[4] });
  })
};
const readout = c => { const x = (c.close / c.open - 1) * 100; put($("#c-read"), html`<b>${mname(CH.m)}</b> ${CH.tf}  ${stampS(c.time)}  O ${px(c.open, CH.m)}  H ${px(c.high, CH.m)}  L ${px(c.low, CH.m)}  C ${px(c.close, CH.m)}  <span class="${cls(x)}">${sg(x, 2, "%")}</span>`) };

// ------------------------------------------------------------------ the test lab
const val = v => ({ ind: "value", v }), ind = (k, n) => ({ ind: k, n: n ?? S.inds.find(i => i.id === k).d, ago: 0 });
const blank = () => ({ name: "My new strategy", note: "", side: "both", atr_n: 20, entry: { type: "break", bars: 20 }, rules: [], exits: { stop_atr: 2, target_r: 2, trail_atr: 0, breakeven_r: 0, max_bars: 0, flip: false, rules: [] }, adds: { units: 1, every_atr: .5 }, hours: null });
const today = () => new Date().toLocaleDateString("en-CA");
const T0 = () => ({ markets: ["gold"], tf: "H1", start: "2020-01-01", split: "2025-01-01", end: today(), cost: 1 });
let LAB = null;
const fill = s => { const b = blank(); return { ...b, ...s, entry: { ...b.entry, ...s.entry }, exits: { ...b.exits, target_r: 0, ...s.exits }, adds: { ...b.adds, ...s.adds }, rules: s.rules || [] } };
function openStrategy(id) {
  const p = S.presets.find(p => p.id === id), s = S.strategies[id];
  const src = s || p; if (!src) return;
  LAB = { id: s ? id : "", key: id, spec: structuredClone(fill(src.spec)), test: { ...T0(), ...(src.test || {}), end: today() }, res: null, dirty: false };
  if (LAB.test.split >= LAB.test.end) LAB.test.split = T0().split;
  const last = S.results.find(r => r.strategy === (s ? id : "start-" + id)); if (last) LAB.res = last.id;
}
const labKey = () => LAB.id || (LAB.key === "new" ? LAB.tmp ||= "new-" + Math.random().toString(36).slice(2, 10) : "start-" + LAB.key);
AREA.lab = {
  build(el) {
    LAB = mem.get("lab", null);
    if (!LAB?.spec || LAB.id && !S.strategies[LAB.id]) openStrategy("turtle55"); else { LAB.spec = fill(LAB.spec); LAB.test = { ...T0(), ...LAB.test, end: today() }; if (!S.results.some(r => r.id === LAB.res)) LAB.res = null }
    put(el, html`<div class="grid lab"><section class="pan" id="l-list"></section><section class="pan" id="l-form"></section><div class="col"><section class="pan" id="l-test"></section><section class="pan" id="l-out"></section></div></div>`);
    $("#l-list").onclick = async e => {
      const b = e.target.closest("button"); if (!b) return;
      if (b.dataset.s === undefined && !b.dataset.do) return;
      if (b.dataset.do === "import") { const r = await ask(html`<h2>Paste a strategy</h2><p class="mut">Describe an idea to Claude in your project and ask for "a desk strategy". Paste what you get here.</p><textarea aria-label="Strategy text" placeholder='{"name": "..."}'></textarea>`, [["", "Cancel"], ["ok", "Add it", "go"]]);
        if (r.v !== "ok") return; try { const s = await api("check", { spec: JSON.parse(r.text.replace(/^[^{]*|[^}]*$/g, "")) }); LAB = { id: "", key: "new", spec: fill(s), test: T0(), res: null, dirty: true } } catch (x) { return toast(x instanceof SyntaxError ? "That text isn't a complete strategy. Copy everything from the first { to the last }." : x.message) } return this.show(el) }
      if (LAB.dirty) { const r = await ask(html`<h2>Leave without saving?</h2><p>Your changes to "${LAB.spec.name}" aren't saved.</p>`, [["", "Stay"], ["go", "Leave"], ["save", "Save first", "go"]]); if (!r.v) return; if (r.v === "save" && !await saveLab()) return }
      if (b.dataset.do === "new") LAB = { id: "", key: "new", spec: blank(), test: T0(), res: null, dirty: true }; else openStrategy(b.dataset.s);
      this.show(el);
    };
    const f = $("#l-form");
    f.oninput = e => labInput(e, false); f.onchange = e => labInput(e, true);
    f.onclick = guard(async e => {
      const b = e.target.closest("button"); if (!b) return; const d = b.dataset, s = LAB.spec;
      if (d.add) { (d.add === "in" ? s.rules : s.exits.rules).push({ a: ind("close"), op: ">", b: ind("sma") }); changed(); return drawForm() }
      if (d.del) { const [w, i] = d.del.split("-"); (w === "in" ? s.rules : s.exits.rules).splice(+i, 1); changed(); return drawForm() }
      if (d.do === "save") { if (await saveLab()) { this.show(el); toast("Saved.") } }
      if (d.do === "copy") { LAB = { ...LAB, id: "", key: "new", tmp: null, res: null, dirty: true, spec: { ...structuredClone(s), name: s.name + " copy" } }; this.show(el); toast("This is a copy. Change it and save it.") }
      if (d.do === "text") { await navigator.clipboard.writeText(JSON.stringify(s, null, 1)); toast("Copied. You can paste it to Claude to talk it through.") }
      if (d.do === "drop") { const r = await ask(html`<h2>Delete "${s.name}"?</h2><p>Its test results stay in Results.</p>`, [["", "Keep it"], ["go", "Delete"]]); if (r.v) { await api("strategy-delete", { id: LAB.id }); delete S.strategies[LAB.id]; openStrategy("turtle55"); this.show(el) } }
    });
    $("#l-test").onclick = guard(async e => {
      const b = e.target.closest("button"); if (!b) return; const t = LAB.test;
      if (b.dataset.tm) t.markets = t.markets.includes(b.dataset.tm) ? t.markets.filter(x => x !== b.dataset.tm) : [...t.markets, b.dataset.tm];
      else if (b.dataset.ttf) t.tf = b.dataset.ttf; else if (b.dataset.do === "run") return runTest(el); else return;
      changed(false); drawTest();
    });
    $("#l-test").onchange = e => { const k = e.target.dataset.t; if (k) { LAB.test[k] = k === "cost" ? +e.target.value : e.target.value; changed(false); drawTest() } };
  },
  show(el, a) {
    if (a?.open) openStrategy(a.open);
    if (a?.spec) LAB = { id: "", key: "new", spec: fill(structuredClone(a.spec)), test: { ...T0(), ...a.test }, res: a.res || null, dirty: true };
    drawList(); drawForm(); drawTest(); drawOut();
  }
};
const changed = (d = true) => { if (d) LAB.dirty = true; mem.set("lab", { ...LAB, res: LAB.res }); const w = $("#l-words"); if (w) put(w, words(LAB.spec)); const b = $("#l-dirty"); if (b) b.hidden = !LAB.dirty };
async function saveLab() { try { const old = labKey(), x = await api("strategy", { id: LAB.id || (LAB.key === "new" ? old : ""), spec: LAB.spec, test: LAB.test }); S.strategies[x.id] = x; Object.assign(LAB, { id: x.id, key: x.id, spec: fill(x.spec), dirty: false }); changed(false); return true } catch (e) { toast(e.message); return false } }
function drawList() {
  const mine = Object.values(S.strategies).sort((a, b) => b.saved - a.saved), row = (id, n) => html`<button data-s="${id}" class="${LAB.key === id ? "on" : ""}">${n}</button>`;
  put($("#l-list"), html`<div class="row"><button class="go" data-do="new">New strategy</button><button data-do="import">Paste one</button></div><h3>Mine</h3><div class="list">${LAB.key === "new" ? html`<button class="on">${LAB.spec.name}</button>` : ""}${mine.map(s => row(s.id, s.spec.name))}${!mine.length && LAB.key !== "new" ? html`<p class="mut sm">Nothing saved yet. Open a starter below and change it.</p>` : ""}</div><h3>Starters</h3><div class="list">${S.presets.map(p => row(p.id, p.spec.name))}</div>`);
}
const opt = (v, t, c) => html`<option value="${v}" ${v === c ? new Raw("selected") : ""}>${t}</option>`;
function sidePick(path, x, canValue) {
  const i = S.inds.find(i => i.id === x.ind);
  return html`<select data-c="${path}.ind" aria-label="What to compare">${canValue ? opt("value", "a number", x.ind) : ""}${S.inds.map(i => opt(i.id, i.name, x.ind))}</select>${x.ind === "value" ? html`<input type="number" step="any" data-c="${path}.v" value="${x.v}" aria-label="Number">` : html`${i.n ? html`<input type="number" min="1" data-c="${path}.n" value="${x.n}" aria-label="Length" title="Length, in candles">` : ""}<select data-c="${path}.ago" aria-label="Which candle">${opt(0, "now", x.ago || 0)}${[1, 2, 3, 5, 10].map(n => opt(n, n === 1 ? "1 candle ago" : n + " candles ago", x.ago || 0))}</select>`}`;
}
const conds = (w, rs) => html`${rs.map((r, i) => html`<div class="cond">${sidePick(`${w}.${i}.a`, r.a)}<select data-c="${w}.${i}.op" aria-label="Comparison">${Object.entries(S.ops).map(([k, t]) => opt(k, t, r.op))}</select>${sidePick(`${w}.${i}.b`, r.b, true)}<button class="x" data-del="${w}-${i}" aria-label="Remove this condition">Remove</button></div>`)}<button data-add="${w}">Add a condition</button>`;
const num = (k, v, u, step = "any") => html`<span class="row"><input type="number" step="${step}" min="0" data-f="${k}" value="${v}" aria-label="${u}"><span class="mut">${u}</span></span>`;
function drawForm() {
  const s = LAB.spec, x = s.exits;
  put($("#l-form"), html`<div class="row" style="margin-bottom:8px"><input data-f="name" value="${s.name}" maxlength="80" aria-label="Strategy name" style="flex:1;font-size:17px;font-weight:600"><button class="go" data-do="save">${LAB.id ? "Save" : "Save as mine"}</button></div><p id="l-dirty" class="acc sm" ${LAB.dirty ? "" : new Raw("hidden")}>Not saved yet</p>
    <h3>When to get in</h3>
    <label class="fld"><span>Trade</span><select data-f="side">${opt("both", "Buys, and sells as the mirror image", s.side)}${opt("buy", "Buys only", s.side)}${opt("sell", "Sells only (mirror image of the rules)", s.side)}</select></label>
    <label class="fld"><span>Enter</span><select data-f="entry.type">${opt("break", "The moment price breaks a range", s.entry.type)}${opt("rules", "At the next candle, when conditions are true", s.entry.type)}</select></label>
    ${s.entry.type === "break" ? html`<label class="fld"><span>Range to break</span>${num("entry.bars", s.entry.bars, "candles, highest high or lowest low", 1)}</label>` : ""}
    <p class="mut sm" style="margin:8px 0 6px">${s.entry.type === "break" ? "Only if all of these are true (optional). Write them for buys." : "All of these must be true. Write them for buys. Sells use the mirror image."}</p>${conds("in", s.rules)}
    <label class="fld"><span>Only enter between</span><span class="row"><input type="checkbox" data-f="hours.on" ${s.hours ? new Raw("checked") : ""} aria-label="Limit the hours">${s.hours ? html`<input type="number" min="0" max="23" data-f="hours.0" value="${s.hours[0]}" aria-label="From hour"> and <input type="number" min="0" max="24" data-f="hours.1" value="${s.hours[1]}" aria-label="To hour"><span class="mut">o'clock, server time</span>` : html`<span class="mut">any hour</span>`}</span></label>
    <h3>When to get out</h3>
    <label class="fld"><span>Stop-loss</span>${num("exits.stop_atr", x.stop_atr, "ATR from the entry. This is 1R.")}</label>
    <label class="fld"><span>Target</span>${num("exits.target_r", x.target_r, "R of profit (0 for none)")}</label>
    <label class="fld"><span>Trailing stop</span>${num("exits.trail_atr", x.trail_atr, "ATR behind the best price (0 for none)")}</label>
    <label class="fld"><span>Break-even</span>${num("exits.breakeven_r", x.breakeven_r, "R of profit moves the stop to entry (0 for none)")}</label>
    <label class="fld"><span>Time limit</span>${num("exits.max_bars", x.max_bars, "candles (0 for none)", 1)}</label>
    <label class="fld"><span>Opposite signal</span><span class="row"><input type="checkbox" data-f="exits.flip" ${x.flip ? new Raw("checked") : ""}> closes the trade</span></label>
    <p class="mut sm" style="margin:8px 0 6px">Or leave when all of these are true (optional)</p>${conds("out", x.rules)}
    <h3>Adding to winners</h3>
    <label class="fld"><span>Most units</span>${num("adds.units", s.adds.units, "(1 means never add)", 1)}</label>
    ${s.adds.units > 1 ? html`<label class="fld"><span>Add one every</span>${num("adds.every_atr", s.adds.every_atr, "ATR in your favour")}</label>` : ""}
    <label class="fld"><span>ATR length</span>${num("atr_n", s.atr_n, "candles", 1)}</label>
    <div class="words"><b>In words</b><p id="l-words" style="margin-top:4px">${words(s)}</p></div>
    <h3>Your notes on this idea</h3><textarea data-f="note" rows="3" style="width:100%" aria-label="Notes">${s.note}</textarea>
    <div class="row" style="margin-top:10px"><button data-do="copy">Make a copy</button><button data-do="text">Copy as text</button>${LAB.id ? html`<button class="x" data-do="drop">Delete</button>` : ""}</div>`);
}
function labInput(e, done) {
  const t = e.target, s = LAB.spec, was = JSON.stringify(s); let v = t.type === "checkbox" ? t.checked : t.type === "number" ? (t.value === "" ? "" : +t.value) : t.value, again = false;
  if (t.dataset.f) {
    const k = t.dataset.f.split(".");
    if (k[0] === "hours") { if (k[1] === "on") { if (!done) return; s.hours = v ? [8, 18] : null; again = true } else s.hours[+k[1]] = v }
    else if (k.length === 1) s[k[0]] = v; else s[k[0]][k[1]] = v;
    again ||= done && ["entry.type", "adds.units"].includes(t.dataset.f);
  } else if (t.dataset.c) {
    const [w, i, sd, k] = t.dataset.c.split("."), r = (w === "in" ? s.rules : s.exits.rules)[+i];
    if (sd === "op") r.op = v; else if (k === "ind") { if (!done) return; r[sd] = v === "value" ? val(50) : ind(v); again = true } else r[sd][k] = k === "ago" ? +v : v;
  } else return;
  if (JSON.stringify(s) !== was) changed();
  if (again) drawForm();
}
const sideW = x => { if (x.ind === "value") return nf(x.v, Number.isInteger(x.v) ? 0 : 2); const i = S.inds.find(i => i.id === x.ind); return i.name.replace(/, 0.*$| \(.*\)$/, "").replace(/^(?!RSI|ATR|MACD|Boll)./, c => c.toLowerCase()) + (i.n ? ` (${x.n})` : "") + (x.ago ? ` ${x.ago} candle${x.ago > 1 ? "s" : ""} ago` : "") };
const condW = rs => rs.map(r => `the ${sideW(r.a)} ${S.ops[r.op]} ${r.b.ind === "value" ? "" : "the "}${sideW(r.b)}`).join(", and ");
function words(s) {
  const x = s.exits, sell = s.side === "sell", verb = sell ? "Sell" : "Buy";
  let t = s.entry.type === "break" ? `${verb} the moment price breaks ${sell ? "below the lowest low" : "above the highest high"} of the last ${s.entry.bars} candles${s.rules.length ? ", as long as " + condW(s.rules) + (sell ? " (turned upside down for sells)" : "") : ""}.` : `${verb} at the start of the next candle when ${condW(s.rules) || "(add a condition)"}${sell ? " (turned upside down for sells)" : ""}.`;
  if (s.side === "both") t += " Sells are the mirror image.";
  if (s.hours) t += ` Only enter from ${s.hours[0]}:00 to ${s.hours[1]}:00 server time.`;
  t += ` The first stop is ${x.stop_atr} ATR away, and that loss is 1R.`;
  const o = []; if (x.target_r) o.push(`take profit at ${x.target_r}R`); if (x.trail_atr) o.push(`trail the stop ${x.trail_atr} ATR behind the best price`); if (x.breakeven_r) o.push(`move the stop to the entry once ${x.breakeven_r}R ahead`); if (x.max_bars) o.push(`close after ${x.max_bars} candles`); if (x.flip) o.push("close when the opposite signal appears"); if (x.rules?.length) o.push(`close when ${condW(x.rules)}`);
  if (o.length) { const j = o.join("; "); t += " " + j[0].toUpperCase() + j.slice(1) + "." }
  if (s.adds.units > 1) t += ` Add a unit every ${s.adds.every_atr} ATR in your favour, up to ${s.adds.units}, and move the stop up to ${x.stop_atr} ATR from the newest one.`;
  return t;
}
function drawTest() {
  const t = LAB.test, tr = S.tries[labKey()], op = tr?.opened?.length;
  put($("#l-test"), html`<header><h2>Test it</h2><span class="mut sm">${tr?.tries ? `${tr.tries} version${tr.tries > 1 ? "s" : ""} tried${op ? `, unseen years opened ${op === 1 ? "once" : op + " times"}` : ""}` : "Not tested yet"}</span></header>
    <div class="fld"><span>Markets</span><div class="row">${Object.entries(S.markets).map(([k, v]) => html`<button data-tm="${k}" aria-pressed="${t.markets.includes(k)}" ${S.coverage[k] ? "" : new Raw('title="No prices yet: update them in Settings"')}>${v.name}</button>`)}</div></div>
    <div class="fld"><span>Candles</span>${seg("ttf", S.tfs.map(x => [x, x]), t.tf)}</div>
    <div class="fld"><span>Design years</span><span class="row"><input type="date" data-t="start" value="${t.start}" aria-label="Start"> to <input type="date" data-t="split" value="${t.split}" aria-label="Unseen from"></span></div>
    <div class="fld"><span>Unseen years</span><span class="row"><span class="mut">from there to</span><input type="date" data-t="end" value="${t.end}" aria-label="End"></span></div>
    <label class="fld"><span>Costs</span><select data-t="cost">${[[1, "Spread, commission and overnight fees"], [1.5, "1.5 times those costs"], [2, "Double those costs"], [0, "No costs (not realistic)"]].map(([v, n]) => opt(v, n, t.cost))}</select></label>
    <button class="go" data-do="run" style="margin-top:6px;width:100%">Run the test on the design years</button><div id="l-prog" style="margin-top:8px"></div>`);
}
const runTest = guard(async el => {
  const mine = LAB, r = await api("test", { spec: LAB.spec, ...LAB.test, strategy: labKey() }), b = $("#l-test [data-do=run]"); b.disabled = true;
  try { const o = await follow(r.job, $("#l-prog")); await reload(); mine.res = o.result; if (LAB === mine) { changed(false); drawTest(); drawOut() } } finally { const b = $("#l-test [data-do=run]"); if (b) b.disabled = false }
});
const drawOut = guard(async () => {
  const el = $("#l-out"), id = LAB.res; if (!id) return void put(el, html`<h2>Result</h2><div class="empty">Set up the rules, pick markets and dates, and run it. Only the design years are tested. The unseen years stay shut until you choose to open them, because you can only look at them for the first time once.</div>`);
  await showResult(el, id);
});

// ------------------------------------------------------------------ results
const RES = {}, getResult = async id => RES[id] ||= await api("result?id=" + id), allTrades = r => r.unseen ? [...r.design.trades, ...r.unseen.trades] : r.design.trades;
const curve = (tr, base = 0) => { const m = new Map(); let c = base; for (const t of tr) { c += t[6]; m.set(Math.floor(t[1] / 86400) * 86400, +c.toFixed(3)) } return [...m].map(([time, value]) => ({ time, value })) };
const bars = rows => { const mx = Math.max(0, ...rows.map(r => r.total)), mn = Math.min(0, ...rows.map(r => r.total)), w = mx - mn || 1, z = -mn / w * 100; return rows.map(r => html`<div class="bar"><span>${S.markets[r.k] ? mname(r.k) : r.k}</span><span class="t" style="--z:${z}%"><i style="left:${r.total < 0 ? z + r.total / w * 100 : z}%;width:${Math.abs(r.total) / w * 100}%;background:var(--${r.total < 0 ? "dn" : "up"})"></i></span><span class="num ${cls(r.total)}">${sg(r.total, 0)}</span><span class="num mut">${nf(r.n)} trades</span></div>`) };
const tiles = s => html`<div class="tiles">${[["Trades", nf(s.n)], ["Won", nf(s.win * 100) + "%"], ["Average trade", sg(s.avg), cls(s.avg)], ["Total", sg(s.total, 0), cls(s.total)], ["Average win ÷ loss", nf(s.payoff, 2)], ["Profit factor", nf(s.pf, 2)], ["Sharpe", nf(s.sharpe, 2)], ["Worst drop", "−" + nf(s.dd, 0) + "R"], ["Costs paid", nf(s.cost, 0) + "R"], ["Usual hold", s.hold < 7200 ? nf(s.hold / 60) + " min" : s.hold < 172800 ? nf(s.hold / 3600, 1) + " h" : nf(s.hold / 86400, 1) + " days"]].map(([k, v, c]) => html`<div><b class="${c || ""}">${v}</b><span>${k}</span></div>`)}</div>`;
async function showResult(el, id) {
  const token = el.token = {}, r = await getResult(id); if (el.token !== token) return;
  const q = r.q, d = r.design, s = d.score, u = r.unseen;
  put(el, html`<header><h2>${q.spec.name}</h2><span class="mut sm">${q.markets.map(mname).join(", ")}, ${q.tf} candles, ${dmy(q.start)} to ${dmy(q.split)}${q.cost !== 1 ? `, costs × ${q.cost}` : ""}</span></header>
    <p class="verdict">${r.verdict.text}</p>
    ${r.verdict.marks.length ? html`<div class="marks">${r.verdict.marks.map(m => html`<span class="${m.ok ? "up" : "dn"}">${m.ok ? "✓" : "✗"}</span><span>${m.k}</span><b class="num">${m.v}</b><span class="mut">needs ${m.need}</span>`)}</div>` : ""}
    ${s.n ? html`${tiles(s)}<p class="mut sm">R is what one unit loses at its first stop. ${s.total > 0 ? `Without the best ${s.top_n} trade${s.top_n > 1 ? "s" : ""} the total would be ${sg(s.top, 0)}. ` : ""}Risking 1% on every trade would have turned 100 into ${nf(100 * (1 + s.growth), 0)}, with a worst drop of ${nf(s.eq_dd * 100, 0)}%.</p><h3>Running total, in R</h3><div class="eq"></div>` : ""}
    ${u ? html`<div class="lock" style="border-style:solid"><p class="verdict">${u.text}</p><p class="mut">Unseen years, ${dmy(q.split)} to ${dmy(q.end)}. Opened ${ago(u.opened)}.</p>${u.score.n ? tiles(u.score) : ""}</div>` : html`<div class="lock"><b>Unseen years: ${dmy(q.split)} to ${dmy(q.end)}</b><p class="mut" style="margin:4px 0 8px">Still shut. Open them when you've stopped changing the rules. Once you've looked, they can't be unseen again for this strategy.</p><button data-k="unseen">Open the unseen years</button></div>`}
    ${s.n ? html`<h3>By year</h3>${bars(d.years)}${d.markets.length > 1 ? html`<h3>By market</h3>${bars(d.markets)}` : ""}<h3>Buys and sells</h3>${bars(d.sides)}<h3>How trades ended</h3>${bars(d.whys)}
    <h3>Harder checks</h3><div class="row"><button data-k="luck">Compare with random entries</button><button data-k="nudge">Nudge the numbers</button></div>
    ${r.checks.luck ? html`<p style="margin-top:8px">${r.checks.luck.text}</p>` : ""}${r.checks.nudge ? html`<p style="margin-top:8px">${r.checks.nudge.text}</p>${bars(r.checks.nudge.rows)}` : ""}` : ""}
    <div class="prg" style="margin-top:8px"></div>${r.notes.concat(u?.notes || []).length ? html`<h3>About the data</h3>${[...new Set(r.notes.concat(u?.notes || []))].map(n => html`<p class="mut sm">${n}</p>`)}` : ""}
    ${s.n ? html`<h3>Trades</h3><div class="tl"></div>` : ""}
    <div class="row" style="margin-top:12px"><button data-k="edit">Edit these rules</button>${s.n ? html`<button data-k="csv">Save trades as a spreadsheet</button>` : ""}<button class="x" data-k="del">Delete result</button></div>`);
  if (s.n) {
    const c = LC.createChart($(".eq", el), chartLook()); const a = curve(d.trades);
    c.addSeries(LC.BaselineSeries, { baseValue: { type: "price", price: 0 }, topLineColor: css("--up"), bottomLineColor: css("--dn"), topFillColor1: "#3dbb9030", topFillColor2: "#3dbb9004", bottomFillColor1: "#f26d7804", bottomFillColor2: "#f26d7830", lineWidth: 2, priceLineVisible: false, title: "Design" }).setData(a);
    if (u?.score.n) c.addSeries(LC.LineSeries, { color: css("--acc"), lineWidth: 2, priceLineVisible: false, title: "Unseen" }).setData(curve(u.trades, a.at(-1).value).filter(p => p.time >= a.at(-1).time));
    c.timeScale().fitContent();
    let page = 0; const all = allTrades(r).slice().reverse(), draw = () => put($(".tl", el), html`<div class="scroll"><table class="sm"><tr><th>Opened</th><th>Market</th><th>Side</th><th class="num">Entry</th><th class="num">Exit</th><th class="num">Result</th><th>Ended by</th></tr>${all.slice(page * 25, page * 25 + 25).map((t, i) => html`<tr class="pick" data-t="${page * 25 + i}" title="Show on the chart"><td>${stampS(t[0])}</td><td>${mname(t[8])}</td><td>${t[2] > 0 ? "Buy" : "Sell"}${t[3] > 1 ? " × " + t[3] : ""}</td><td class="num">${px(t[4], t[8])}</td><td class="num">${px(t[5], t[8])}</td><td class="num ${cls(t[6])}">${sg(t[6])}</td><td>${t[7]}</td></tr>`)}</table></div><div class="row" style="margin-top:8px"><button data-pg="-1" ${page ? "" : new Raw("disabled")}>Newer</button><span class="mut">Page ${page + 1} of ${Math.ceil(all.length / 25)}</span><button data-pg="1" ${(page + 1) * 25 < all.length ? "" : new Raw("disabled")}>Older</button></div>`);
    draw();
    $(".tl", el).onclick = e => { const p = e.target.closest("[data-pg]"), t = e.target.closest("[data-t]"); if (p) { page += +p.dataset.pg; draw() } else if (t) { const x = all[+t.dataset.t], sec = { M1: 60, M5: 300, M15: 900, M30: 1800, H1: 3600, H4: 14400, D1: 86400 }[q.tf]; go("charts", { m: x[8], tf: q.tf, res: id, end: x[1] + sec * 60, focus: [x[0], x[1]] }) } };
  }
  el.onclick = guard(async e => {
    const k = e.target.closest("[data-k]")?.dataset.k; if (!k) return;
    if (k === "edit") { if (S.strategies[q.strategy]) { openStrategy(q.strategy); LAB.spec = fill(structuredClone(q.spec)); LAB.res = id; LAB.dirty = JSON.stringify(S.strategies[q.strategy].spec) !== JSON.stringify(q.spec); return go("lab") } return go("lab", { spec: q.spec, res: id, test: { markets: q.markets, tf: q.tf, start: day(q.start), split: day(q.split), end: day(q.end), cost: q.cost } }) }
    if (k === "csv") { const rows = [["opened (server time)", "closed", "market", "side", "units", "entry", "exit", "result R", "best R", "ended by"], ...allTrades(r).map(t => [stampS(t[0]), stampS(t[1]), mname(t[8]), t[2] > 0 ? "buy" : "sell", t[3], t[4], t[5], t[6], t[9], t[7]])], a = document.createElement("a"); a.href = URL.createObjectURL(new Blob(["\ufeff" + rows.map(r => r.join(",")).join("\r\n")], { type: "text/csv" })); a.download = q.spec.name.replace(/[^\w ,-]/g, "") + " trades.csv"; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); return toast("Saved to your Downloads folder.") }
    if (k === "del") { const a = await ask(html`<h2>Delete this result?</h2><p>The count of versions you've tried stays, so later tests are still judged fairly.</p>`, [["", "Keep it"], ["go", "Delete"]]); if (!a.v) return; await api("result-delete", { id }); delete RES[id]; if (LAB?.res === id) LAB.res = null; await reload(); R.open = null; return go(here) }
    if (k === "unseen") { const n = S.tries[q.strategy]?.opened.filter(o => o.end > q.split).length, a = await ask(html`<h2>Open the unseen years?</h2><p>${n ? "You've already looked at these years with this strategy, so the answer won't count as unseen." : s.avg > 0 ? "This is your one honest look for this strategy. If you change the rules afterwards, these years won't be unseen any more." : "This strategy loses money on the design years, so there's little to learn here. It would be better to save the unseen years for a version that works."}</p>`, [["", "Not yet"], ["go", "Open them", "go"]]); if (!a.v) return }
    const j = await api(k, { id }); await follow(j.job, $(".prg", el)); delete RES[id]; await reload(); await showResult(el, id); if (here === "lab") drawTest();
  });
}
const R = { open: null, cmp: [], q: "" };
AREA.results = {
  build(el) {
    put(el, html`<div class="head"><h1>Results</h1><input id="r-q" placeholder="Filter by name or market" aria-label="Filter"><span class="mut" id="r-n"></span></div><div class="grid" id="r-grid" style="grid-template-columns:minmax(0,1fr) minmax(0,1fr)"><div class="col"><section class="pan" id="r-list"></section></div><div class="col"><section class="pan" id="r-cmp" hidden></section><section class="pan" id="r-one"></section></div></div>`);
    $("#r-q").oninput = e => { R.q = e.target.value.toLowerCase(); this.show(el) };
    $("#r-list").onclick = e => { const c = e.target.closest("input"), r = e.target.closest("tr[data-r]"); if (c) { R.cmp = c.checked ? [...R.cmp, c.value].slice(-6) : R.cmp.filter(x => x !== c.value); this.show(el) } else if (r) { R.open = r.dataset.r; this.show(el) } };
  },
  show: guard(async function (el, a) {
    if (a?.id) R.open = a.id;
    R.cmp = R.cmp.filter(id => S.results.some(r => r.id === id)); if (!S.results.some(r => r.id === R.open)) R.open = S.results[0]?.id;
    const rs = S.results.filter(r => (r.name + " " + r.markets.map(mname).join(" ") + " " + r.tf).toLowerCase().includes(R.q));
    $("#r-n").textContent = `${S.results.length} test${S.results.length === 1 ? "" : "s"}, ${S.results.filter(r => r.unseen?.ok).length} held up on unseen years`;
    put($("#r-list"), rs.length ? html`<div class="scroll"><table><tr><th title="Tick two or more to compare">Compare</th><th>Strategy</th><th class="num">Trades</th><th class="num">Average</th><th class="num">t</th><th class="num">Sharpe</th><th></th></tr>${rs.slice(0, 300).map(r => html`<tr class="pick" data-r="${r.id}"><td><input type="checkbox" value="${r.id}" ${R.cmp.includes(r.id) ? new Raw("checked") : ""} aria-label="Compare ${r.name}"></td><td class="${r.id === R.open ? "acc" : ""}">${r.name}<br><span class="mut sm">${r.markets.map(mname).join(", ")}, ${r.tf}, ${ago(r.made)}</span></td><td class="num">${nf(r.n)}</td><td class="num ${cls(r.avg)}">${sg(r.avg)}</td><td class="num">${nf(r.t, 1)}</td><td class="num">${nf(r.sharpe, 2)}</td><td>${badge(r)}</td></tr>`)}</table></div>` : html`<div class="empty">${S.results.length ? "Nothing matches." : "Tests you run in the Test lab are kept here."}</div>`);
    const box = $("#r-cmp"); box.hidden = R.cmp.length < 2;
    if (!box.hidden) { const col = ["#ffae42", "#4a90d0", "#d85a9a", "#3dbb90", "#8f7be0", "#c9c5bb"], full = await Promise.all(R.cmp.map(getResult)); put(box, html`<header><h2>Side by side, design years</h2><span class="mut sm">Running total in R</span></header>${full.map((r, i) => html`<div class="row sm"><span class="dot" style="background:${col[i]}"></span>${r.q.spec.name}, ${r.q.tf} <span class="mut">${sg(r.design.score.total, 0)} from ${nf(r.design.score.n)} trades</span></div>`)}<div class="eq" style="margin-top:8px"></div>`);
      const c = LC.createChart($(".eq", box), chartLook()); full.forEach((r, i) => c.addSeries(LC.LineSeries, { color: col[i], lineWidth: 2, priceLineVisible: false }).setData(curve(r.design.trades))); c.timeScale().fitContent() }
    if (R.open) await showResult($("#r-one"), R.open); else put($("#r-one"), html`<div class="empty">Pick a result to see it here.</div>`);
  })
};

// ------------------------------------------------------------------ news
const N = { topic: "", q: "", usd: true, fx: mem.get("newsFx", true) };
AREA.news = {
  build(el) {
    put(el, html`<div class="head"><h1>News</h1><input id="n-q" placeholder="Search headlines" aria-label="Search headlines"><button id="n-go">Refresh</button><span class="mut" id="n-at"></span></div><div class="row" id="n-top" style="margin-bottom:12px"></div><div class="grid news"><section class="pan" id="n-list"></section><section class="pan" id="n-cal"></section></div>`);
    $("#n-q").oninput = e => { N.q = e.target.value.toLowerCase(); this.show(el) };
    $("#n-go").onclick = guard(async () => { $("#n-go").disabled = true; try { NEWS = await api("news?force=1") } finally { $("#n-go").disabled = false } this.show(el) });
    $("#n-top").onclick = e => { const b = e.target.closest("button"); if (!b) return; if (b.dataset.fx != null) mem.set("newsFx", N.fx = !N.fx); else N.topic = b.dataset.tp; this.show(el) };
    $("#n-cal").onclick = e => { const b = e.target.closest("button"); if (b) { N.usd = b.dataset.cal === "usd"; this.show(el) } };
  },
  show(el, a) {
    if (a?.topic != null) N.topic = a.topic;
    const all = NEWS?.items || [], tp = S.topics[N.topic];
    put($("#n-top"), html`<button data-fx aria-pressed="${N.fx}">Only with an effect</button><button data-tp="" aria-pressed="${!N.topic}">Everything</button>${Object.entries(S.topics).map(([k, v]) => html`<button data-tp="${k}" aria-pressed="${N.topic === k}">${v.name}</button>`)}`);
    const it = all.filter(x => (!N.fx || x.say) && (!N.topic || x.topics.includes(N.topic) || x.say && N.topic in x.say.move) && (!N.q || (x.title + x.body).toLowerCase().includes(N.q))).slice(0, 120), bad = Object.entries(NEWS?.feeds || {}).filter(([, f]) => f.error).reduce((o, [k]) => { const n = k.split(",")[0]; o[n] = (o[n] || 0) + 1; return o }, {}), out = Object.entries(bad).map(([k, c]) => c > 1 ? `${k} (${c} pages)` : k);
    $("#n-at").textContent = NEWS ? `Updated ${ago(NEWS.at)}` + (out.length ? `. Not answering: ${out.join(", ")}` : "") : "Loading";
    put($("#n-list"), html`${tp?.why ? html`<p class="words" style="margin:0 0 8px">${tp.why}</p>` : ""}${it.length ? it.map(x => html`${headline(x)}`) : html`<div class="empty">${newsWhy()}</div>`}`);
    const cal = (NEWS?.calendar || []).filter(c => N.usd ? c.country === "USD" && c.impact !== "Low" || c.impact === "High" : c.impact !== "Holiday" || true); let last = "";
    put($("#n-cal"), html`<header><h2>This week's calendar</h2>${seg("cal", [["usd", "What moves gold"], ["all", "Everything"]], N.usd ? "usd" : "all")}</header><p class="mut sm">Your times. Red is high impact, amber is medium.</p>
      ${cal.length ? html`<div class="scroll"><table class="sm">${cal.map(c => { const d = new Date(c.at * 1000).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" }), h = d !== last ? html`<tr><td colspan="6" style="padding-top:12px"><b>${d}</b></td></tr>` : ""; last = d; return html`${h}<tr class="${c.at * 1000 < Date.now() ? "mut" : ""}"><td>${hm(c.at)}</td><td><span class="imp ${c.impact}" title="${c.impact}"></span></td><td>${c.country}</td><td>${c.title}</td><td class="num" title="Forecast">${c.forecast}</td><td class="num mut" title="Previous">${c.previous}</td></tr>` })}</table></div>` : html`<div class="empty">${NEWS?.cal_ok === false ? "The calendar didn't answer. The desk tries again every hour." : "Nothing to show."}</div>`}
      <p class="mut sm" style="margin-top:10px">In your news test, gold moved $11.73 in the first 5 minutes after big 08:30 New York releases, against $1.53 on quiet days. Following that move lost money. Calendar from Forex Factory, without results.</p>`);
  }
};

// ------------------------------------------------------------------ bots
AREA.bots = {
  build(el) { put(el, html`<div class="head"><h1>Bots</h1><span class="mut">This desk only watches. It can't start, stop or change a bot, or place a trade.</span></div><div class="grid" id="b-all"></div>`) },
  show() {
    if (!BOTS) return void put($("#b-all"), html`<div class="empty">Checking the bots.</div>`);
    put($("#b-all"), BOTS.map(b => { const cl = b.closed, sum = cl.reduce((a, c) => a + c.profit, 0), pos = (LIVE?.positions || []).filter(p => p.bot === b.id), cur = LIVE?.account?.currency || "";
      return html`<section class="pan"><header><h2>${b.name}</h2>${botState(b)}</header>
        <div class="scroll"><table><tr><th>Market</th><th class="num">Price</th><th class="num">Buys above</th><th class="num">Sells below</th><th>Now</th><th class="num">Stop</th><th class="num">Open profit</th></tr>${["gold", "btc", "brent"].map(m => { const v = LIVE?.markets?.[m], q = v?.levels[b.id], p = pos.filter(x => x.market === m), st = b.states[m]; return html`<tr><td>${mname(m)}</td><td class="num">${v ? px(v.bid, m) : "–"}</td><td class="num">${q ? px(q.high, m) : "–"}</td><td class="num">${q ? px(q.low, m) : "–"}</td><td>${p.length ? `${p[0].d > 0 ? "Buy" : "Sell"}, ${p.length} unit${p.length > 1 ? "s" : ""}` : LIVE?.ok ? "Waiting" : st ? (st.dir ? `${st.dir > 0 ? "Buy" : "Sell"}, ${st.units} units (last saved)` : "Waiting (last saved)") : "–"}</td><td class="num">${p.length ? px(p[0].sl, m) : "–"}</td><td class="num ${cls(p.reduce((a, x) => a + x.profit, 0))}">${p.length ? sg(p.reduce((a, x) => a + x.profit, 0), 2, "") : "–"}</td></tr>` })}</table></div>
        <h3>Finished trades</h3>${cl.length ? html`<p>${cl.length} unit${cl.length > 1 ? "s" : ""} closed, ${cl.filter(c => c.profit > 0).length} in profit, <b class="${cls(sum)}">${sg(sum, 2, " " + cur)}</b> after fees.${cl.length < 100 ? " That's too few to judge the system." : ""}</p>` : html`<p class="mut">${LIVE?.ok ? "None yet." : "These show when MetaTrader is open."}</p>`}
        <h3>What it has done</h3>${b.log.length ? html`<div class="scroll" style="max-height:300px"><table class="sm"><tr><th>Time</th><th>Market</th><th>Event</th><th class="num">Size</th><th class="num">Price</th><th class="num">Stop</th><th>Note</th></tr>${b.log.map(l => html`<tr><td>${l.time}</td><td>${l.symbol}</td><td>${l.event}${l.side ? " " + l.side : ""}${l.dry === "True" ? " (dry run)" : ""}</td><td class="num">${l.volume}</td><td class="num">${l.price}</td><td class="num">${l.stop}</td><td class="mut">${l.note}</td></tr>`)}</table></div>` : html`<p class="mut">${S.repo ? "Nothing in its log yet." : "The gold-ontology folder isn't next to the desk's folder, so its log can't be read."}</p>`}</section>` }));
  }
};

// ------------------------------------------------------------------ research
AREA.research = {
  build(el) { el.onclick = e => { if (e.target.closest("[data-rec]")) go("record") } },
  show(el) {
    const q = S.research, tested = q.drivers.filter(d => d.since != null).sort((a, b) => Math.abs(b.since) - Math.abs(a.since)), un = q.drivers.filter(d => d.since == null);
    const bar = (v, c) => html`<span class="t" style="position:relative;display:block;height:9px;margin:2px 0"><i style="position:absolute;height:9px;border-radius:2px;left:${v < 0 ? 50 + v * 100 : 50}%;width:${Math.abs(v) * 100}%;background:${c}"></i></span>`;
    put(el, html`<div class="head"><h1>Research</h1><span class="mut">From gold ontology ${q.version}, ${q.asof}</span></div><div class="grid home"><section class="pan"><header><h2>Everything tested so far</h2></header><p>All systems, ranked from best to worst with their checks and charts, are in the Track record.</p><p style="margin-top:10px"><button data-rec>Open the Track record</button></p></section>
      <div class="col"><section class="pan"><header><h2>What moves with gold, week by week</h2></header><p class="mut sm"><span class="dot" style="background:var(--acc)"></span>Since 2022 <span class="dot" style="background:#5d636d;margin-left:10px"></span>2010 to 2021. Bars to the left mean gold tends to fall when it rises.</p>${tested.map(d => html`<div style="display:grid;grid-template-columns:140px minmax(0,1fr) 48px;gap:10px;align-items:center;padding:4px 0" title="${d.verdict}"><span>${d.name}</span><span>${bar(d.since, "var(--acc)")}${bar(d.before, "#5d636d")}</span><span class="num">${sg(d.since, 2, "")}</span></div>`)}<p class="mut sm" style="margin-top:8px">Not tested yet: ${un.map(d => d.name).join(", ")}.</p></section>
      <section class="pan"><header><h2>Your documents</h2></header>${q.links.map(l => html`<div class="item"><a href="${l.url}" target="_blank" rel="noopener noreferrer">${l.name}</a><br><span class="mut sm">${l.text}</span></div>`)}</section></div></div>`);
  }
};

// ------------------------------------------------------------------ notes
const NT = { i: 0, t: null };
const saveNotes = () => { clearTimeout(NT.t); $("#n-saved").textContent = "Saving"; NT.t = setTimeout(async () => { NT.t = null; try { await api("notes", { notes: S.notes }); $("#n-saved").textContent = "Saved" } catch (e) { $("#n-saved").textContent = "Not saved: " + e.message } }, 500) };
AREA.notes = {
  build(el) {
    put(el, html`<div class="head"><h1>Notes</h1><button class="go" id="n-new">New note</button><span class="mut" id="n-saved"></span></div><div class="grid notes"><section class="pan list" id="n-side" style="align-content:start;overflow:auto"></section><section class="pan" id="n-ed"></section></div>`);
    $("#n-new").onclick = () => { S.notes.unshift({ title: new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long" }), text: "", at: Math.floor(Date.now() / 1000) }); NT.i = 0; saveNotes(); this.show(); $("#n-text").focus() };
    $("#n-side").onclick = e => { const b = e.target.closest("button"); if (b) { NT.i = +b.dataset.n; this.show() } };
    $("#n-ed").oninput = e => { const n = S.notes[NT.i]; if (!n) return; if (e.target.id === "ntitle") n.title = e.target.value; else n.text = e.target.value; n.at = Math.floor(Date.now() / 1000); side(); saveNotes() };
    $("#n-ed").onclick = async e => { if (e.target.id !== "n-del") return; const a = await ask(html`<h2>Delete this note?</h2><p>It can't be brought back.</p>`, [["", "Keep it"], ["go", "Delete"]]); if (a.v) { S.notes.splice(NT.i, 1); NT.i = 0; saveNotes(); this.show() } };
    const side = this.side = () => put($("#n-side"), S.notes.map((n, i) => html`<button data-n="${i}" class="${i === NT.i ? "on" : ""}">${n.title || "Untitled"}<br><span class="mut sm">${ago(n.at)}</span></button>`));
  },
  show() { this.side(); const n = S.notes[NT.i]; put($("#n-ed"), n ? html`<input id="ntitle" value="${n.title}" aria-label="Title"><textarea id="n-text" aria-label="Note">${n.text}</textarea><button class="x" id="n-del">Delete note</button>` : html`<div class="empty">A place for trade ideas, what you learned today and what to try next. Notes save by themselves, on this computer only.</div>`) }
};

// ------------------------------------------------------------------ settings
AREA.settings = {
  build(el) {
    el.onclick = guard(async e => {
      const b = e.target.closest("[data-do]"); if (!b) return;
      if (b.dataset.do === "update") { b.disabled = true; try { const j = await api("update", {}), o = await follow(j.job, $("#s-prog")); await reload(); this.show(el); put($("#s-prog"), o.lines.map(l => html`<p>${l}</p>`)) } finally { b.disabled = false } }
      if (b.dataset.do === "add") { await api("market", { symbol: $("#s-sym").value, name: $("#s-name").value }); await reload(); this.show(el); toast("Added. Press Update prices to download its history.") }
      if (b.dataset.do === "feeds") { await api("feeds", { feeds: $("#s-feeds").value.split("\n").filter(l => l.trim()).map(l => { const i = l.indexOf("http"); return [l.slice(0, i).replace(/[\s,|]+$/, ""), l.slice(i).trim()] }) }); S.feeds = (await api("state")).feeds; toast("Saved. New sources show at the next refresh.") }
    });
  },
  show(el) {
    put(el, html`<div class="head"><h1>Settings</h1></div><div class="grid home"><div class="col"><section class="pan"><header><h2>Price history</h2><button class="go" data-do="update">Update prices</button></header><p class="mut">Used for tests, and kept on this computer only. The first update copies the minute prices your project already has, then asks MetaTrader for the rest. It can take a few minutes.</p><div id="s-prog" style="margin:8px 0"></div>
      <div class="scroll"><table><tr><th>Market</th><th>MT5 name</th><th>Minute candles</th><th>Hourly</th><th>Daily</th></tr>${Object.entries(S.markets).map(([k, m]) => html`<tr><td>${m.name}</td><td class="mut">${m.symbol}</td>${["M1", "H1", "D1"].map(t => { const c = S.coverage[k]?.[t]; return html`<td>${c ? `${dmy(c[0])} to ${dmy(c[1])}` : html`<span class="mut">none</span>`}</td>` })}</tr>`)}</table></div>
      <h3>Add a market</h3><div class="row"><input id="s-sym" placeholder="MT5 name, like EURUSD" aria-label="MT5 name"><input id="s-name" placeholder="Your name for it" aria-label="Name"><button data-do="add">Add</button></div></section>
      <section class="pan"><header><h2>How tests are counted</h2></header><p>Rules are checked on finished candles only. Orders are then followed minute by minute, and if one minute fills a trade and also reaches its stop, the loss is counted. Every trade pays the spread recorded at the time, commission, and today's overnight fees for every night held. A stop that price jumps over fills at the worse price.</p><p style="margin-top:8px">The "unlikely to be luck" mark gets harder the more versions of a strategy you try, because the best of many tries can look good by chance.</p></section></div>
      <div class="col"><section class="pan"><header><h2>News sources</h2></header><p class="mut">One on each line: a name, then its RSS address. Trading Economics and NewsNow pages work too, and are read every 15 minutes at most.</p><textarea id="s-feeds" rows="10" style="width:100%;margin:8px 0;font-size:13px;white-space:pre;overflow:auto" aria-label="News sources">${S.feeds.map(f => f.join("  ")).join("\n")}</textarea><button data-do="feeds">Save sources</button></section>
      <section class="pan"><header><h2>Shortcuts</h2></header><table><tr><td>Ctrl K or /</td><td>Go to the command bar</td></tr><tr><td>Alt 1 to Alt 9, then Alt 0</td><td>Switch area</td></tr><tr><td>gold h4</td><td>Open that chart</td></tr><tr><td>gold news</td><td>Headlines on gold</td></tr><tr><td>test turtle</td><td>Open a strategy in the lab</td></tr></table><p class="mut sm" style="margin-top:8px">Version ${S.version}. Everything is in ${S.folder}</p></section></div></div>`);
  }
};

// ------------------------------------------------------------------ command bar
const cmd = $("#cmd"), hits = $("#hits"); let found = [], at = 0;
function search(q) {
  q = q.trim().toLowerCase(); const out = [], w = q.split(/\s+/), add = (t, n, f, s) => out.push({ t, n, f, s });
  if (!q) return AREAS.map(([id, t], i) => ({ t, n: altKey(i), f: () => go(id) }));
  const tf = { "1m": "M1", "5m": "M5", "15m": "M15", "30m": "M30", "1h": "H1", "4h": "H4", "1d": "D1", daily: "D1", hourly: "H1" }, t = w.map(x => tf[x] || S.tfs.find(y => y.toLowerCase() === x)).find(Boolean);
  for (const [k, m] of Object.entries(S.markets)) if (w.some(x => x.length > 1 && [m.name, k, m.symbol].some(y => y.toLowerCase().startsWith(x)))) { const n = w.some(x => x.length > 2 && "news".startsWith(x)); add(`${m.name} chart${t ? ", " + t : ""}`, "Chart", () => go("charts", { m: k, res: "", ...(t ? { tf: t } : {}) }), n ? 5 : 0); const tp = S.topics[k] ? k : Object.keys(S.topics).find(x => S.topics[x].markets.length < 3 && S.topics[x].markets[0] === k); if (tp) add(`${m.name} news`, "News", () => go("news", { topic: tp }), n ? 0 : 2) }
  AREAS.forEach(([id, n], i) => { if (n.toLowerCase().includes(q) || { lab: "backtest strategy new test", charts: "graph price", news: "headlines events", record: "ranking best worst sharpe tested history edge", calendar: "profit daily money made day", bots: "turtle live trades", settings: "update prices data markets", research: "ontology drivers documents" }[id]?.split(" ").some(x => x.startsWith(q))) add(n, altKey(i), () => go(id), 1) });
  const rest = w.filter(x => !["test", "open"].includes(x)), hit = s => rest.length && rest.every(x => s.toLowerCase().includes(x));
  for (const s of [...Object.values(S.strategies), ...S.presets]) if (hit(s.spec.name)) add(s.spec.name, "Strategy", () => go("lab", { open: s.id }), w[0] === "test" ? 0 : 3);
  for (const [k, v] of Object.entries(S.topics)) if (hit(v.name) && !S.markets[k]) add(v.name + " headlines", "News", () => go("news", { topic: k }), 3);
  S.notes.forEach((n, i) => { if (hit(n.title + " " + n.text)) add(n.title || "Untitled", "Note", () => { NT.i = i; go("notes") }, 6) });
  for (const r of S.results.slice(0, 200)) if (hit(r.name)) add(`${r.name}, ${r.tf}, ${ago(r.made)}`, "Result", () => go("results", { id: r.id }), 7);
  return out.sort((a, b) => a.s - b.s).slice(0, 9);
}
const drawHits = () => { hits.hidden = !found.length && !cmd.value; put(hits, found.length ? found.map((h, i) => html`<li class="${i === at ? "on" : ""}" data-h="${i}"><span>${h.t}</span><span class="mut">${h.n}</span></li>`) : html`<li><span class="mut">Nothing matches. Try gold, news or test.</span></li>`) };
const pick = i => { const h = found[i]; if (!h) return; cmd.value = ""; found = []; hits.hidden = true; cmd.blur(); h.f() };
cmd.oninput = cmd.onfocus = () => { found = search(cmd.value); at = 0; drawHits() };
cmd.onkeydown = e => { if (e.key === "ArrowDown" || e.key === "ArrowUp") { e.preventDefault(); at = (at + (e.key === "ArrowDown" ? 1 : -1) + found.length) % (found.length || 1); drawHits() } else if (e.key === "Enter") pick(at); else if (e.key === "Escape") cmd.blur() };
cmd.onblur = () => setTimeout(() => hits.hidden = true, 150);
hits.onmousedown = e => { e.preventDefault(); const l = e.target.closest("[data-h]"); if (l) pick(+l.dataset.h) };
addEventListener("keydown", e => {
  const typing = /INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName);
  if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k" || e.key === "/" && !typing) { e.preventDefault(); cmd.focus(); cmd.select() }
  else if (e.altKey && /^[0-9]$/.test(e.key) && !$("dialog")) { e.preventDefault(); go(AREAS[(+e.key || 10) - 1][0]) }
});

// ------------------------------------------------------------------ the frame around it all
function frame() {
  put($("#link"), LIVE?.ok ? html`<span class="dot ok"></span>MetaTrader connected` : html`<span class="dot"></span><span class="mut" title="${LIVE?.why || ""}">${LIVE ? "MetaTrader not connected" : "Connecting"}</span>`);
  const m = LIVE?.ok ? Object.entries(LIVE.markets) : [];
  put($("#tape"), S.demo ? html`<p class="acc">Practice mode. These prices are made up, so no strategy should pass.</p>` : m.length ? m.map(([k, v]) => { const c = (v.bid / v.prev - 1) * 100; return html`<button data-m="${k}"><b>${mname(k)}</b><span>${px(v.bid, k)}</span><span class="${cls(c)}">${sg(c, 2, "%")}</span></button>` }) : html`<p class="mut">${LIVE?.why || "Looking for MetaTrader."}</p>`);
}
$("#tape").onclick = e => { const b = e.target.closest("[data-m]"); if (b) go("charts", { m: b.dataset.m }) };
$("#nav").onclick = e => { const b = e.target.closest("button"); if (b) go(b.dataset.a) };
const clock = () => { const f = z => new Date().toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit", timeZone: z }); put($("#clocks"), [["London", "Europe/London"], ["New York", "America/New_York"], ["Tokyo", "Asia/Tokyo"]].map(([n, z]) => html`<span><span class="mut">${n}</span> ${f(z)}</span>`)) };
const reload = async () => { const n = S?.notes, f = await api("state"); S = f; if (n && NT.t) S.notes = n };
const every = (ms, f, always) => { const run = async () => { if (always || !document.hidden) try { await f() } catch { } setTimeout(run, ms) }; run() };
const pollLive = async () => { LIVE = await api("live"); frame(); if (here === "home" || here === "bots") redraw(here); if (here === "charts") AREA.charts.tick() };
(async () => {
  try {
    await reload();
    put($("#nav"), AREAS.map(([id, t], i) => html`<button data-a="${id}"><span>${t}</span><small>${i < 9 ? i + 1 : i === 9 ? 0 : ""}</small></button>`));
    clock(); setInterval(clock, 10000); frame();
    const h = location.hash.slice(1); go(AREA[h] ? h : S.results.length || Object.keys(S.coverage).length ? mem.get("area", "home") : "settings");
    every(3000, pollLive);
    every(20000, async () => { BOTS = await api("bots"); if (here === "home" || here === "bots") redraw(here) });
    every(20000, async () => { CAL = await api("calendar"); if (here === "home" || here === "calendar") redraw(here) });
    every(120000, async () => { NEWS = await api("news"); if (here === "home" || here === "news") redraw(here) }, true);
  } catch (e) { put($("#main"), html`<div class="area"><h1>The desk couldn't start</h1><p>${e.message}</p></div>`) }
})();
addEventListener("beforeunload", e => { if (NT.t) e.preventDefault() });
