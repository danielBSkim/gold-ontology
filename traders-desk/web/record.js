"use strict";
// ------------------------------------------------------------------ track record: every test so far, ranked
const TR = { d: null, by: mem.get("trBy", "overall"), tab: mem.get("trTab", "rank"), open: "", chart: null };
const TCOL = { t24: "#4a90d0", t55: "#c08a1c", squeeze: "#d85a9a", drive: "#a84a2a" }, GREY = "#5d636d";
const GROUP = { promising: ["Working best so far", "Made money after costs and came close to the marks set for them. None is proven yet.", "acc"], waiting: ["Waiting for their unseen test", "Your Test lab results that passed on the years used to build them. Open their unseen years before trusting them.", "acc"], little: ["Made a little, not enough", "Up after costs, but too little to rule out luck.", ""], failed: ["Didn't work", "Lost after costs, or failed on data it hadn't seen.", "dn"] };
const RANK = {
  overall: ["Overall", null, 0, "First by group, then by t value. The groups are Claude's judgement from the checks each system passed."],
  sharpe: ["Sharpe", x => x.m.sharpe, -1, "Yearly gain compared with how bumpy the ride was. Around 1 or more is good."],
  t: ["t value", x => x.m.t, -1, "How far the result is from pure luck. Above 2 is unusual for luck, and it should be higher when many versions were tried."],
  luck: ["Monte Carlo", x => x.m.mc?.luck, 1, "Out of 10,000 random histories with no edge at all, how many did at least this well. Lower is better."],
  rr: ["Reward to risk", x => x.m.rr, -1, "The average win divided by the average loss. It has to be read together with the hit rate."],
  fall: ["Lowest loss", x => x.m.dd_years, 1, "The worst fall from a peak, counted in years of average profit, so systems of different sizes compare fairly. Lower is better."],
  hit: ["Hit rate", x => x.m.hit, -1, "The share of trades that won. A high hit rate isn't an edge on its own."]
};
const pc = (v, d = 0) => v == null ? "–" : nf(v * 100, d) + "%";
const small = v => v == null ? "–" : v < .001 ? "under 0.1%" : pc(v, 1);
const inYears = v => v == null ? "–" : nf(v, 1) + (v.toFixed(1) === "1.0" ? " year" : " years");
const SHOW = { sharpe: x => sg(x.m.sharpe, 2, "").replace("+", ""), t: x => sg(x.m.t, 1, "").replace("+", ""), luck: x => small(x.m.mc?.luck), rr: x => nf(x.m.rr, 2), fall: x => x.m.dd_years ? inYears(x.m.dd_years) : x.m.sharpe < 0 ? "never recovered" : "–", hit: x => pc(x.m.hit) };
const COLS = ["sharpe", "t", "luck", "rr", "fall", "hit"];

// tests you run in the Test lab join the ranking by themselves, judged on their design years
function labRows() {
  const yr = t => new Date(t * 1000).getUTCFullYear();
  return S.results.map(r => {
    const span = Math.max((r.split - r.start) / 31557600, .1);
    return {
      id: "lab-" + r.id, lab: r.id, name: r.name, group: r.unseen ? (r.unseen.ok ? "promising" : "failed") : r.ok ? "waiting" : r.avg > 0 ? "little" : "failed",
      years: `${yr(r.start)} to ${yr(r.split - 1)}`, seen: r.unseen ? (r.unseen.ok ? "Held up on unseen years" : "Failed on the unseen years") : "Unseen years not opened", markets: `${r.markets.map(mname).join(", ")}, ${r.tf}`,
      m: { sharpe: r.sharpe, t: r.t, hit: r.win, rr: r.pf && r.win > 0 && r.win < 1 ? r.pf * (1 - r.win) / r.win : null, dd_years: r.total > 0 && r.dd > 0 ? r.dd / (r.total / span) : null }
    };
  });
}
function ranked() {
  const all = [...TR.d.systems, ...labRows()], [, get, dir] = RANK[TR.by], order = ["promising", "waiting", "little", "failed"];
  if (!get) return { rows: all.sort((a, b) => order.indexOf(a.group) - order.indexOf(b.group) || (b.m.t ?? -99) - (a.m.t ?? -99)), none: [] };
  return { rows: all.filter(x => get(x) != null).sort((a, b) => (get(a) - get(b)) * dir), none: all.filter(x => get(x) == null) };
}
const dotFor = x => html`<span class="dot" style="background:${TCOL[x.id] || GREY}"></span>`;

