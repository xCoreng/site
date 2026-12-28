/* xCoreng 3D scenes: a small canvas renderer (orbit camera, painter's order) plus twelve scenes and the cover.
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

/* ---------- scenes: each draws into a View with state S and time t ---------- */
const sent = L.sent, n = sent.length;
const range = (label, key, min, max, step, val, fmt) => ({ type: 'range', label, key, min, max, step, val, fmt });
const choice = (label, key, opts, val) => ({ type: 'choice', label, key, opts, val });
const maxAbs = m => Math.max(...m.flat().map(Math.abs));

const SCENES = {};
SCENES[1] = { title: 'Tokens to vectors', sub: 'Six rows lifted out of the 29 x 32 embedding matrix E', cam: { yaw: -0.5, pitch: 0.55, zoom: 0.95, target: [0, 0.6, 0] },
  controls: [choice('Token', 'tok', sent.map((s, i) => [i, s]), 2)],
  draw(v, S) {
    v.floor(-0.05, 8, 1);
    const m = maxAbs(L.emb);
    for (let r = 0; r < L.words.length; r++) for (let c = 0; c < 32; c += 1) v.box(-9.2 + c * 0.13, 0, -2.6 + r * 0.18, 0.1, 0.08, 0.13, sent.includes(L.words[r]) ? C.royal : '#1B2A6B');
    v.text([v.narrow ? -6 : -7.2, v.narrow ? 1.6 : 1.0, -2.6], v.narrow ? 'E' : 'E  (|V| x d)', C.sky, 22);
    L.emb.forEach((row, i) => { const z = -3 + i * 1.2, on = i == S.tok; row.forEach((val, c) => { const h = Math.abs(val) / m * 1.5 + 0.04; v.box(-3 + c * 0.27, 0, z, 0.2, h, 0.42, val >= 0 ? (on ? C.cyan : C.royal) : (on ? C.coral : '#8B4A7A')); });
      v.text([-3.9, 0.35, z], sent[i], on ? C.cyan : C.ice, 22, 'right'); v.line([-5.1, 0.1, -2.6 + L.words.indexOf(sent[i]) * 0.18], [-3.7, 0.1, z], on ? C.cyan : 'rgba(141,182,242,.3)', on ? 3 : 1.5); });
    v.hud(0.03, 0.95, 'bar height = |component|, warm = negative');
  } };

SCENES[2] = { title: 'Positional information', sub: 'Each frequency pair of the sinusoidal code turns like a clock hand along the positions', cam: { yaw: -0.65, pitch: 0.34, zoom: 0.98, target: [0, 0, 0] }, anim: true,
  controls: [range('Position', 'pos', 0, 63, 1, 12, v => v)],
  draw(v, S) {
    const pairs = [[0, C.cyan, 'dims 0,1'], [4, C.amber, 'dims 4,5'], [8, C.mint, 'dims 8,9'], [12, C.coral, 'dims 12,13']];
    pairs.forEach(([d, col, name], k) => { const y0 = 2.9 - k * 2.05, pts = [];
      const f = Math.pow(10000, -d / 32);
      for (let p = 0; p <= 63 * 6; p++) { const u = p / 6, q = [-7 + u * 0.22, y0 + Math.cos(u * f) * 0.75, Math.sin(u * f) * 0.75]; if (p % 6 == 0) pts.push(q); if (p % 12 == 0) v.line([q[0], y0, 0], q, shade(col, 1, 0.22), 1); }
      const fine = []; for (let p = 0; p <= 63 * 6; p++) fine.push([-7 + p / 6 * 0.22, y0 + Math.cos(p / 6 * f) * 0.75, Math.sin(p / 6 * f) * 0.75]);
      v.line([-7.3, y0, 0], [7.2, y0, 0], 'rgba(141,182,242,.45)', 1.5); v.path(fine, col, 3.5);
      const h = pts[S.pos]; v.line([h[0], y0, 0], h, C.white, 3); v.ball(h, 0.17, col, true); v.text([7.4, y0, 0], name, col, 19, 'left'); });
    v.line([-7 + S.pos * 0.22, -4.4, 0], [-7 + S.pos * 0.22, 4.4, 0], 'rgba(244,248,255,.4)', 1.5, [6, 6]);
    v.hud(0.03, 0.95, 'position ' + S.pos + ' of 63, d = 32');
  } };

