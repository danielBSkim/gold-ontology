"use strict";
// ------------------------------------------------------------------ calendar: money made each day, from the account history
const CA = { y: null, m: null, day: null, view: "month", who: mem.get("calWho", "all") };
let caDrawn = "";
const DAY = 86400, WHO = [["all", "Everything"], ["t55", "Turtle, 55-hour"], ["t24", "Turtle, 24-hour"], ["", "Other trades"]];
const cash = (v, plus = true) => (v < -.004 ? "−" : v > .004 && plus ? "+" : "") + nf(Math.abs(v), 2);
const dayOf = t => Math.floor(t / DAY), dUTC = d => new Date(d * DAY * 1000), dNum = (y, m, d) => Date.UTC(y, m, d) / 864e5;
const longDay = d => dUTC(d).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });

function dailyTotals(who = "all") {                                                              // day number -> {p: result, n: trades closed, w: won, rows}
  const out = new Map();
  for (const r of CAL?.rows || []) {
    if (who !== "all" && (r[5] !== who || r[6] === 2)) continue;
    const d = dayOf(r[0]), x = out.get(d) || out.set(d, { p: 0, n: 0, w: 0, rows: [] }).get(d);
    x.p += r[4]; x.rows.push(r); if (r[6] === 1) { x.n++; if (r[4] > 0) x.w++ }
  }
  return out;
}
function balances() {                                                                            // balance at the start of each day, worked back from today's
  const ch = new Map(); for (const [t, v] of [...(CAL?.rows || []).map(r => [r[0], r[4]]), ...(CAL?.money || [])]) ch.set(dayOf(t), (ch.get(dayOf(t)) || 0) + v);
  let b = CAL?.balance || 0; const start = new Map(); for (const d of [...ch.keys()].sort((a, b) => b - a)) { b -= ch.get(d); start.set(d, b) }
  return start;
}
const sumOf = (T, from, to) => { let p = 0, n = 0, w = 0, up = 0, dn = 0; for (const [d, x] of T) if (d >= from && d <= to) { p += x.p; n += x.n; w += x.w; if (x.p > .004) up++; else if (x.p < -.004) dn++ } return { p, n, w, up, dn } };
const tint = (p, top) => Math.abs(p) < .005 ? "" : `background:color-mix(in srgb,var(--${p > 0 ? "up" : "dn"}) ${Math.round(12 + 38 * Math.min(1, Math.abs(p) / top))}%,var(--pan))`;
const weekStart = d => d - (dUTC(d).getUTCDay() + 6) % 7;