// made-up price paths that show the shape of a trade, not a real one
function sketch(kind) {
  const P = { breakout: [30, 34, 29, 35, 31, 34, 30, 45, 52, 48, 62, 70, 66, 80], trend: [22, 27, 24, 28, 25, 38, 46, 42, 55, 66, 61, 74, 84, 72], fade: [70, 76, 72, 80, 60, 44, 32, 38, 48, 56, 62, 60, 66, 64] }[kind];
  const at = { breakout: 7, trend: 5, fade: 6 }[kind], x = i => 14 + i * 20, y = v => 104 - v, end = P.length - 1, level = kind === "fade" ? 0 : 35.5 - (kind === "trend" ? 6 : 0);
  const trail = kind === "trend" ? P.map((v, i) => i < at ? null : Math.max(...P.slice(at, i + 1)) - 14) : null;
  return html`<svg class="sk" viewBox="0 0 300 112" role="img" aria-label="Sketch of a trade, made-up prices">
    ${level ? html`<path d="M10 ${y(level)}H${x(at)}" stroke="var(--mut)" stroke-width="1.5" stroke-dasharray="6 4"/>` : ""}
    ${trail ? html`<path d="M${trail.map((v, i) => v == null ? "" : `${x(i)} ${y(v)}`).filter(Boolean).join("L")}" fill="none" stroke="var(--dn)" stroke-width="1.5"/>` : html`<path d="M${x(at)} ${y(P[at] - 13)}H290" stroke="var(--dn)" stroke-width="1.5"/>`}
    <path d="M${P.map((v, i) => `${x(i)} ${y(v)}`).join("L")}" fill="none" stroke="var(--ink)" stroke-width="2" stroke-linejoin="round"/>
    <circle cx="${x(at)}" cy="${y(P[at])}" r="5" fill="var(--acc)" stroke="var(--pan)" stroke-width="2"/><circle cx="${x(end)}" cy="${y(P[end])}" r="5" fill="var(--up)" stroke="var(--pan)" stroke-width="2"/></svg>
    <p class="sm mut"><span class="dot" style="background:var(--acc)"></span>Buy <span class="dot" style="background:var(--up);margin-left:10px"></span>Sell <span class="dot" style="background:var(--dn);margin-left:10px"></span>${kind === "trend" ? "Trailing stop" : "Stop"}. Made-up prices, and a sell trade is the mirror image.</p>`;
}
function growthLine(v, col) {                                                                    // one system's line, 2023 to 2026
  const a = Math.min(0, ...v.map(p => p[1])), b = Math.max(0, ...v.map(p => p[1])), W = 460, H = 130, x = i => 38 + i / (v.length - 1) * (W - 96), y = q => H - 18 - (q - a) / (b - a || 1) * (H - 32), e = v.at(-1);
  return html`<svg class="gl" viewBox="0 0 ${W} ${H}" role="img" aria-label="Growth from 2023 to 2026, ending at ${nf(e[1], 0)} points"><path d="M38 ${y(0)}H${W - 58}" stroke="var(--line)"/><text x="32" y="${y(0) + 4}" text-anchor="end">0</text>
    ${v.map((p, i) => new Date(p[0] * 1000).getUTCMonth() === 0 ? html`<text x="${x(i)}" y="${H - 2}">${new Date(p[0] * 1000).getUTCFullYear()}</text>` : "")}
    <path d="M${v.map((p, i) => x(i).toFixed(1) + " " + y(p[1]).toFixed(1)).join("L")}" fill="none" stroke="${col}" stroke-width="2" stroke-linejoin="round"/><circle cx="${x(v.length - 1)}" cy="${y(e[1])}" r="4" fill="${col}"/><text x="${x(v.length - 1) + 9}" y="${y(e[1]) + 4}" class="ink">${sg(e[1], 0, "")}</text></svg>`;
}
const grid = ([title, head, rows, note]) => html`<div class="mini"><h3>${title}</h3><table class="sm"><tr>${head.map((h, i) => html`<th class="${i ? "num" : ""}">${h}</th>`)}</tr>${rows.map(r => html`<tr>${r.map((c, i) => html`<td class="${i ? "num" : ""}">${c}</td>`)}</tr>`)}</table>${note ? html`<p class="mut sm">${note}</p>` : ""}</div>`;
function oneSystem(x) {
  const m = x.m, unit = m.unit || "", loss = m.dd == null ? "" : unit === "R" && !["squeeze"].includes(x.id) ? nf(m.dd, 0) + "R" : nf(m.dd, 0) + " points";
  const tile = (l, v, n) => v == null || v === "–" ? "" : html`<div><b>${v}</b><span>${l}${n ? html`<br>${n}` : ""}</span></div>`;
  return html`<div class="one"><div class="two"><div><p>${x.idea}</p>
      <div class="tiles">${tile("Average trade", m.avg == null ? null : (m.avg < 0 ? "−" : "+") + (unit[0] === "$" ? "$" : "") + nf(Math.abs(m.avg), Math.abs(m.avg) < .1 ? 3 : 2) + (unit[0] === "$" ? "" : unit === "R" ? "R" : ""), unit[0] === "$" ? "an ounce" : unit === "R" ? "" : unit)}${tile("Trades", m.n ? nf(m.n) : m.trades)}${tile("Won for each 1 lost", m.pf ? nf(m.pf, 2) : null)}${tile("Worst fall", loss || null)}${tile("Chance of a losing year", m.mc ? pc(m.mc.lose_year) : null, "Monte Carlo")}</div>
      <h3>Every check it had</h3><table class="checks">${x.checks.map(([n, ok, t]) => html`<tr><td class="${ok == null ? "mut" : ok ? "up" : "dn"}">${ok == null ? "–" : ok ? "✓" : "✗"}</td><td>${n}</td><td class="mut">${t}</td></tr>`)}</table>
      <h3>What it taught us</h3><p>${x.lesson}</p>${x.next ? html`<p style="margin-top:6px"><b>Next:</b> ${x.next}</p>` : ""}
      <p class="mut sm" style="margin-top:10px">${[x.tries, x.seen, m.byday ? "Hit rate and reward to risk count days, not trades" : "", m.mc?.new ? "Luck check added on 27 December from its monthly results" : "", m.dd && x.test === "Test 7" ? "Worst fall uses month-end values, so the real one was deeper" : ""].filter(Boolean).join(". ")}.</p></div>
    <div><h3>How it trades</h3>${sketch(x.sketch)}${x.line ? html`<h3>Growth, 2023 to 2026</h3>${growthLine(x.line, TCOL[x.id] || "#9da1a9")}<p class="mut sm">After costs, in points, with every system sized to swing 10% a year.</p>` : ""}</div></div>
    ${x.more ? html`<div class="minis">${x.more.map(grid)}</div>` : ""}
    ${x.pics ? html`<div class="pics">${x.pics.map(([f, t]) => html`<figure><img src="record/${f}" alt="${t}" loading="lazy"><figcaption class="mut sm">${t}</figcaption></figure>`)}</div>` : ""}</div>`;
}