SCENES[3] = { title: 'Input representation', sub: 'The trained 29-word vocabulary projected on its first three principal components', cam: { yaw: 0.6, pitch: 0.3, zoom: 1.2, target: [0, 0, 0] }, spin: true,
  controls: [],
  draw(v) {
    const m = Math.max(...L.pca.flat().map(Math.abs)), P = L.pca.map(p => p.map(x => x / m * 4.6));
    v.floor(-4.8, 6, 1);
    [[[5.6, 0, 0], 'PC1'], [[0, 3.6, 0], 'PC2'], [[0, 0, 5.6], 'PC3']].forEach(([e, s]) => { v.line([0, 0, 0], e, C.line, 2); v.text(e, s, C.muted, 16); });
    const idx = sent.map(s => L.words.indexOf(s));
    P.forEach((p, i) => { const on = idx.indexOf(i); v.line([p[0], -4.8, p[2]], p, on >= 0 ? 'rgba(79,216,255,.5)' : 'rgba(141,182,242,.14)', 1.2, [4, 5]); v.ball(p, on >= 0 ? 0.24 : 0.13, on >= 0 ? C.cyan : C.royal, on >= 0); const off = v.narrow && on >= 0 ? [[-1.4, 0.2], [0.9, -0.5], [0.8, 1.2], [-0.6, -0.8], [1.2, 0.6], [-0.9, 0.7]][on] : [0, 0.42]; if (!v.narrow || on >= 0) v.text([p[0] + off[0], p[1] + off[1], p[2]], L.words[i], on >= 0 ? C.white : C.muted, on >= 0 ? 22 : 15, 'center', true, on >= 0 ? 100 : 0); });
    v.path(idx.map(i => P[i]), 'rgba(255,200,87,.85)', 2.5);
    v.hud(0.03, 0.95, 'amber path = reading order of the sentence');
  } };

function attn(layer, head, scale, mask) {
  const dk = 8;
  return L.S[layer][head].map((row, i) => softmax(row.map((s, j) => (mask && j > i) ? -1e9 : (scale ? s / Math.sqrt(dk) : s))));
}
function matrix(v, A, x0, y0, z0, cell, col, hmax, sel, labels) {
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { const a = A[i][j], x = x0 + j * cell, z = z0 + i * cell;
    v.box(x, y0, z, cell * 0.82, 0.05 + a * hmax, cell * 0.82, mix('#1B2A6B', col, 0.15 + a), sel < 0 || sel === i ? 1 : 0.28);
    if (labels && a >= 0.2 && (!labels.narrow || a >= 0.6 || sel === i)) v.text([x, y0 + a * hmax + 0.35, z], a.toFixed(2), C.white, 16); }
}
SCENES[4] = { title: 'Causal self-attention', sub: 'Attention weights: each row is a query token, each column a key it may read', cam: { yaw: -0.55, pitch: 0.72, zoom: 0.92, target: [0, 0.6, 0.3] },
  controls: [choice('Block', 'layer', [[0, '1'], [1, '2']], 1), choice('Head', 'head', [[0, '1'], [1, '2'], [2, '3'], [3, '4']], 0), choice('Divide by sqrt(d_k)', 'scale', [[1, 'on'], [0, 'off']], 1), choice('Causal mask', 'mask', [[1, 'on'], [0, 'off']], 1), choice('Query row', 'row', [[-1, 'all']].concat(sent.map((s, i) => [i, s])), -1)],
  draw(v, S) {
    const A = attn(S.layer, S.head, S.scale, S.mask), c = 1.25, x0 = -c * 2.5, z0 = -c * 2.5;
    v.floor(-0.05, 7, 1);
    matrix(v, A, x0, 0, z0, c, HEADS[S.head], 3, S.row, { narrow: v.narrow });
    sent.forEach((s, i) => { v.text([x0 - 1.1, 0.15, z0 + i * c], s, C.ice, 20, 'right'); v.text([x0 + i * c, 0.15, z0 + 5 * c + 1.15], s, C.sky, 19); });
    v.hud(0.97, 0.9, 'rows: query   columns: key', C.muted, 20, 'right');
    v.hud(0.03, 0.95, S.mask ? 'every entry above the diagonal is exactly zero' : 'mask off: what-if on the masked-trained weights, rows read the future', S.mask ? C.muted : C.coral);
  } };