function monthView(T, today) {
  const a = dNum(CA.y, CA.m, 1), z = dNum(CA.y, CA.m + 1, 0), top = Math.max(1, ...[...T].filter(([d]) => d >= a && d <= z).map(([, x]) => Math.abs(x.p))), weeks = [];
  for (let d = weekStart(a); d <= z; d += 7) weeks.push(d);
  const bal = balances();
  return html`<div class="cal" role="grid" aria-label="Profit by day"><div class="ch7">Mon</div><div class="ch7">Tue</div><div class="ch7">Wed</div><div class="ch7">Thu</div><div class="ch7">Fri</div><div class="ch7">Sat</div><div class="ch7">Sun</div><div class="ch7">Week</div>
    ${weeks.map(w => { const s = sumOf(T, Math.max(w, a), Math.min(w + 6, z)); return html`${[0, 1, 2, 3, 4, 5, 6].map(i => { const d = w + i, x = T.get(d), b = bal.get(d); if (d < a || d > z) return html`<div class="cd off"></div>`;
      const pct = x && b > 0 ? x.p / b * 100 : null;
      return html`<button class="cd ${d === today ? "now" : ""} ${d === CA.day ? "sel" : ""}" data-day="${d}" style="${x ? tint(x.p, top) : ""}" aria-label="${longDay(d)}: ${x ? cash(x.p) : "no trades"}"><span class="dn7">${dUTC(d).getUTCDate()}${d === today ? " today" : ""}</span>${x ? html`<b>${cash(x.p)}</b><span class="dn7">${pct != null && Math.abs(pct) >= .05 ? html`${sg(pct, 1, "%")}<br>` : ""}${x.n ? `${x.n} closed` : "opened only"}</span>` : d <= today ? html`<span class="none7">–</span>` : ""}</button>` })}
      <div class="cd wk"><b class="${cls(s.p)}">${s.n || s.p ? cash(s.p) : "–"}</b><span class="dn7">${s.n ? s.n + " closed" : ""}</span></div>` })}</div>`;
}
function yearView(T, today) {
  const top = Math.max(1, ...[...T].filter(([d]) => dUTC(d).getUTCFullYear() === CA.y).map(([, x]) => Math.abs(x.p)));
  return html`<div class="yr">${Array.from({ length: 12 }, (_, m) => { const a = dNum(CA.y, m, 1), z = dNum(CA.y, m + 1, 0), s = sumOf(T, a, z), cells = []; for (let d = weekStart(a); d <= z; d++) cells.push(d);
    return html`<button class="mo" data-mo="${m}"><span class="row" style="justify-content:space-between"><b>${dUTC(a).toLocaleDateString("en-GB", { month: "long", timeZone: "UTC" })}</b><b class="${cls(s.p)}">${s.n || s.p ? cash(s.p) : "–"}</b></span><span class="mg">${cells.map(d => d < a ? html`<i class="off"></i>` : html`<i class="${d === today ? "now" : ""}" style="${T.has(d) ? tint(T.get(d).p, top) : ""}" data-tip="${longDay(d)}: ${T.has(d) ? cash(T.get(d).p) : "no trades"}"></i>`)}</span><span class="sm mut">${s.up || s.dn ? `${days(s.up)} up, ${s.dn} down` : "No trades"}</span></button>` })}</div>`;
}
function dayPanel(T) {
  const x = T.get(CA.day), closed = x?.rows.filter(r => r[6] === 1) || [], fees = x?.rows.filter(r => r[6] !== 1).reduce((a, r) => a + r[4], 0) || 0, dep = (CAL?.money || []).filter(r => dayOf(r[0]) === CA.day), bot = { t55: "Turtle, 55-hour", t24: "Turtle, 24-hour" };
  return html`<header><h2>${longDay(CA.day)}</h2>${x ? html`<b class="${cls(x.p)}">${cash(x.p)} ${CAL.currency}</b>` : ""}</header>
    ${closed.length ? html`<div class="scroll"><table class="sm"><tr><th>Closed</th><th>Market</th><th>Trade</th><th class="num">Result</th></tr>${closed.map(r => html`<tr><td>${new Date(r[0] * 1000).toISOString().slice(11, 16)}</td><td>${mname(r[1])}</td><td>${r[2] > 0 ? "Buy" : r[2] < 0 ? "Sell" : "Trade"} ${r[3]}<br><span class="mut">${bot[r[5]] || "Not a bot"}</span></td><td class="num ${cls(r[4])}">${cash(r[4])}</td></tr>`)}</table></div>` : html`<div class="empty">No trades closed on this day.</div>`}
    ${Math.abs(fees) > .004 ? html`<p class="mut sm" style="margin-top:8px">Fees for opening trades and other charges: ${cash(fees)}</p>` : ""}${dep.length ? html`<p class="mut sm" style="margin-top:8px">Money moved in or out: ${dep.map(r => cash(r[1])).join(", ")}. This isn't counted as profit.</p>` : ""}`;
}
AREA.calendar = {
  build(el) {
    put(el, html`<div class="head"><h1>Calendar</h1><span id="ca-nav" class="row"></span><span id="ca-who"></span></div><div id="ca-box"></div>`);
    el.onclick = e => {
      const b = e.target.closest("button"); if (!b) return; const q = b.dataset;
      if (q.step) { if (CA.view === "year") CA.y += +q.step; else { const d = new Date(Date.UTC(CA.y, CA.m + +q.step, 1)); CA.y = d.getUTCFullYear(); CA.m = d.getUTCMonth() } CA.day = null }
      else if (q.cv) CA.view = q.cv; else if (q.cw != null) mem.set("calWho", CA.who = q.cw); else if (q.mo) { CA.m = +q.mo; CA.view = "month"; CA.day = null } else if (q.day) CA.day = +q.day; else if (q.tod != null) { CA.y = null; CA.day = null } else return;
      this.show(el);
    };
  },
  show(el) {
    const box = $("#ca-box");
    if (!CAL) return void put(box, html`<div class="empty">Reading your account history.</div>`);
    const today = dayOf(CAL.now || Date.now() / 1000), t = dUTC(today); if (CA.y == null) { CA.y = t.getUTCFullYear(); CA.m = t.getUTCMonth() }
    if (!CAL.rows.length && !CAL.ok) return void put(box, html`<section class="pan"><div class="empty">${CAL.why}</div></section>`);
    const T = dailyTotals(CA.who), yr = CA.view === "year", a = yr ? dNum(CA.y, 0, 1) : dNum(CA.y, CA.m, 1), z = yr ? dNum(CA.y, 11, 31) : dNum(CA.y, CA.m + 1, 0), inside = [...T].filter(([d]) => d >= a && d <= z).sort((p, q) => p[0] - q[0]);
    if (CA.day == null) CA.day = today >= a && today <= z ? (T.has(today) || !inside.length ? today : inside.at(-1)[0]) : inside.at(-1)?.[0] ?? a;
    const key = JSON.stringify([CA, CAL.at, CAL.ok, CAL.open]); if (caDrawn === key && $("#ca-day,.yr", box)) return; caDrawn = key;
    const name = dUTC(a).toLocaleDateString("en-GB", yr ? { year: "numeric", timeZone: "UTC" } : { month: "long", year: "numeric", timeZone: "UTC" }), s = sumOf(T, a, z), by = [...inside].sort((p, q) => q[1].p - p[1].p), best = by[0], worst = by.at(-1), all = sumOf(T, -1e9, 1e9);
    put($("#ca-nav"), html`<button data-step="-1" aria-label="Earlier">‹</button><b style="min-width:128px;text-align:center">${name}</b><button data-step="1" aria-label="Later">›</button><button data-tod>Today</button>${seg("cv", [["month", "Month"], ["year", "Year"]], CA.view)}`);
    put($("#ca-who"), seg("cw", WHO, CA.who));
    const tile = (l, v, c, n) => html`<div><b class="${c || ""}">${v}</b><span>${l}${n ? html`<br>${n}` : ""}</span></div>`;
    put(box, html`${CAL.ok ? "" : html`<p class="words" style="margin:0 0 12px">MetaTrader isn't connected, so this is the copy from ${stampS(CAL.now)}.</p>`}
      <section class="pan" style="margin-bottom:12px"><div class="tiles" style="margin:0">${tile(yr ? "This year" : "This month", cash(s.p), cls(s.p), CAL.currency)}${tile("Days up and down", `${s.up} / ${s.dn}`)}${tile("Trades closed", nf(s.n), "", s.n ? pc(s.w / s.n) + " won" : "")}${tile("Best day", best && best[1].p > 0 ? cash(best[1].p) : "–", "up", best && best[1].p > 0 ? dmy(best[0] * DAY) : "")}${tile("Worst day", worst && worst[1].p < 0 ? cash(worst[1].p) : "–", "dn", worst && worst[1].p < 0 ? dmy(worst[0] * DAY) : "")}${tile("Since the start", cash(all.p), cls(all.p), `${nf(all.n)} closed`)}${CAL.ok && CA.who === "all" ? tile("Open trades now", cash(CAL.open), cls(CAL.open), "not counted until they close") : ""}</div></section>
      ${yr ? html`<section class="pan">${yearView(T, today)}</section>` : html`<div class="grid calg"><section class="pan">${monthView(T, today)}</section><section class="pan" id="ca-day">${dayPanel(T)}</section></div>`}
      <p class="mut sm" style="margin-top:10px">${CAL.demo ? "Demo account" : "LIVE account"}. A trade counts on the day it closes, after fees and overnight charges. Days run on the broker's clock, the same as in MetaTrader. Deposits and withdrawals are left out.</p>`);
  }
};
function homeDays(el) {
  if (!CAL) return void put(el, html`<header><h2>Your profit</h2></header><div class="empty">Reading your account history.</div>`);
  if (!CAL.rows.length) return void put(el, html`<header><h2>Your profit</h2><button class="lk sm" data-go="calendar">Calendar</button></header><div class="empty">${CAL.ok ? "No closed trades on this account yet." : CAL.why}</div>`);
  const T = dailyTotals(), d = dayOf(CAL.now), t = dUTC(d), top = Math.max(1, ...[...T].filter(([k]) => k > d - 14).map(([, x]) => Math.abs(x.p))), part = [["Today", d], ["This week", weekStart(d)], ["This month", dNum(t.getUTCFullYear(), t.getUTCMonth(), 1)]].map(([n, a]) => [n, sumOf(T, a, d)]);
  put(el, html`<header><h2>Your profit</h2><button class="lk sm" data-go="calendar">Calendar</button></header><div class="tiles" style="margin:0 0 10px">${part.map(([n, s]) => html`<div><b class="${cls(s.p)}">${s.n || s.p ? cash(s.p) : "–"}</b><span>${n}</span></div>`)}</div>
    <div class="strip" aria-label="Last 14 days">${Array.from({ length: 14 }, (_, i) => d - 13 + i).map(k => html`<i style="${T.has(k) ? tint(T.get(k).p, top) : ""}" data-tip="${longDay(k)}: ${T.has(k) ? cash(T.get(k).p) : "no trades"}">${dUTC(k).getUTCDate()}</i>`)}</div><p class="mut sm" style="margin-top:6px">${CAL.demo ? "Demo account" : "LIVE account"}, ${CAL.currency}, last 14 days${CAL.ok ? "" : ". MetaTrader isn't connected, so this may be old"}.</p>`);
}