const VIEW = {
  rank(box) {
    const { rows, none } = ranked(), [, get, dir, why] = RANK[TR.by], v = get && rows.map(get), top = get && Math.max(...v.map(q => Math.abs(q)), 1e-9); let last = "";
    put(box, html`<section class="pan"><div class="row" style="justify-content:space-between"><span class="row"><span class="mut">Rank by</span>${seg("by", Object.entries(RANK).map(([k, r]) => [k, r[0]]), TR.by)}</span></div><p class="mut" style="margin:8px 0 4px">${why}</p>
      <div class="scroll"><table class="rank"><tr><th class="num">#</th><th>System</th><th>Judged on</th>${COLS.map(c => html`<th class="num ${c === TR.by ? "ink" : ""}">${c === "fall" ? "Worst fall" : RANK[c][0]}</th>`)}</tr>
      ${rows.map((x, i) => { const head = !get && x.group !== last ? html`<tr class="gh"><td colspan="9"><b class="${GROUP[x.group][2]}">${GROUP[x.group][0]}</b> <span class="mut">${GROUP[x.group][1]}</span></td></tr>` : ""; last = x.group; const on = TR.open === x.id;
        return html`${head}<tr class="pick ${on ? "on" : ""}" data-sys="${x.id}" tabindex="0" aria-expanded="${on}"><td class="num mut">${i + 1}</td><td>${dotFor(x)}<b>${x.name}</b>${x.lab ? html` <span class="tag">Test lab</span>` : ""}${x.live ? html` <span class="tag acc">On your demo</span>` : ""}${get ? html` <span class="tag ${GROUP[x.group][2]}">${GROUP[x.group][0]}</span>` : ""}<br><span class="mut sm">${x.markets}</span></td><td class="sm">${x.years}<br><span class="mut">${x.seen}</span></td>
          ${COLS.map(c => html`<td class="num ${c === TR.by ? "ink" : ""}">${SHOW[c](x)}${c === TR.by ? html`<span class="mb"><i style="width:${Math.max(2, Math.abs(get(x)) / top * 100)}%;background:${get(x) < 0 ? "var(--dn)" : "var(--mut)"}"></i></span>` : ""}</td>`)}</tr>${on ? html`<tr class="det"><td colspan="9">${x.lab ? "" : oneSystem(x)}</td></tr>` : ""}` })}</table></div>
      ${none.length ? html`<p class="mut sm" style="margin-top:10px">Never measured for this: ${none.map(x => x.name).join(", ")}.</p>` : ""}
      <p class="mut sm" style="margin-top:10px">Click a system for its checks, charts and tables. The tests cover different years, markets and ways of counting, so close scores aren't a real difference. The Turtles, Open Drive and the Test 7 systems have a Monte Carlo test. Each dash means that number wasn't recorded.</p></section>`);
  },
  charts(box) {
    const D = TR.d.systems, L = D.filter(x => x.line), four = L.filter(x => TCOL[x.id]), rest = L.filter(x => !TCOL[x.id]);
    put(box, html`<div class="grid"><section class="pan"><header><h2>Growth over the same four years</h2><span class="mut sm">2023 to 2026, after costs, every system sized to swing 10% a year</span></header>
        <div class="row sm" id="tr-leg">${four.map(x => html`<span>${dotFor(x)}${x.name} <b data-lv="${x.id}">${sg(x.line.at(-1)[1], 0, "")}</b></span>`)}<span class="mut"><span class="dot" style="background:${GREY}"></span>Other daily systems</span></div><div id="tr-grow" style="height:330px;margin-top:8px"></div>
        <p class="mut sm" style="margin-top:8px">Open Drive was chosen partly on 2023 and 2024, so only its last two years are a fair test. The Turtle's rules were also chosen with some of these years in view.</p></section>
      <div class="grid" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,460px),1fr))"><section class="pan"><header><h2>Hit rate against reward to risk</h2></header><p class="mut sm">Above the dashed line, wins pay for losses. Below it, the system loses money.</p>${scatter(D)}</section>
      <section class="pan"><header><h2>What one year could look like</h2></header><p class="mut sm">10,000 simulated years for each system, sized to swing 10% a year. The bar covers 9 years in 10 and the dot is the middle one.</p>${ranges(D)}</section></div>
      <section class="pan"><header><h2>The same four years, side by side</h2></header><div class="scroll"><table><tr><th>System</th><th class="num">Sharpe, 2023 to 2026</th><th class="num">Gain, points</th><th class="num">Worst fall, points</th><th class="num">Months up</th></tr>${[...L].sort((a, b) => b.same.sharpe - a.same.sharpe).map(x => html`<tr><td>${dotFor(x)}${x.name}</td><td class="num">${nf(x.same.sharpe, 2)}</td><td class="num">${sg(x.same.gain, 0, "")}</td><td class="num">${nf(x.same.dd, 0)}</td><td class="num">${pc(x.same.months)}</td></tr>`)}</table></div><p class="mut sm" style="margin-top:8px">From month-end values. The only table here where every system faces the same years.</p></section></div>`);
    TR.chart?.remove(); const c = TR.chart = LC.createChart($("#tr-grow"), chartLook()), set = {};
    for (const x of [...rest, ...four]) { const s = set[x.id] = c.addSeries(LC.LineSeries, { color: TCOL[x.id] || GREY, lineWidth: TCOL[x.id] ? 2 : 1, priceLineVisible: false, lastValueVisible: false, crosshairMarkerVisible: !!TCOL[x.id] }); s.setData(x.line.map(([time, value]) => ({ time, value }))) }
    c.timeScale().fitContent();
    c.subscribeCrosshairMove(p => four.forEach(x => { const v = p.seriesData?.get(set[x.id]), b = $(`#tr-leg [data-lv="${x.id}"]`); if (b) b.textContent = sg(v ? v.value : x.line.at(-1)[1], 0, "") }));
  },
  works(box) {
    const b = TR.d.blocks, e = TR.d.exits;
    put(box, html`<div class="grid home"><div class="col"><section class="pan"><header><h2>What held up, and can go into an edge</h2></header>${b.good.map(([t, x, k]) => html`<div class="item"><div class="row" style="justify-content:space-between"><b>${t}</b><span class="tag ${k === "Strong" ? "up" : ""}">${k} evidence</span></div><p class="mut" style="margin-top:3px">${x}</p></div>`)}</section>
      <section class="pan"><header><h2>${e.title}</h2></header><p class="mut sm">${e.note}</p><table style="margin-top:6px"><tr><th>Exit</th><th class="num">Total</th><th class="num">Sharpe</th><th></th></tr>${e.rows.map(r => html`<tr><td>${r[0]}</td><td class="num">${sg(r[1], 0)}</td><td class="num">${nf(r[2], 2)}</td><td><span class="tag ${r[4] === "Failed" ? "dn" : "acc"}">${r[4]}</span></td></tr>`)}</table><p style="margin-top:10px">${e.third}</p></section></div>
      <div class="col"><section class="pan"><header><h2>What to stop spending time on</h2></header>${b.bad.map(([t, x]) => html`<div class="item"><b>${t}</b><p class="mut" style="margin-top:3px">${x}</p></div>`)}</section>
      <section class="pan"><header><h2>Where I'd go next</h2></header><ol class="next">${b.next.map(x => html`<li>${x}</li>`)}</ol></section></div></div>`);
  },
  intraday(box) {
    const q = TR.d.intraday, st = { follow: "Follows a move", fade: "Bets against a move", other: "Time of day or forecast" }, top = Math.max(...q.rows.flatMap(r => [Math.abs(r.before || 0), Math.abs(r.after)]));
    const bar = v => v == null ? "" : html`<span class="zb"><i style="left:${v < 0 ? 50 + v / top * 50 : 50}%;width:${Math.max(.8, Math.abs(v) / top * 50)}%;background:var(--${v < 0 ? "dn" : "up"})"></i></span>`;
    const two = q.round2;
    put(box, html`<div class="grid">${two ? html`<section class="pan"><header><h2>Round 2: 22 tests on new markets</h2></header><p class="mut">${two.note}</p><div class="tiles">${two.tiles.map(([v, n]) => html`<div><b>${v}</b><span>${n}</span></div>`)}</div><div class="pics"><figure style="max-width:1000px"><img src="record/${two.pic}" alt="${two.alt}"><figcaption class="mut sm">Left: growth after costs. Right: the average trade in each market, in the years used for choosing and in 2025 to 2026.</figcaption></figure></div></section>` : ""}<section class="pan"><header><h2>Round 1: 231 tests, by idea</h2></header><p class="mut">${q.note}</p><div class="tiles">${Object.entries(st).map(([k, n]) => html`<div><b>${q.styles[k].made} of ${q.styles[k].tests}</b><span>${n}: made money after costs</span></div>`)}</div>
      <div class="scroll"><table><tr><th>Idea</th><th>Type</th><th class="num">Made money</th><th class="num">Before costs</th><th class="num">After costs</th><th style="min-width:150px"></th><th class="num">Hit rate</th><th>Best session</th><th class="num">t</th><th class="num">Sharpe</th></tr>${q.rows.map(r => html`<tr><td><b>${r.name}</b></td><td class="mut">${st[r.style]}</td><td class="num">${r.made} of ${r.tests}</td><td class="num">${sg(r.before, 1, "%")}</td><td class="num">${sg(r.after, 1, "%")}</td><td>${bar(r.after)}</td><td class="num">${pc(r.hit)}</td><td>${r.best.replace("ASIA", "Asia").replace("FIX", "London fix").replace("21to23", "21:00 to 23:00")}</td><td class="num">${sg(r.best_t, 1, "").replace("+", "")}</td><td class="num">${sg(r.best_sharpe, 2, "").replace("+", "")}</td></tr>`)}</table></div>
      <p class="mut sm" style="margin-top:10px">The best session is the luckiest of nine, so it always looks better than it is.</p></section></div>`);
  }
};
function scatter(D) {
  const pts = D.filter(x => x.m.rr && x.m.hit), W = 520, H = 300, x = h => 44 + (h - .1) / .7 * (W - 64), y = r => H - 34 - r / 5 * (H - 60), line = []; for (let h = .165; h <= .8; h += .01) line.push(`${x(h).toFixed(1)} ${y((1 - h) / h).toFixed(1)}`);
  const lab = { t24: [10, 14, "start", "Turtle 24h"], t55: [10, -5, "start", "Turtle 55h"], squeeze: [10, 0, "start", "Squeeze"], drive: [0, -12, "middle", "Open Drive"], dip: [0, -12, "middle", "Index dip"], trend: [10, 4, "start", "Daily trend"], pairs: [0, 18, "middle", "Pairs"] };
  return html`<svg class="ch" viewBox="0 0 ${W} ${H}" role="img" aria-label="Hit rate against reward to risk for each system">${[0, 1, 2, 3, 4, 5].map(r => html`<path d="M44 ${y(r)}H${W - 20}" stroke="var(--line)"/><text x="36" y="${y(r) + 4}" text-anchor="end">${r}</text>`)}${[.2, .4, .6, .8].map(h => html`<text x="${x(h)}" y="${H - 16}" text-anchor="middle">${h * 100}%</text>`)}
    <text x="${W - 20}" y="${H - 2}" text-anchor="end">Hit rate</text><text x="44" y="11">Average win ÷ average loss</text><path d="M${line.join("L")}" fill="none" stroke="var(--mut)" stroke-width="1.5" stroke-dasharray="6 4"/><text x="${x(.62)}" y="${y(1.18)}">Break-even</text>
    ${pts.map(p => html`<g data-tip="${p.name}: ${pc(p.m.hit)} won, average win ${nf(p.m.rr, 2)} times the average loss" tabindex="0"><circle cx="${x(p.m.hit)}" cy="${y(p.m.rr)}" r="12" fill="transparent"/><circle cx="${x(p.m.hit)}" cy="${y(p.m.rr)}" r="5.5" fill="${TCOL[p.id] || "#9da1a9"}" stroke="var(--pan)" stroke-width="2"/>${lab[p.id] ? html`<text class="ink" x="${x(p.m.hit) + lab[p.id][0]}" y="${y(p.m.rr) + lab[p.id][1]}" text-anchor="${lab[p.id][2]}">${lab[p.id][3]}</text>` : ""}</g>`)}</svg>`;
}
function ranges(D) {
  const r = D.filter(x => x.m.mc).sort((a, b) => b.m.mc.year[1] - a.m.mc.year[1]), W = 520, rh = 28, H = r.length * rh + 30, x = v => 190 + (v + 30) / 62 * (W - 206), short = { "Open Drive, New York open momentum": "Open Drive", "Trend, dip and pullback combined": "Three combined", "Pairs: gold/silver, Nasdaq/US500": "Pairs", "Daily multi-market trend": "Daily trend", "US index dip buying": "Index dip buying" };
  return html`<svg class="ch" viewBox="0 0 ${W} ${H}" role="img" aria-label="Range of simulated one-year results for each system">${[-20, 0, 20].map(v => html`<path d="M${x(v)} 4V${H - 22}" stroke="${v ? "var(--line)" : "var(--mut)"}"/><text x="${x(v)}" y="${H - 6}" text-anchor="middle">${sg(v, 0, "%")}</text>`)}
    ${r.map((s, i) => { const [a, m, b] = s.m.mc.year, y = i * rh + 18; return html`<g data-tip="${s.name}: 9 years in 10 land between ${sg(a, 0, "%")} and ${sg(b, 0, "%")}, middle ${sg(m, 0, "%")}. ${pc(s.m.mc.lose_year)} of years lose." tabindex="0"><rect x="0" y="${y - 13}" width="${W}" height="${rh - 2}" fill="transparent"/><text class="ink" x="180" y="${y + 4}" text-anchor="end">${short[s.name] || s.name.split(",").slice(0, s.id[0] === "t" ? 2 : 1).join(",")}</text><rect x="${x(a)}" y="${y - 5}" width="${x(b) - x(a)}" height="10" rx="4" fill="${TCOL[s.id] || GREY}" opacity=".75"/><circle cx="${x(m)}" cy="${y}" r="5" fill="var(--ink)" stroke="var(--pan)" stroke-width="2"/></g>` })}</svg>`;
}
AREA.record = {
  build(el) {
    put(el, html`<div class="head"><h1>Track record</h1><span id="tr-tabs"></span><span class="mut" id="tr-n"></span></div><p class="words" id="tr-sum" style="margin:0 0 12px"></p><div id="tr-box"></div>`);
    const pick = r => { const id = r.dataset.sys; if (id.startsWith("lab-")) return go("results", { id: id.slice(4) }); TR.open = TR.open === id ? "" : id; this.show(el) };
    el.onclick = e => { const b = e.target.closest("button"), r = e.target.closest("tr[data-sys]"); if (b?.dataset.by) { TR.by = b.dataset.by; mem.set("trBy", TR.by) } else if (b?.dataset.tt) { TR.tab = b.dataset.tt; mem.set("trTab", TR.tab) } else if (r) return pick(r); else return; this.show(el) };
    el.onkeydown = e => { if ((e.key === "Enter" || e.key === " ") && e.target.matches("tr[data-sys]")) { e.preventDefault(); pick(e.target) } };
  },
  show: guard(async function (el, a) {
    TR.d ||= await api("record");
    if (a?.id) { TR.open = a.id; TR.tab = "rank" }
    put($("#tr-tabs"), seg("tt", [["rank", "Ranking"], ["charts", "Charts"], ["works", "What works"], ["intraday", `${TR.d.intraday.total} intraday tests`]], TR.tab));
    $("#tr-n").textContent = `${TR.d.systems.length} systems and ${TR.d.intraday.total} intraday tests, up to ${TR.d.asof}`; $("#tr-sum").textContent = TR.d.summary;
    TR.chart?.remove(); TR.chart = null; (VIEW[TR.tab] || VIEW.rank)($("#tr-box"));
  })
};

// ------------------------------------------------------------------ a small label that follows charts
const tipEl = document.createElement("div"); tipEl.id = "tip"; tipEl.hidden = true; document.body.append(tipEl);
const tipAt = (t, x, y) => { tipEl.textContent = t; tipEl.hidden = false; const w = tipEl.offsetWidth, h = tipEl.offsetHeight; tipEl.style.left = Math.max(6, Math.min(innerWidth - w - 6, x + 14)) + "px"; tipEl.style.top = (y + h + 24 > innerHeight ? y - h - 10 : y + 16) + "px" };
addEventListener("mousemove", e => { const g = e.target.closest?.("[data-tip]"); if (g) tipAt(g.dataset.tip, e.clientX, e.clientY); else tipEl.hidden = true });
addEventListener("focusin", e => { const g = e.target.closest?.("[data-tip]"); if (g && e.target.matches(":focus-visible")) { const r = g.getBoundingClientRect(); tipAt(g.dataset.tip, r.left, r.bottom) } });
addEventListener("focusout", () => tipEl.hidden = true);