SCENES[5] = { title: 'Multi-head attention', sub: 'Four heads of block 2 read the same sentence in parallel, then are concatenated and projected', cam: { yaw: -0.62, pitch: 0.42, zoom: 0.78, target: [0, -0.35, 0] },
  controls: [range('Separate the heads', 'gap', 0.6, 2.4, 0.05, 1.9, v => v.toFixed(2))],
  draw(v, S) {
    for (let h = 0; h < 4; h++) { const y = -3.4 + h * S.gap, c = 0.72, x0 = -5.4, z0 = -c * 2.5;
      v.box(-3.6, y - 0.14, 0, 4.7, 0.08, 4.7, '#16245E', 0.85);
      matrix(v, attn(1, h, 1, 1), x0, y, z0, c, HEADS[h], 0.75, -1, false);
      v.text([-6.6, y + 0.2, z0 + 3], 'head ' + (h + 1), HEADS[h], 20, 'right');
      v.line([-1.1, y, 0], [1.6, -0.2, -1.65 + h * 1.1], HEADS[h], 2.5);
      for (let k = 0; k < 8; k++) v.box(2.0 + k * 0.0, -0.8 + 0, -2.05 + h * 1.1 + k * 0.125, 0.5, 0.8, 0.1, HEADS[h]); }
    v.text([2, 0.75, 0], 'Concat  (8 x 4)', C.ice, 19);
    v.line([2.4, -0.4, 0], [4.1, -0.4, 0], C.sky, 3);
    v.box(4.7, -1.5, 0, 0.7, 2.6, 4.2, C.royal, 0.9); v.text([4.7, 1.9, 0], 'W_O', C.white, 24);
    v.line([5.1, -0.4, 0], [6.4, -0.4, 0], C.sky, 3);
    for (let k = 0; k < 32; k++) v.box(6.7, -0.8, -2 + k * 0.13, 0.4, 0.8, 0.09, C.cyan);
    v.text([7.1, -1.5, 0], 'n x d', C.cyan, 19);
  } };

