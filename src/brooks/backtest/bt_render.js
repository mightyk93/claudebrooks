/* Backtest report renderer (rules v0.13). Shared by reports/*.html and the cockpit Backtest tab.
   btRender(el, report): report = JSON from brooks.backtest.pipeline. No dependencies; SVG + DOM only.
   Colours (validated for the dark surface #0C0F18): positive/series #338ced, negative/curve #e76624, neutral #6b7280. */
(function (g) {
  const POS = '#338ced', NEG = '#e76624', NEU = '#6b7280', GRID = 'rgba(255,255,255,.08)', TXT = '#9aa3b2';
  const NS = 'http://www.w3.org/2000/svg';
  const f2 = v => v == null || Number.isNaN(v) ? '–' : (+v).toFixed(2);
  const pct = v => v == null ? '–' : Math.round(v * 100) + '%';
  const usd = v => v == null ? '–' : (v < 0 ? '−$' : '$') + Math.abs(Math.round(v)).toLocaleString();
  function el(tag, attrs, parent, text) {
    const e = tag.startsWith('svg:') ? document.createElementNS(NS, tag.slice(4)) : document.createElement(tag);
    for (const k in attrs || {}) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = text;
    if (parent) parent.appendChild(e);
    return e;
  }
  let tip;
  function tipOn(e, lines) {
    if (!tip) { tip = el('div', { class: 'bt-tip' }, document.body); }
    tip.replaceChildren();
    lines.forEach((l, i) => el(i ? 'div' : 'b', {}, tip, l));
    tip.style.display = 'block';
    const x = Math.min(e.clientX + 14, innerWidth - tip.offsetWidth - 8);
    tip.style.left = x + 'px'; tip.style.top = (e.clientY + 14) + 'px';
  }
  function tipOff() { if (tip) tip.style.display = 'none'; }
  function hover(node, lines) {
    node.setAttribute('tabindex', '0');
    node.addEventListener('pointermove', e => tipOn(e, lines));
    node.addEventListener('pointerleave', tipOff);
    node.addEventListener('focus', () => { const r = node.getBoundingClientRect(); tipOn({ clientX: r.right, clientY: r.top }, lines); });
    node.addEventListener('blur', tipOff);
  }
  function frame(parent, title, sub) {
    const c = el('div', { class: 'bt-card' }, parent);
    el('div', { class: 'bt-h' }, c, title);
    if (sub) el('div', { class: 'bt-sub' }, c, sub);
    const W = 520, H = 210, m = { l: 44, r: 10, t: 8, b: 26 };
    const svg = el('svg:svg', { viewBox: `0 0 ${W} ${H}`, class: 'bt-svg', role: 'img', 'aria-label': title }, c);
    return { c, svg, W, H, m, iw: W - m.l - m.r, ih: H - m.t - m.b };
  }
  function axes(F, x0, x1, y0, y1, fmtx, fmty) {
    const { svg, m, iw, ih } = F;
    const sx = v => m.l + (v - x0) / ((x1 - x0) || 1) * iw, sy = v => m.t + ih - (v - y0) / ((y1 - y0) || 1) * ih;
    for (let i = 0; i <= 4; i++) {
      const v = y0 + (y1 - y0) * i / 4, y = sy(v);
      el('svg:line', { x1: m.l, x2: m.l + iw, y1: y, y2: y, stroke: GRID }, svg);
      el('svg:text', { x: m.l - 6, y: y + 3, 'text-anchor': 'end', class: 'bt-ax' }, svg, (fmty || f2)(v));
    }
    for (let i = 0; i <= 4; i++) {
      const v = x0 + (x1 - x0) * i / 4;
      el('svg:text', { x: sx(v), y: m.t + ih + 16, 'text-anchor': 'middle', class: 'bt-ax' }, svg, (fmtx || f2)(v));
    }
    if (y0 < 0 && y1 > 0) el('svg:line', { x1: m.l, x2: m.l + iw, y1: sy(0), y2: sy(0), stroke: 'rgba(255,255,255,.3)' }, svg);
    return { sx, sy };
  }
  const ext = (a, pad0) => { let lo = Math.min(...a), hi = Math.max(...a); if (pad0) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); } if (lo === hi) { lo -= 1; hi += 1; } return [lo, hi]; };
  function rect(svg, x, y, w, h, fill) { return el('svg:rect', { x, y, width: Math.max(1, w), height: Math.max(0.5, h), rx: Math.min(2, w / 2), fill }, svg); }

  function bars(parent, title, sub, items, opt) {           // items: [{label, value, lines}]
    if (!items.length) return;
    const F = frame(parent, title, sub);
    const [lo, hi] = ext(items.map(d => d.value), true);
    const { sy } = axes(F, 0, items.length, lo, hi, () => '', opt && opt.fy);
    const bw = F.iw / items.length, gap = Math.min(2, bw * 0.2);
    items.forEach((d, i) => {
      const y = sy(Math.max(0, d.value)), h = Math.abs(sy(d.value) - sy(0));
      const r = rect(F.svg, F.m.l + i * bw + gap / 2, y, bw - gap, h, d.value >= 0 ? POS : NEG);
      hover(r, d.lines || [d.label, f2(d.value)]);
    });
    const step = Math.ceil(items.length / 8);
    items.forEach((d, i) => { if (i % step === 0) el('svg:text', { x: F.m.l + (i + 0.5) * bw, y: F.m.t + F.ih + 16, 'text-anchor': 'middle', class: 'bt-ax' }, F.svg, d.label); });
  }
  function line(parent, title, sub, ys, opt) {
    if (!ys || ys.length < 2) return;
    const F = frame(parent, title, sub);
    const n = opt.n || ys.length;
    const [lo, hi] = opt.lo != null ? [opt.lo, opt.hi] : ext(ys, true);
    const { sx, sy } = axes(F, 1, n, lo, hi, v => Math.round(v), opt.fyAx);
    const xs = ys.map((_, i) => 1 + i * (n - 1) / (ys.length - 1));
    const d = ys.map((v, i) => (i ? 'L' : 'M') + sx(xs[i]).toFixed(1) + ' ' + sy(v).toFixed(1)).join(' ');
    if (opt.area) el('svg:path', { d: d + ` L${sx(n)} ${sy(0)} L${sx(1)} ${sy(0)} Z`, fill: opt.color, 'fill-opacity': .25, stroke: 'none' }, F.svg);
    el('svg:path', { d, fill: 'none', stroke: opt.color, 'stroke-width': 2 }, F.svg);
    if (opt.reg && opt.reg.slope != null) {
      const r = opt.reg;
      el('svg:line', { x1: sx(1), y1: sy(r.intercept + r.slope), x2: sx(n), y2: sy(r.intercept + r.slope * n), stroke: TXT, 'stroke-dasharray': '5 4', 'stroke-width': 1.5 }, F.svg);
      el('div', { class: 'bt-note' }, F.c, `Dashed = linear fit: slope ${r.slope.toFixed(4)} R/trade, R² ${r.r2 == null ? '–' : r.r2.toFixed(2)}`);
    }
    const hair = el('svg:line', { y1: F.m.t, y2: F.m.t + F.ih, stroke: TXT, 'stroke-width': 1, visibility: 'hidden' }, F.svg);
    const hit = el('svg:rect', { x: F.m.l, y: F.m.t, width: F.iw, height: F.ih, fill: 'transparent' }, F.svg);
    hit.addEventListener('pointermove', e => {
      const b = F.svg.getBoundingClientRect(), px = (e.clientX - b.left) / b.width * F.W;
      const i = Math.max(0, Math.min(ys.length - 1, Math.round((px - F.m.l) / F.iw * (ys.length - 1))));
      hair.setAttribute('x1', sx(xs[i])); hair.setAttribute('x2', sx(xs[i])); hair.setAttribute('visibility', 'visible');
      tipOn(e, [(opt.fy || (v => f2(v) + ' R'))(ys[i]), `trade ${Math.round(xs[i])}`]);
    });
    hit.addEventListener('pointerleave', () => { hair.setAttribute('visibility', 'hidden'); tipOff(); });
  }
  function hist(parent, title, sub, h, opt) {
    if (!h || !h.counts || !h.counts.length) return;
    const F = frame(parent, title, sub);
    const e = h.edges, c = h.counts, N = c.reduce((a, b) => a + b, 0);
    let ymax = Math.max(4, ...c);
    const w = e[1] - e[0];
    let curve = null;
    if (opt.normal && h.std > 0) {
      curve = []; for (let i = 0; i <= 80; i++) { const x = e[0] + (e[e.length - 1] - e[0]) * i / 80; curve.push([x, N * w / (h.std * Math.sqrt(2 * Math.PI)) * Math.exp(-0.5 * ((x - h.mean) / h.std) ** 2)]); }
      ymax = Math.max(ymax, ...curve.map(p => p[1]));
    }
    const { sx, sy } = axes(F, e[0], e[e.length - 1], 0, ymax, opt.fx, v => Math.round(v));
    c.forEach((v, i) => {
      const x0 = sx(e[i]), x1 = sx(e[i + 1]);
      const r = rect(F.svg, x0 + 1, sy(v), x1 - x0 - 2, sy(0) - sy(v), opt.color || POS);
      hover(r, [v + ' trades', `${(opt.fx || f2)(e[i])} to ${(opt.fx || f2)(e[i + 1])}`]);
    });
    if (curve) {
      el('svg:path', { d: curve.map((p, i) => (i ? 'L' : 'M') + sx(p[0]).toFixed(1) + ' ' + sy(p[1]).toFixed(1)).join(' '), fill: 'none', stroke: NEG, 'stroke-width': 2 }, F.svg);
      const lg = el('div', { class: 'bt-legend' }, F.c);
      el('span', { class: 'k', style: `background:${POS}` }, lg); el('span', {}, lg, 'trades');
      el('span', { class: 'k ln', style: `background:${NEG}` }, lg); el('span', {}, lg, `normal curve (mean ${f2(h.mean)}R, sd ${f2(h.std)}R)`);
    }
  }
  function scatter(parent, title, sub, raw, bench) {
    if (!raw || !raw.length) return;
    const F = frame(parent, title, sub);
    const pts = raw.map(p => [p[0], Math.abs(p[1]), p[1]]);
    const [x0, x1] = ext(pts.map(p => p[0])), y1 = Math.max(bench * 1.15, ...pts.map(p => p[1]));
    const { sx, sy } = axes(F, Math.max(0, x0), x1, 0, y1, v => Math.round(v));
    const g2 = el('svg:g', {}, F.svg);
    pts.forEach(p => el('svg:circle', { cx: sx(p[0]), cy: sy(p[1]), r: 2.6, fill: p[2] >= 0 ? POS : NEG, 'fill-opacity': .7 }, g2));
    el('svg:line', { x1: sx(Math.max(0, x0)), y1: sy(bench), x2: sx(x1), y2: sy(bench), stroke: TXT, 'stroke-dasharray': '2 3', 'stroke-width': 1.5 }, F.svg);
    el('svg:text', { x: sx(x1) - 4, y: sy(bench) - 4, 'text-anchor': 'end', 'font-size': 10, fill: TXT }, F.svg, bench + 'R');
    const lg = el('div', { class: 'bt-legend' }, F.c);
    el('span', { class: 'k', style: `background:${POS}` }, lg); el('span', {}, lg, 'win');
    el('span', { class: 'k', style: `background:${NEG}` }, lg); el('span', {}, lg, 'loss');
    el('span', { class: 'k ln', style: `background:${TXT}` }, lg); el('span', {}, lg, `${bench}R benchmark`);
    const hit = el('svg:rect', { x: F.m.l, y: F.m.t, width: F.iw, height: F.ih, fill: 'transparent' }, F.svg);
    hit.addEventListener('pointermove', e => {
      const b = F.svg.getBoundingClientRect(), px = (e.clientX - b.left) / b.width * F.W, py = (e.clientY - b.top) / b.height * F.H;
      let best = null, bd = 1e9;
      for (const p of pts) { const d = (sx(p[0]) - px) ** 2 + (sy(p[1]) - py) ** 2; if (d < bd) { bd = d; best = p; } }
      if (best && bd < 900) tipOn(e, [f2(best[2]) + ' R', `held ${Math.round(best[0])} min`]); else tipOff();
    });
    hit.addEventListener('pointerleave', tipOff);
  }
  function mcCard(parent, s, basePass) {
    if (!s.mc) return;
    const c = el('div', { class: 'bt-card' }, parent);
    el('div', { class: 'bt-h' }, c, 'MFFU Pro 50K Monte Carlo (evaluation)');
    el('div', { class: 'bt-sub' }, c, `${s.mc.normal.paths.toLocaleString()} paths, ${s.mc.normal.block_days}-day blocks, ${s.mc.normal.max_days}-day timeout` + (basePass != null ? ` · random baseline pass ${pct(basePass)}` : ''));
    const names = { normal: 'Normal sizing (max 3 MNQ)', recovery: 'Recovery martingale (max 30 MNQ)' };
    for (const k of ['normal', 'recovery']) {
      const r = s.mc[k]; if (!r) continue;
      const row = el('div', { class: 'bt-mc' }, c);
      el('div', { class: 'bt-mcl' }, row, names[k]);
      const bar = el('div', { class: 'bt-stack' }, row);
      [['pass', POS], ['fail', NEG], ['timeout', NEU]].forEach(([key, col]) => {
        if (r[key] <= 0) return;
        const seg = el('div', { class: 'bt-seg', style: `width:${r[key] * 100}%;background:${col}` }, bar);
        hover(seg, [pct(r[key]), key]);
      });
      if (basePass != null) el('div', { class: 'bt-base', style: `left:${basePass * 100}%` }, bar);
      el('div', { class: 'bt-mcv' }, row, `pass ${pct(r.pass)} · fail ${pct(r.fail)} · timeout ${pct(r.timeout)} · median days to pass ${r.median_days_to_pass ?? '–'}`);
    }
    const lg = el('div', { class: 'bt-legend' }, c);
    [['pass', POS], ['fail', NEG], ['timeout', NEU]].forEach(([k, col]) => { el('span', { class: 'k', style: `background:${col}` }, lg); el('span', {}, lg, k); });
    if (basePass != null) { el('span', { class: 'k ln', style: 'background:#fff' }, lg); el('span', {}, lg, 'baseline pass rate'); }
  }
  function fixedTable(parent, s) {
    const fx = s.mc_fixed; if (!fx) return;
    const rows = Object.keys(fx).map(Number).sort((a, b) => a - b).map(n => { const r = fx[n]; return [`${n} MNQ`, pct(r.pass), pct(r.fail), pct(r.timeout), r.median_days_to_pass == null ? '–' : Math.round(r.median_days_to_pass), r.median_days_to_fail == null ? '–' : Math.round(r.median_days_to_fail)]; });
    table(parent, 'Fixed size: MFFU Pro 50K evaluation (Monte Carlo, 60-day limit)', ['Size', 'Pass', 'Fail', 'Timeout', 'Median days to pass', 'Median days to fail'], rows);
  }
  function table(parent, title, head, rows) {
    const c = el('div', { class: 'bt-card bt-wide' }, parent);
    el('div', { class: 'bt-h' }, c, title);
    const w = el('div', { class: 'bt-tw' }, c), t = el('table', { class: 'bt-t' }, w);
    const tr = el('tr', {}, el('thead', {}, t)); head.forEach(h => el('th', {}, tr, h));
    const tb = el('tbody', {}, t);
    rows.forEach(r => { const x = el('tr', {}, tb); r.forEach(v => el('td', {}, x, v)); });
  }
  function kpis(parent, b) {
    const k = el('div', { class: 'bt-kpis' }, parent);
    [['Trades', b.n], ['Win rate', pct(b.win_rate)], ['Exp R (net)', f2(b.exp_R)], ['Profit factor', f2(b.pf)],
     ['Sharpe (daily)', f2(b.sharpe_daily)], ['Max DD', usd(b.max_dd_usd)], ['Max DD R', f2(b.max_dd_R)], ['Avg hold', b.hold_min_avg == null ? '–' : Math.round(b.hold_min_avg) + ' min']]
      .forEach(([l, v]) => { const t = el('div', { class: 'bt-kpi' }, k); el('div', { class: 'v' }, t, String(v ?? '–')); el('div', { class: 'l' }, t, l); });
  }
  function strategy(root, name, s, split, rep) {
    const mode = split.exit_mode, v = s.variants[mode], b = v.base;
    const sec = el('section', { class: 'bt-sec' }, root);
    el('h3', {}, sec, s.is_baseline ? 'BASELINE' : name);
    el('div', { class: 'bt-sub' }, sec, `${split.split} ${split.from} → ${split.to} · ${split.rth_days} RTH days` + (s.trades_per_week_median != null ? ` · median ${f2(s.trades_per_week_median).replace(/\.00$/, '')} trades/week` : ''));
    if (!b.n) { el('p', {}, sec, 'No trades.'); return; }
    kpis(sec, b);
    const grid = el('div', { class: 'bt-grid' }, sec);
    bars(grid, 'Monthly net $ (MNQ)', 'Project sizing, max 3 MNQ, net of costs. Blue = up month, orange = down month', s.monthly.map(m => ({ label: m.month.slice(2), value: m.usd, lines: [usd(m.usd), `${m.month} · ${m.n} trades · ${pct(m.win_rate)} wins · ${f2(m.net_R)} R`] })), { fy: v => '$' + Math.round(v) });
    if (s.charts.equity_usd) line(grid, 'Equity curve (cumulative net $)', 'Per trade, project sizing (max 3 MNQ), net of costs', s.charts.equity_usd, { color: POS, n: s.charts.n, fy: usd, fyAx: v => '$' + Math.round(v) });
    { const dd = s.charts.trade_dd || [], n = s.charts.n || dd.length;
      line(grid, 'Drawdown per trade (R)', 'Worst point of each trade on its own, capped at the stop (x = trade number, y floor −3R)', dd.map(v => Math.max(-3, v)), { color: NEG, area: true, n, lo: -3, hi: 0 }); }
    scatter(grid, 'R vs time in trade (size of R)', 'Each dot is a trade: |R| at exit, blue = win, orange = loss. Dotted = 1.8R benchmark', s.charts.scatter, 1.8);
    hist(grid, 'Time in trade (minutes)', 'Entry fill to exit', s.charts.hold_hist, { fx: v => Math.round(v) });
    const sl = s.slices || {};
    const sliceItems = [].concat(...['regime', 'htf', 'side'].map(k => (sl[k] || []).map(d => ({ label: d.key, value: d.exp_R, lines: [f2(d.exp_R) + ' R / trade', `${k}: ${d.key} · ${d.n} trades · ${pct(d.win_rate)} wins`] }))));
    bars(grid, 'Expectancy by regime, HTF bias and side', 'Net R per trade', sliceItems);
    const gp = rep.gate && rep.gate.baseline_mc_pass;
    mcCard(grid, s, s.is_baseline ? null : gp);
    fixedTable(sec, s);
    const vr = [];
    for (const m of ['fixed', 'scale'].filter(m => s.variants[m])) for (const [k, lab] of [['base', '1 tick'], ['stress', '2 ticks'], ['drop_top2', 'without top 2']]) {
      const x = s.variants[m][k]; vr.push([`${m}${m === mode ? ' (rule)' : ''}`, lab, x.n, pct(x.win_rate), f2(x.exp_R_gross), f2(x.exp_R), f2(x.pf), f2(x.sharpe_trade), f2(x.sharpe_daily), usd(x.max_dd_usd), f2(x.max_dd_R), x.max_loss_streak ?? '–', f2(x.avg_win_R), f2(x.avg_loss_R), x.hold_min_avg == null ? '–' : Math.round(x.hold_min_avg)]);
    }
    table(sec, 'Exit variants and cost sensitivity', ['Exit', 'Slippage', 'Trades', 'Win', 'Gross R', 'Net R', 'PF', 'Sharpe/trade', 'Sharpe daily', 'Max DD $', 'Max DD R', 'Loss streak', 'Avg win R', 'Avg loss R', 'Hold min'], vr);
    table(sec, 'Monthly summary', ['Month', 'Trades', 'Win', 'Net R', 'Exp R', '$ (max 3 MNQ)', 'Avg hold min'], s.monthly.map(m => [m.month, m.n, pct(m.win_rate), f2(m.net_R), f2(m.exp_R), usd(m.usd), Math.round(m.hold_min_avg)]));
  }
  function gateCard(root, gte) {
    if (!gte) return;
    const c = el('div', { class: 'bt-card bt-wide bt-gate ' + gte.status }, root);
    el('div', { class: 'bt-h' }, c, `${gte.kind} gate: ${gte.status.replace('_', ' ')}`);
    if (gte.status === 'no_candidate') el('div', { class: 'bt-sub' }, c, 'No candidate strategy is enabled yet (only the random baseline). Add a strategy, then run validate.');
    for (const [n, cand] of Object.entries(gte.candidates || {})) {
      el('div', { class: 'bt-sub' }, c, `${n}: ${cand.passed ? 'PASS' : 'fail'}`);
      const ul = el('ul', {}, c);
      cand.checks.forEach(k => el('li', { class: k.waived ? '' : k.ok ? 'ok' : 'no' }, ul, `${k.waived ? '–' : k.ok ? '✓' : '✗'} ${k.check}: ${typeof k.value === 'number' ? k.value.toFixed(3) : k.value} ${k.op} ${k.threshold}`));
      if (cand.top_sizes && cand.top_sizes.length) {
        el('div', { class: 'bt-sub' }, c, 'Top 3 fixed sizes for the MC check (pass rate over the random baseline at the same size). You choose one:');
        const ul2 = el('ul', {}, c);
        cand.top_sizes.forEach(r => el('li', { class: r.over_baseline >= 0.05 ? 'ok' : 'no' }, ul2, `${r.mnq} MNQ: pass ${pct(r.pass)} vs baseline ${pct(r.baseline_pass || 0)} (${r.over_baseline >= 0 ? '+' : ''}${pct(r.over_baseline)}) · fail ${pct(r.fail)} · median days to pass ${r.median_days_to_pass == null ? '–' : Math.round(r.median_days_to_pass)}`));
      }
    }
  }
  g.btRender = function (root, rep, splitName) {
    root.replaceChildren();
    if (!rep) { el('p', {}, root, 'No backtest report yet.'); return; }
    const m = rep.meta, names = Object.keys(rep.splits);
    const top = el('div', { class: 'bt-top' }, root);
    el('div', { class: 'bt-sub' }, top, `Rules v${m.rule_version} · config ${m.config_hash} · ${m.kind} run ${m.run_at.replace('T', ' ')} UTC${m.frozen ? ' · FROZEN' : ''}`);
    const sel = splitName && names.includes(splitName) ? splitName : names[names.length - 1];
    if (names.length > 1) {
      const tabs = el('div', { class: 'bt-tabs' }, top);
      names.forEach(n => { const b = el('button', { type: 'button', class: n === sel ? 'on' : '' }, tabs, n.replace('_', '-')); b.onclick = () => g.btRender(root, rep, n); });
    }
    gateCard(root, rep.gate);
    const sp = rep.splits[sel];
    for (const [n, s] of Object.entries(sp.strategies)) strategy(root, n, s, sp, rep);
  };
  g.BT_CSS = `.bt-top{display:flex;flex-wrap:wrap;gap:10px;align-items:center;justify-content:space-between;margin:4px 0 10px}
.bt-tabs button{background:transparent;border:1px solid rgba(255,255,255,.15);color:inherit;border-radius:8px;padding:4px 10px;margin-left:4px;cursor:pointer;font:inherit;font-size:12px}
.bt-tabs button.on{border-color:#FF7A1A;color:#FF9A4D}
.bt-sec{margin:14px 0 22px}.bt-sec h3{margin:0 0 2px;font-size:16px}
.bt-sub{color:${TXT};font-size:12px;margin:2px 0}.bt-note{color:${TXT};font-size:11px;margin-top:2px}
.bt-kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(108px,1fr));gap:8px;margin:10px 0}
.bt-kpi{background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.08);border-radius:10px;padding:8px 10px}
.bt-kpi .v{font-size:18px;font-weight:600}.bt-kpi .l{color:${TXT};font-size:11px}
.bt-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:10px}
.bt-card{background:rgba(255,255,255,.03);border:1px solid rgba(255,255,255,.08);border-radius:12px;padding:10px 12px;min-width:0}
.bt-wide{margin-top:10px}.bt-h{font-weight:600;font-size:13px}
.bt-svg{width:100%;height:auto;display:block;margin-top:4px}.bt-svg [tabindex]:focus{outline:1px solid #fff}
.bt-svg rect[tabindex]:hover{filter:brightness(1.25)}
.bt-ax{fill:${TXT};font-size:10px;font-family:inherit}
.bt-legend{display:flex;flex-wrap:wrap;gap:6px 10px;align-items:center;color:${TXT};font-size:11px;margin-top:4px}
.bt-legend .k{width:10px;height:10px;border-radius:2px;display:inline-block}.bt-legend .k.ln{height:2px;width:14px}
.bt-mc{margin:8px 0}.bt-mcl{font-size:12px}.bt-mcv{color:${TXT};font-size:11px;margin-top:2px}
.bt-stack{position:relative;display:flex;gap:2px;height:14px;border-radius:4px;overflow:visible;margin-top:3px}
.bt-seg{height:100%;border-radius:3px;min-width:2px}.bt-base{position:absolute;top:-3px;bottom:-3px;width:2px;background:#fff}
.bt-tw{overflow-x:auto}.bt-t{border-collapse:collapse;width:100%;font-size:11.5px;margin-top:6px;white-space:nowrap}
.bt-t th,.bt-t td{padding:4px 8px;border-bottom:1px solid rgba(255,255,255,.07);text-align:right}
.bt-t th:first-child,.bt-t td:first-child{text-align:left}.bt-t th{color:${TXT};font-weight:500}
.bt-gate ul{margin:4px 0 0;padding-left:16px;font-size:12px}.bt-gate li.ok{color:#9ad1ff}.bt-gate li.no{color:#ffb38a}
.bt-gate.pass{border-color:#338ced}.bt-gate.fail{border-color:#e76624}
.bt-tip{position:fixed;z-index:9999;pointer-events:none;display:none;background:#151a26;border:1px solid rgba(255,255,255,.15);border-radius:8px;padding:6px 8px;font-size:12px;color:#E8ECF5;max-width:260px}
.bt-tip div{color:${TXT};font-size:11px}`;
})(typeof window !== 'undefined' ? window : globalThis);
