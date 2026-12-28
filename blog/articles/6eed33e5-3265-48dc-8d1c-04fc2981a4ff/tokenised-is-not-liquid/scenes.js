/* xCoreng 3D scenes: a small canvas renderer (orbit camera, painter's order) plus nine scenes and the cover.
   Every number drawn comes from window.LAB (the measured lab run). No external library. */
(function () {
'use strict';
const L = window.LAB;
const C = { bg0: '#050A1C', bg1: '#0B1640', cyan: '#4FD8FF', royal: '#4A6CF0', sky: '#8DB6F2', ice: '#D6E6FF', coral: '#FF6B6B', mint: '#3DDC97', amber: '#FFC857', white: '#F4F8FF', muted: '#8FA3CF', line: '#2A3B7A' };
const HEADS = ['#4FD8FF', '#FFC857', '#3DDC97', '#FF6B6B'];
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const shade = (h, f, a = 1) => { const c = rgb(h).map(v => Math.round(clamp(f <= 1 ? v * f : v + (255 - v) * (f - 1), 0, 255))); return `rgba(${c[0]},${c[1]},${c[2]},${a})`; };
const mix = (a, b, t) => { const x = rgb(a), y = rgb(b); return '#' + x.map((v, i) => Math.round(v + (y[i] - v) * clamp(t, 0, 1)).toString(16).padStart(2, '0')).join(''); };
const softmax = z => { const m = Math.max(...z), e = z.map(v => Math.exp(v - m)), s = e.reduce((a, b) => a + b, 0); return e.map(v => v / s); };

/* ---------- renderer. World: x right, y up, z towards viewer. ---------- */
function View(ctx, W, H, o) {
  const cy = Math.cos(o.yaw), sy = Math.sin(o.yaw), cp = Math.cos(o.pitch), sp = Math.sin(o.pitch);
  const items = [];
  const rot = p => { const x = p[0] - o.target[0], y = p[1] - o.target[1], z = p[2] - o.target[2]; const x1 = x * cy - z * sy, z1 = x * sy + z * cy; return [x1, y * cp - z1 * sp, y * sp + z1 * cp]; };
  const unit = Math.min(W / 16, H / 10) * o.zoom;
  const proj = p => { const r = rot(p), d = 40, k = d / (d - r[2]); return [W / 2 + r[0] * unit * k, H / 2 - r[1] * unit * k, r[2], unit * k]; };
  const px = Math.max((W / (o.dpr || 1) < 600 ? 0.43 : 0.6) * (o.dpr || 1), Math.min(W / 1600, H / 900));
  const v = {
    narrow: W / (o.dpr || 1) < 600,
    poly(pts, fill, stroke, bias = 0, lw = 1) { const q = pts.map(proj); items.push({ z: q.reduce((a, b) => a + b[2], 0) / q.length + bias, f() { ctx.beginPath(); q.forEach((p, i) => i ? ctx.lineTo(p[0], p[1]) : ctx.moveTo(p[0], p[1])); ctx.closePath(); if (fill) { ctx.fillStyle = fill; ctx.fill(); } if (stroke) { ctx.strokeStyle = stroke; ctx.lineWidth = lw * px; ctx.stroke(); } } }); },
    box(x, y, z, w, h, d, col, a = 1) {
      const X = [x - w / 2, x + w / 2], Y = [y, y + h], Z = [z - d / 2, z + d / 2];
      const P = (i, j, k) => [X[i], Y[j], Z[k]];
      const faces = [[[P(0,1,0),P(1,1,0),P(1,1,1),P(0,1,1)], 1.22, [0,1,0]], [[P(0,0,1),P(1,0,1),P(1,1,1),P(0,1,1)], 0.92, [0,0,1]], [[P(1,0,0),P(1,0,1),P(1,1,1),P(1,1,0)], 0.64, [1,0,0]], [[P(0,0,0),P(0,0,1),P(0,1,1),P(0,1,0)], 0.64, [-1,0,0]], [[P(0,0,0),P(1,0,0),P(1,1,0),P(0,1,0)], 0.78, [0,0,-1]]];
      const c = rot([x, y + h / 2, z])[2];
      faces.forEach(([pts, f, n]) => { const nz = (n[0] * sy + n[2] * cy) * cp + n[1] * sp; if (nz > 0.01) v.poly(pts, shade(col, f, a), shade(col, 1.45, a * 0.55), (c - pts.reduce((s, p) => s + rot(p)[2], 0) / 4) * 0.9, 0.8); });
    },
    line(a, b, col, lw = 2, dash, bias = 0) { const p = proj(a), q = proj(b); items.push({ z: (p[2] + q[2]) / 2 + bias, f() { ctx.beginPath(); ctx.setLineDash(dash ? dash.map(n => n * px) : []); ctx.moveTo(p[0], p[1]); ctx.lineTo(q[0], q[1]); ctx.strokeStyle = col; ctx.lineWidth = lw * px; ctx.lineCap = 'round'; ctx.stroke(); ctx.setLineDash([]); } }); },
    path(pts, col, lw = 2, bias = 0) { for (let i = 1; i < pts.length; i++) v.line(pts[i - 1], pts[i], col, lw, null, bias); },
    ball(p, r, col, glow) { const q = proj(p); items.push({ z: q[2] + 0.05, f() { const R = r * q[3]; if (glow) { const g = ctx.createRadialGradient(q[0], q[1], 0, q[0], q[1], R * 3.2); g.addColorStop(0, shade(col, 1, 0.45)); g.addColorStop(1, shade(col, 1, 0)); ctx.fillStyle = g; ctx.beginPath(); ctx.arc(q[0], q[1], R * 3.2, 0, 7); ctx.fill(); }
      const g2 = ctx.createRadialGradient(q[0] - R * 0.35, q[1] - R * 0.35, R * 0.1, q[0], q[1], R); g2.addColorStop(0, shade(col, 1.7)); g2.addColorStop(0.55, col); g2.addColorStop(1, shade(col, 0.45)); ctx.fillStyle = g2; ctx.beginPath(); ctx.arc(q[0], q[1], R, 0, 7); ctx.fill(); } }); },
    text(p, s, col = C.ice, size = 20, align = 'center', mono = true, top = 0) { const q = proj(p); items.push({ z: 1e3 + top + q[2], f() { ctx.font = `600 ${size * px}px ${mono ? "JBM,monospace" : "SG,sans-serif"}`; ctx.textAlign = align; ctx.textBaseline = 'middle'; ctx.lineWidth = 4 * px; ctx.strokeStyle = 'rgba(5,10,28,.85)'; ctx.lineJoin = 'round'; ctx.strokeText(s, q[0], q[1]); ctx.fillStyle = col; ctx.fillText(s, q[0], q[1]); } }); },
    hud(x, y, s, col = C.muted, size = 20, align = 'left') { items.push({ z: 2e3, f() { ctx.font = `600 ${size * px}px JBM,monospace`; ctx.textAlign = align; ctx.textBaseline = 'middle'; ctx.fillStyle = col; ctx.fillText(s, x * W, y * H); } }); },
    floor(y, n, s, col = 'rgba(74,108,240,.22)') { for (let i = -n; i <= n; i++) { v.line([i * s, y, -n * s], [i * s, y, n * s], col, 1, null, -60); v.line([-n * s, y, i * s], [n * s, y, i * s], col, 1, null, -60); } },
    flush() { items.sort((a, b) => a.z - b.z).forEach(i => i.f()); items.length = 0; }
  };
  return v;
}

/* ---------- scenes (all numbers come from window.LAB) ---------- */
const SCENES = {};
const range = (label, key, min, max, step, val, fmt) => ({ type: 'range', label, key, min, max, step, val, fmt });
const choice = (label, key, opts, val) => ({ type: 'choice', label, key, opts, val });
const add = (a, b) => a.map((v, i) => v + b[i]);
const rnd = s => () => (s = (s * 16807) % 2147483647) / 2147483647;
const exitCol = u => u[3] ? '#FF6B6B' : u[2] >= 3 ? '#FFC857' : u[2] ? '#4A6CF0' : '#3DDC97';
const FLAT = { yaw: -0.2, pitch: 0.34, zoom: 0.98, target: [0, 1.6, 0] };
const legend = (v, items, x = 0.035, y = 0.93, dx = 0.19) => items.forEach(([t, c], i) => v.narrow ? v.hud(x + (i % 2) * 0.5, y - (Math.ceil(items.length / 2) - 1 - Math.floor(i / 2)) * 0.07, '■ ' + t, c, 17) : v.hud(x + i * dx, y, '■ ' + t, c, 18));
const hbars = (v, rows, max, fmt, len = 8) => rows.forEach(([name, val, col, note], i) => {
  const y = (rows.length - 1 - i) * 0.56 - 0.4, w = Math.max(0.04, val / max * len);
  v.box(-3.6 + w / 2, y, 0, w, 0.36, 0.6, col); v.text([-3.85, y + 0.18, 0.3], name, C.ice, 17, 'right'); v.text([-3.45 + w, y + 0.18, 0.3], note || fmt(val), C.white, 17, 'left'); });

SCENES[1] = { title: '17 funds, one lens', sub: 'Block height is gross yield; colour is the exit structure; the label below is the share looped on Kamino', cam: { yaw: -0.2, pitch: 0.62, zoom: 0.94, target: [0, 1.55, -0.6] },
  controls: [choice('Height', 'h', [['y', 'Gross yield'], ['l', 'Looped share']], 'y')],
  draw(v, S) {
    v.floor(0, 8, 1);
    const U = [...L.U].sort((a, b) => a[1] - b[1]);
    U.forEach((u, i) => { const back = i >= 9, k = back ? i - 9 : i, x = (back ? -5.6 : -6.6) + k * 1.55, z = back ? -4.2 : 2.8,
      val = S.h === 'y' ? u[1] / 13.62 * 3.0 : u[4] / 95 * 3.0, y = Math.max(0.08, val);
      v.box(x, 0, z, 0.9, y, 0.9, exitCol(u)); v.text([x, y + 0.86, z], u[0], C.white, 16); v.text([x, y + 0.44, z], S.h === 'y' ? u[1].toFixed(2) + '%' : u[4] + '%', C.ice, 15);
      v.text([x, -0.2, z + 0.75], u[4] ? u[4] + '% looped' : '', C.muted, 12); });
    legend(v, [['no lag', '#3DDC97'], ['1 to 2 months', '#4A6CF0'], ['3 months', '#FFC857'], ['gated', '#FF6B6B']], 0.035, v.narrow ? 0.13 : 0.955);
  } };

SCENES[2] = { title: 'How an exit is actually paid', sub: 'Only cash pays the queue; a gate can hold cash back; the secondary market sells time at a discount', cam: { yaw: -0.32, pitch: 0.55, zoom: 1.0, target: [0, 0.4, 0] }, anim: true, controls: [],
  draw(v, S, t) {
    v.floor(0, 8, 1);
    const st = [[-6, -1.5, 'Assets', 'loans, bills', '#4A6CF0', 2.2], [-2.6, -1.5, 'Receivables', 'sold, not settled', '#3B6CE0', 1.4], [0.8, -1.5, 'Cash', 'the only payer', '#3DDC97', 1.0], [4.6, -1.5, 'Holder', 'paid', '#D6E6FF', 0.8], [-2.6, 3, 'Secondary', 'price below NAV', '#FFC857', 0.9]];
    st.forEach(([x, z, a, b, c, h]) => { v.box(x, 0, z, 2.1, h, 1.6, c); v.text([x, h + 1.05, z], a, C.white, 24, 'center', false); v.text([x, h + 0.6, z], b, C.ice, 16); });
    const flow = (p, q, col, sp = 0.3) => { v.line(p, q, shade(col, 1, 0.7), 2.5); for (let k = 0; k < 3; k++) { const f = (t * sp + k / 3) % 1; v.ball(p.map((x, i) => x + (q[i] - x) * f), 0.11, col, true); } };
    flow([-4.9, 0.5, -1.5], [-3.7, 0.5, -1.5], C.sky, 0.14); flow([-1.5, 0.5, -1.5], [-0.3, 0.5, -1.5], C.sky, 0.18); flow([1.9, 0.5, -1.5], [3.5, 0.5, -1.5], C.mint);
    for (let i = 0; i < 7; i++) v.ball([2.7, 0.22, 0.2 + i * 0.5], 0.2, C.cyan); v.text([3.9, 0.6, 2.6], 'redemption queue', C.cyan, 17);
    v.box(2.3, 0, -1.5, 0.14, 1.7, 1.3, C.coral); v.text([2.3, 2.1, -1.5], 'gate', C.coral, 20);
    flow([2.5, 0.3, 3.2], [-1.4, 0.3, 3], C.amber);
  } };

const SHORT = ['Calm', 'Low inflows', 'Rate cut', '30% run', 'Freeze', 'Facility cut', 'Combined', 'Severe run', 'Unwind'];
SCENES[3] = { title: 'Score by fund and market condition', sub: 'Published score in each cell: blue is higher, amber and red are lower. Model outputs, not ratings', cam: { yaw: 0.0, pitch: 1.02, zoom: 0.56, target: [0, 0, 0.4] },
  controls: [],
  draw(v) {
    const names = Object.keys(L.T2);
    names.forEach((n, i) => { const z = -6.8 + i * (v.narrow ? 0.8 : 0.85); L.T2[n][0].forEach((s, j) => { const x = -5.4 + j * 1.35; v.box(x, 0, z, 1.0, s / 100 * 0.9, 0.6, s > 65 ? '#4FD8FF' : s > 45 ? '#FFC857' : '#FF6B6B'); if (!v.narrow) v.text([x, s / 100 * 0.9 + 0.05, z], String(s), '#FFFFFF', 13); });
      v.text([-6.2, 0.2, z], n, C.ice, 14, 'right'); v.text([6.4, 0.2, z], L.T2[n][1].toFixed(1), C.white, 14, 'left'); });
    SHORT.forEach((s, j) => v.text([-5.4 + j * 1.35, 0, (v.narrow ? 6.9 : 7.6) + (v.narrow ? 0 : (j % 2) * 0.7)], v.narrow ? String(j + 1) : s, C.muted, v.narrow ? 18 : 14));
    if (v.narrow) ['1 calm 2 low 3 cut 4 run 5 freeze', '6 facility 7 combined 8 severe 9 unwind'].forEach((t, i) => v.hud(0.03, 0.915 + i * 0.052, t, C.ice, 14));
    [['over 65', '#4FD8FF'], ['46 to 65', '#FFC857'], ['45 or less', '#FF6B6B']].forEach(([t, c], i) => v.hud(0.03, (v.narrow ? 0.08 : 0.5) + i * (v.narrow ? 0.065 : 0.045), '■ ' + t, c, v.narrow ? 16 : 18));
    if (!v.narrow) v.hud(0.97, 0.955, 'right column: reported median', C.muted, 17, 'right');
  } };

SCENES[4] = { title: 'What the score charges for a blemish', sub: 'Excess yield, points per year, that offsets each defect in an otherwise perfect fund (our calculation)', cam: { yaw: -0.14, pitch: 0.24, zoom: 1.0, target: [-0.3, 1.2, 0] }, controls: [],
  draw(v) { const e = L.score.excess_yield_needed_pct; hbars(v, [['1 month wait', e.wait_1_month, '#4FD8FF'], ['3 month wait', e.wait_3_months, '#4A6CF0'], ['17 month wait', e.wait_17_months, '#3B6CE0'], ['4% discount', e.discount_4pct, '#FFC857'], ['5% drawdown', e.drawdown_5pct, '#FF6B6B'], ['no liquidity cover', e.liquidity_cover_0, '#FF6B6B']], 3.4, x => x.toFixed(2) + ' pts'); } };

SCENES[5] = { title: 'Weighted scenario cells against the median', sub: 'Blue: published cells weighted by declared probabilities. Amber: reported median. Label: difference', cam: { yaw: -0.3, pitch: 0.42, zoom: 0.94, target: [0, 1.5, 0] }, controls: [],
  draw(v) {
    v.floor(0, 8, 1);
    const W = L.weights.scores, names = Object.keys(W).filter(n => !['USTB', 'USDY', 'wYLDS'].includes(n)).sort((a, b) => W[b].gap_declared_minus_p50 - W[a].gap_declared_minus_p50);
    names.forEach((n, i) => { const x = -6.6 + i * 1.02, a = W[n].declared / 100 * 4, b = W[n].reported_p50 / 100 * 4; v.box(x - 0.2, 0, 0, 0.34, a, 0.6, '#4A6CF0'); v.box(x + 0.2, 0, 0, 0.34, b, 0.6, '#FFC857');
      v.text([x, Math.max(a, b) + 0.35 + (i % 2) * 0.32, 0], W[n].gap_declared_minus_p50.toFixed(1), i < 2 ? C.coral : C.ice, 16); v.text([x, -0.25 - (i % 2) * 0.4, 1], n, C.muted, 13); });
    legend(v, [['weighted cells', '#4A6CF0'], ['reported median', '#FFC857']], 0.035, 0.94, 0.2);
  } };

SCENES[6] = { title: 'A gate turns the size of the crowd into time', sub: 'Months to full payment in our toy queue (illustrative parameters)', cam: { yaw: -0.42, pitch: 0.46, zoom: 0.96, target: [0, 1.4, 0] }, controls: [],
  draw(v) {
    v.floor(0, 8, 1);
    const names = [['daily, liquid', ''], ['1-month', 'settlement'], ['3-month', 'settlement'], ['5% gate', '2-month assets'], ['1.7% gate', '3-month assets']];
    names.forEach((n, i) => { const x = -5.6 + i * 2.8; [0, 1].forEach(k => { const r = L.queue.rows[i * 2 + k], m = r.months_to_full_payment, y = Math.max(0.08, m / 22 * 4.4), z = k ? -0.9 : 0.9; v.box(x, 0, z, 1.0, y, 1.0, k ? '#FF6B6B' : '#4FD8FF'); v.text([x, y + 0.35, z], m + ' mo', C.white, 19); });
      v.text([x, -0.25, 2.2], n[0], C.ice, 16); v.text([x, -0.65, 2.2], n[1], C.muted, 14); });
    legend(v, [['15% run', '#4FD8FF'], ['30% run', '#FF6B6B']], 0.035, 0.93, 0.16);
  } };

SCENES[7] = { title: 'Extra credit losses erode the headline', sub: 'Funds, of 13, still paid enough as the same extra annual loss is applied to all (our sensitivity)', cam: FLAT,
  controls: [],
  draw(v) { v.floor(0, 8, 1); const P = L.credit.paid_enough_by_extra_loss_pct;
    ['0', '0.5', '1', '2', '3', '4', '5'].forEach((k, i) => { const x = -5.4 + i * 1.8, n = P[k], y = Math.max(0.06, n / 13 * 4); v.box(x, 0, 0, 1.15, y, 1.15, mix('#FF6B6B', '#4FD8FF', n / 12)); v.text([x, y + 0.4, 0], String(n), C.white, 30); v.text([x, -0.3, 1.2], '+' + k + ' pt', C.muted, 18); });
  } };

SCENES[8] = { title: 'The oracle decides who sees the discount', sub: 'Toy cascade: exit discount to NAV, shown first without arbitrage capital (synthetic parameters)', cam: { yaw: -0.24, pitch: 0.34, zoom: 0.94, target: [0, 1.7, 0] },
  controls: [choice('Arbitrage capital', 'a', [['0', 'None'], ['0.02', '2% of supply']], '0')],
  draw(v, S) {
    v.floor(0, 8, 1);
    [0.15, 0.56, 0.95].forEach((l, i) => { [0.25, 1.0].forEach((d, j) => { const x = -5.2 + i * 4.6 + j * 2.1;
      ['market', 'nav'].forEach((o, k) => { const r = L.cascade.rows.find(q => q.looped === l && q.pool_depth_x_supply === d && q.arb_capital_x_supply === +S.a && q.oracle === o), y = Math.max(0.06, r.discount_pct / 100 * 4.2), X = x + (k - 0.5) * 0.85; v.box(X, 0, 0, 0.75, y, 0.75, k ? '#4FD8FF' : '#FF6B6B'); v.text([X, y + 0.3 + k * 0.32, 0], r.discount_pct.toFixed(1), C.ice, 15); });
      v.text([x, -0.25, 1.1], 'depth ' + d, C.muted, 14); });
      v.text([-4.15 + i * 4.6, -0.85, 1.4], Math.round(l * 100) + '% looped', C.white, 19); });
    v.hud(0.97, 0.955, 'labels in percent', C.muted, 17, 'right');
    legend(v, [['market oracle', '#FF6B6B'], ['NAV oracle', '#4FD8FF']], 0.035, 0.93, 0.18);
  } };

SCENES[9] = { title: 'How small a fall liquidates a maximum loop', sub: 'One minus max LTV over liquidation LTV, if collateral were marked at market price', cam: { yaw: -0.16, pitch: 0.26, zoom: 1.04, target: [-0.3, 0.7, 0] }, controls: [],
  draw(v) { const T = L.trigger_at_max_ltv_pct; hbars(v, [['AUTO  78 / 80', T.AUTO, '#FF6B6B'], ['PRIME  88 / 91', T.PRIME, '#FF6B6B'], ['PST  82 / 86', T.PST, '#FFC857'], ['ONyc  66 / 75', T.ONyc, '#4FD8FF']], 12.5, x => x.toFixed(1) + '% fall'); } };

/* cover: a queue of tokens before a narrow gate, slow assets behind it, a loop above the crowd */
SCENES.cover = { title: 'Tokenised Is Not Liquid', sub: '', cam: { yaw: -0.62, pitch: 0.42, zoom: 1.05, target: [-3.9, 1.4, 0] }, controls: [],
  draw(v) {
    const r = rnd(7);
    v.floor(0, 11, 1.1);
    const path = s => [-1.5 + s * 9.5, 0, 1.2 + Math.sin(s * 5.2) * 2.1 * Math.min(1, s * 1.6)];
    for (let i = 0; i < 26; i++) { const s = i / 25, p = path(s), col = i % 5 === 2 ? '#FFC857' : mix('#4FD8FF', '#4A6CF0', s); v.box(p[0] + 0.5, 0, p[2], 0.46, 0.16, 0.46, col); v.ball([p[0] + 0.5, 0.62, p[2]], 0.27, col, i < 6); }
    [-0.15, 2.55].forEach(z => v.box(-1.9, 0, z, 0.55, 3.9, 0.55, '#3B6CE0'));
    v.box(-1.9, 3.9, 1.2, 0.7, 0.5, 3.4, '#4A6CF0');
    for (let k = 0; k < 4; k++) v.line([-1.9, 0.9 + k * 0.75, 0.2], [-1.9, 0.9 + k * 0.75, 2.2], '#FF6B6B', 5);
    [[-4.4, 0.2, 2.6], [-4.5, 2.0, 1.8], [-4.2, -1.6, 3.2], [-6.3, 1.2, 3.8], [-6.4, -0.9, 2.2], [-6.2, 3.0, 1.4]].forEach(([x, z, h], i) => { v.box(x, 0, z, 1.45, h, 1.45, i % 2 ? '#2443A8' : '#1B2A6B'); v.box(x, h + 0.06, z, 1.1, 0.1, 1.1, '#8DB6F2'); });
    const ring = Array.from({ length: 70 }, (_, i) => { const a = 0.5 + i / 69 * 5.5; return [3.4 + Math.cos(a) * 2.4, 3.3 + Math.sin(a) * 1.25, 0.2]; });
    v.path(ring, '#FFC857', 6); const e = ring[69], d = ring[65];
    v.poly([[e[0] + (e[0] - d[0]) * 1.6, e[1] + (e[1] - d[1]) * 1.6, 0.2], [e[0] - 0.3, e[1] + 0.22, 0.2], [e[0] + 0.3, e[1] - 0.22, 0.2]], '#FFC857', null, 1);
    for (let i = 0; i < 60; i++) v.ball([-8 + r() * 17, 0.3 + r() * 4.8, -5 + r() * 2], 0.035, '#2A3B7A');
  } };

function paint(canvas, id, S, t, cam, dpr) {
  const ctx = canvas.getContext('2d'), W = canvas.width, H = canvas.height;
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  const g = ctx.createRadialGradient(W * 0.6, H * 0.3, 0, W * 0.5, H * 0.5, W * 0.75); g.addColorStop(0, '#13246A'); g.addColorStop(0.55, C.bg1); g.addColorStop(1, C.bg0);
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
  const v = View(ctx, W, H, Object.assign({ dpr }, cam)); SCENES[id].draw(v, S, t); v.flush();
}
const defaults = id => Object.fromEntries(SCENES[id].controls.map(c => [c.key, c.val]));
window.XC = { SCENES, paint, defaults, C };
})();