const gelu = x => 0.5 * x * (1 + Math.tanh(Math.sqrt(2 / Math.PI) * (x + 0.044715 * x ** 3)));
SCENES[6] = { title: 'Position-wise feed-forward network', sub: 'Each token on its own: widen 32 to 128, bend with GELU, narrow back to 32', cam: { yaw: -0.42, pitch: 0.3, zoom: 0.93, target: [0, 0.4, 0] },
  controls: [range('Input value to GELU', 'x', -3, 3, 0.1, 1, v => v.toFixed(1)), choice('Token', 'tok', sent.map((s, i) => [i, s]), 3)],
  draw(v, S) {
    v.floor(-3, 8, 1);
    const inp = L.input[S.tok], m = Math.max(...inp.map(Math.abs));
    for (let k = 0; k < 32; k++) { v.box(-6.6, -1, -2 + k * 0.13, 0.4, 0.15 + Math.abs(inp[k]) / m * 1.3, 0.09, C.royal); v.box(6.6, -1, -2 + k * 0.13, 0.4, 0.8, 0.09, C.mint); }
    for (let k = 0; k < 128; k++) { const col = k % 16; v.box(-2.9 + Math.floor(k / 16) * 0.22, -1, -2.4 + col * 0.32, 0.14, 0.8, 0.22, mix(C.royal, C.cyan, k / 128)); }
    [[-6.2, -3.1], [-0.9, 0.3], [4.2, 6.2]].forEach(([a, b]) => v.line([a, -0.6, 0], [b, -0.6, 0], C.sky, 3));
    v.text([-6.6, 1.5, 0], 'x  (32)', C.ice); v.text([-2.1, 0.6, 0], 'x W1 + b1  (128)', C.ice); v.text([6.6, 0.8, 0], 'W2, out (32)', C.ice);
    const pts = []; for (let x = -3; x <= 3.001; x += 0.15) pts.push([2.3 + x * 0.55, -0.6 + gelu(x) * 0.8, 0]);
    v.line([0.5, -0.6, 0], [4.1, -0.6, 0], C.line, 1.5); v.line([2.3, -1.4, 0], [2.3, 2.1, 0], C.line, 1.5); v.path(pts, C.amber, 4);
    const q = [2.3 + S.x * 0.55, -0.6 + gelu(S.x) * 0.8, 0]; v.ball(q, 0.17, C.white, true);
    v.text([2.3, 2.6, 0], 'GELU(' + S.x.toFixed(1) + ') = ' + gelu(S.x).toFixed(3), C.amber, 22);
  } };

SCENES[7] = { title: 'The Transformer block', sub: 'The residual stream of the sentence through two pre-norm blocks (vector length per token)', cam: { yaw: -0.58, pitch: 0.4, zoom: 0.9, target: [0, 0.7, 0] },
  controls: [range('Stage shown', 'stage', 0, 2, 1, 2, v => ['input', 'after block 1', 'after block 2'][v])],
  draw(v, S) {
    v.floor(0, 8, 1);
    const stages = [L.input, L.hidden[0], L.hidden[1]], norm = r => Math.hypot(...r), m = Math.max(...stages.flat().map(norm));
    stages.forEach((st, s) => { const x = -6 + s * 6, on = s <= S.stage;
      st.forEach((row, i) => { const z = -3 + i * 1.2; v.box(x, 0, z, 0.8, norm(row) / m * 3.4, 0.8, on ? [C.royal, C.cyan, C.mint][s] : '#1B2A6B', on ? 1 : 0.4);
        if (s == 0) v.text([x - 1.0, 0.2, z], sent[i], C.ice, 19, 'right'); if (s < 2) v.line([x + 0.4, 0.3, z], [x + 5.6, 0.3, z], s < S.stage ? C.sky : C.line, 2); });
      v.text([x, 4.3, 0], ['input', 'block 1', 'block 2'][s], on ? C.white : C.muted, 22); });
    [-3, 3].forEach((x, b) => { v.box(x - 0.7, 0.9, 0, 0.7, 0.55, 7, C.royal, b < S.stage ? 0.75 : 0.2); v.box(x + 0.7, 0.9, 0, 0.7, 0.55, 7, C.amber, b < S.stage ? 0.75 : 0.2);
      v.text([x - 0.8, 2.1, -3.4], 'LN+MHA', C.sky, 17); v.text([x + 0.9, 2.1, 3.4], 'LN+FFN', C.amber, 17); });
    v.hud(0.03, 0.95, 'x + sublayer(LayerNorm(x)): the identity path never closes');
  } };

function topk(p, k) { return p.map((v, i) => [v, L.words[i]]).sort((a, b) => b[0] - a[0]).slice(0, k); }
SCENES[8] = { title: 'Next-token prediction', sub: 'Softmax over the vocabulary at every position of the sentence: the six likeliest tokens', cam: { yaw: -0.38, pitch: 0.42, zoom: 0.9, target: [0, 1.4, 0] },
  controls: [range('Read up to', 'pos', 0, 4, 1, 3, v => sent.slice(0, v + 1).join(' '))],
  draw(v, S) {
    v.floor(0, 8, 1);
    for (let p = 0; p <= 4; p++) { const z = -3.6 + p * 1.8, on = p == S.pos;
      topk(softmax(L.logits[p]), 6).forEach(([pr, w], k) => { const x = -4.2 + k * 2; v.box(x, 0, z, 0.95, 0.04 + pr * 4, 0.7, on ? mix(C.royal, C.cyan, pr * 1.6) : '#233A85', on ? 1 : 0.55);
        if (on) { v.text([x, pr * 4 + 0.75, z], w, C.white, 20); v.text([x, pr * 4 + 0.35, z], pr.toFixed(3), C.cyan, 17); } });
      v.text([-6, 0.2, z], 'after ' + sent[p], on ? C.cyan : C.muted, 18, 'right'); }
  } };

SCENES[9] = { title: 'Loss and backpropagation', sub: 'The measured cross-entropy over 900 updates, and the gradient travelling back through the model', cam: { yaw: 0, pitch: 0.3, zoom: 0.93, target: [0, 0.6, 0] }, anim: true,
  controls: [range('Training step', 'step', 0, 899, 1, 120, v => v)],
  draw(v, S, t) {
    v.floor(-3, 8, 1);
    const lx = i => -7 + i / 899 * 14, ly = l => -3 + Math.log10(l / 0.45) / Math.log10(4.6 / 0.45) * 3.6;
    const pts = L.loss.map((l, i) => [lx(i), ly(l), 2.6]); v.path(pts.filter((_, i) => i % 6 == 0 || i == 899), C.cyan, 3.5);
    v.line([-7, ly(L.floor), 2.6], [7, ly(L.floor), 2.6], C.mint, 2, [8, 6]); v.text([0, ly(L.floor) - 0.4, 2.6], 'entropy floor ' + L.floor.toFixed(3), C.mint, 17);
    v.ball(pts[S.step], 0.18, C.white, true); v.text([lx(S.step), ly(L.loss[S.step]) + 0.6, 2.6], 'loss ' + L.loss[S.step].toFixed(3), C.white, 21);
    const names = ['embeddings', 'block 1', 'block 2', 'logits', 'loss'];
    names.forEach((s, i) => { const x = -6 + i * 3; v.box(x, 0.9, -1.5, 1.6, 1.3, 1.6, i == 4 ? C.coral : C.royal, 0.9); v.text([x, 2.75, -1.5], s, C.ice, 19);
      if (i < 4) { v.line([x + 0.8, 1.55, -1.5], [x + 2.2, 1.55, -1.5], C.line, 3); const g = Math.min(1, 0.25 + L.gnorm[S.step] / 2); for (let k = 0; k < 3; k++) { const u = ((t * 0.5 + k / 3) % 1); v.ball([x + 2.2 - u * 1.4, 1.55, -1.5 + 0.9], 0.06 + g * 0.09, C.amber, true); } } });
    if (!v.narrow) v.hud(0.03, 0.93, 'amber = gradient, from the loss back to E'); v.hud(0.97, 0.9, 'gradient norm ' + L.gnorm[S.step].toFixed(3), C.amber, 20, 'right');
  } };

SCENES[10] = { title: 'Optimisation with AdamW', sub: 'A measured two-dimensional slice of the loss around the training path', cam: { yaw: 0.55, pitch: 0.62, zoom: 0.76, target: [0, -0.3, 0] },
  controls: [range('Checkpoint', 'k', 0, 7, 1, 7, v => 'step ' + L.surf.steps[v])],
  draw(v, S) {
    const s = L.surf, N = s.x.length, zmin = Math.min(...s.z.flat()), zmax = Math.max(...s.z.flat());
    const X = a => (a - s.x[0]) / (s.x[N - 1] - s.x[0]) * 11 - 5.5, Z = b => (b - s.y[0]) / (s.y[N - 1] - s.y[0]) * 9 - 4.5;
    const Y = z => Math.log(z / zmin) / Math.log(zmax / zmin) * 4 - 1.4;
    for (let j = 0; j < N - 1; j++) for (let i = 0; i < N - 1; i++) { const q = [[i, j], [i + 1, j], [i + 1, j + 1], [i, j + 1]].map(([a, b]) => [X(s.x[a]), Y(s.z[b][a]), Z(s.y[b])]); const h = (q.reduce((u, p) => u + p[1], 0) / 4 + 1.4) / 4;
      v.poly(q, mix(mix('#14308A', C.cyan, h * 1.8), C.coral, (h - 0.55) * 2.2), 'rgba(214,230,255,.16)'); }
    const pts = s.path.map((p, i) => [X(p[0]), Y(s.path_loss[i]) + 0.22, Z(p[1])]);
    v.path(pts.slice(0, S.k + 1), C.white, 4, 1.2); pts.forEach((p, i) => { if (i <= S.k) v.ball(p, i == S.k ? 0.2 : 0.1, i == S.k ? C.amber : C.white, i == S.k); });
    v.text([pts[S.k][0], pts[S.k][1] + 0.7, pts[S.k][2]], 'step ' + s.steps[S.k] + ': ' + s.path_loss[S.k].toFixed(3), C.white, 21);
    v.hud(0.03, 0.95, 'height = log loss on the slice (a projection, not the full space)');
  } };

function sampling(T, topp, pos) {
  const p = softmax(L.logits[pos].map(z => z / T)), ord = p.map((v, i) => [v, i]).sort((a, b) => b[0] - a[0]);
  let c = 0; const keep = [];
  for (const [v, i] of ord) { keep.push([v, i]); c += v; if (c >= topp) break; }
  return { top: ord.slice(0, 6), keep: new Set(keep.map(k => k[1])), mass: c };
}
SCENES[11] = { title: 'Generation: cache, temperature, top-p', sub: 'Keys and values are kept for past tokens; the next token is sampled from the filtered distribution', cam: { yaw: -0.45, pitch: 0.42, zoom: 0.9, target: [0, 0.8, 0] },
  controls: [range('Tokens in cache', 'len', 1, 5, 1, 4, v => v), range('Temperature', 'T', 0.2, 3, 0.05, 1, v => v.toFixed(2)), range('top-p', 'p', 0.5, 1, 0.01, 0.9, v => v.toFixed(2))],
  draw(v, S) {
    v.floor(0, 8, 1);
    for (let i = 0; i < 6; i++) { const z = -3 + i * 1.1, on = i < S.len, last = i == S.len - 1;
      for (let h = 0; h < 4; h++) { v.box(-6.6 + h * 0.55, 0, z, 0.42, on ? 0.9 : 0.08, 0.8, on ? HEADS[h] : '#1B2A6B', on ? (last ? 1 : 0.55) : 0.5); }
      v.text([-7.3, 0.25, z], sent[i], on ? C.white : C.muted, 19, 'right'); }
    v.text([-5.8, 2, -3], 'KV cache', C.ice, 22);
    const s = sampling(S.T, S.p, S.len - 1);
    s.top.forEach(([pr, i], k) => { const x = -1.6 + k * 1.6, on = s.keep.has(i); v.box(x, 0, 0, 0.95, 0.05 + pr * 4.6, 0.95, on ? C.cyan : '#5B2A48', on ? 1 : 0.6); v.text([x, pr * 4.6 + 0.8, 0], L.words[i], on ? C.white : C.muted, 20); v.text([x, pr * 4.6 + 0.4, 0], pr.toFixed(3), on ? C.cyan : C.coral, 16); });
    v.hud(0.97, 0.9, 'kept: ' + s.keep.size + ' token(s), mass ' + s.mass.toFixed(3), C.cyan, 20, 'right');
    v.hud(0.03, 0.95, 'positions processed per step: 1 with cache, ' + S.len + ' without');
  } };

SCENES[12] = { title: 'From predictor to assistant', sub: 'Toy DPO: prefer "risk" over "options" after "the trader hedges", and watch where the mass goes', cam: { yaw: -0.4, pitch: 0.4, zoom: 0.9, target: [0, 1.3, 0] },
  controls: [range('DPO step', 'step', 0, 60, 1, 20, v => v)],
  draw(v, S) {
    v.floor(0, 8, 1);
    const h = L.dpo[S.step], base = L.dpo[0];
    const want = ['risk', 'options', 'trades', 'the'];
    let other = 1, other0 = 1;
    want.forEach((w, k) => { const i = L.words.indexOf(w), p = h.p_next[i], p0 = base.p_next[i], x = -4.6 + k * 2.3; other -= p; other0 -= p0;
      v.box(x, 0, -0.8, 1, 0.04 + p0 * 4, 0.9, '#3A4C8F', 0.6); v.box(x, 0, 0.6, 1, 0.04 + p * 4, 0.9, k == 0 ? C.mint : k == 1 ? C.coral : C.amber);
      v.text([x, p * 4 + 0.5, 0.6], p.toFixed(3), C.white, 19); v.text([x, -0.5, 1.6], w, C.ice, 21); });
    v.box(4.6, 0, -0.8, 1, 0.04 + other0 * 4, 0.9, '#3A4C8F', 0.6); v.box(4.6, 0, 0.6, 1, 0.04 + other * 4, 0.9, C.royal); v.text([4.6, Math.max(0, other) * 4 + 0.5, 0.6], Math.max(0, other).toFixed(3), C.white, 19); v.text([4.6, -0.5, 1.6], 'all else', C.ice, 21);
    v.hud(0.03, 0.93, 'back row: before   front row: step ' + S.step); v.hud(0.97, 0.9, 'loss ' + h.loss.toFixed(3) + '   KL to reference ' + h.kl.toFixed(3), C.amber, 20, 'right');
  } };

/* cover: twelve numbered platforms climbing a helix around a column of attention light */
SCENES.cover = { title: 'cover', cam: { yaw: -0.62, pitch: 0.55, zoom: 0.72, target: [-5.2, 0.2, -2.6] }, controls: [],
  draw(v) {
    v.floor(-4.6, 11, 1.2, 'rgba(74,108,240,.2)');
    const P = [];
    for (let i = 0; i < 12; i++) { const row = Math.floor(i / 4), k = i % 4, col4 = row % 2 ? 3 - k : k;
      const p = [-3.9 + col4 * 2.6, -3.9 + i * 0.52, 3.2 - row * 3.2]; P.push(p);
      const col = mix(C.royal, C.cyan, i / 11);
      v.box(p[0], -4.6, p[2], 1.7, p[1] + 4.6, 1.7, mix('#14246A', col, 0.3), 0.92); v.box(p[0], p[1], p[2], 1.9, 0.26, 1.9, col);
      v.text([p[0], p[1] + 0.95, p[2]], String(i + 1).padStart(2, '0'), i >= 8 ? C.amber : C.white, 30); }
    v.path(P.map(p => [p[0], p[1] + 0.32, p[2]]), 'rgba(244,248,255,.95)', 4, 2.5);
    P.forEach(p => v.ball([p[0], p[1] + 0.36, p[2]], 0.11, C.cyan, true));
    v.line([P[11][0], P[11][1] + 0.3, P[11][2]], [P[11][0], P[11][1] + 2.4, P[11][2]], C.cyan, 4);
    v.ball([P[11][0], P[11][1] + 2.6, P[11][2]], 0.45, C.cyan, true);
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
