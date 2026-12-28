/* xCoreng 3D scenes: a small canvas renderer (orbit camera, painter's order) for two 3D scenes, flat 2D drawing for ten diagrams, and the cover.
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
function attn(layer, head, scale, mask) {
  const dk = 8;
  return L.S[layer][head].map((row, i) => softmax(row.map((s, j) => (mask && j > i) ? -1e9 : (scale ? s / Math.sqrt(dk) : s))));
}
function matrix(v, A, x0, y0, z0, cell, col, hmax, sel, labels) {
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { const a = A[i][j], x = x0 + j * cell, z = z0 + i * cell;
    v.box(x, y0, z, cell * 0.82, 0.05 + a * hmax, cell * 0.82, mix('#1B2A6B', col, 0.15 + a), sel < 0 || sel === i ? 1 : 0.28);
    if (labels && a >= 0.2 && (!labels.narrow || a >= 0.6 || sel === i)) v.text([x, y0 + a * hmax + 0.35, z], a.toFixed(2), C.white, 16); }
}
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

/* ---------- flat (2D) diagrams: logical canvas 1600 wide (720 on narrow screens) ---------- */
function Pen(c) {
  const p = {
    t(s, x, y, col = C.ice, size = 24, align = 'center', font = 'JBM', w = 600) { c.font = `${w} ${size}px ${font},monospace`; c.textAlign = align; c.textBaseline = 'middle'; c.fillStyle = col; c.fillText(s, x, y); },
    r(x, y, w, h, fill, stroke, rad = 6, lw = 1.5) { c.beginPath(); c.roundRect(x, y, Math.max(0, w), Math.max(0, h), Math.min(rad, Math.max(0, w) / 2, Math.max(0, h) / 2)); if (fill) { c.fillStyle = fill; c.fill(); } if (stroke) { c.strokeStyle = stroke; c.lineWidth = lw; c.stroke(); } },
    l(pts, col, lw = 2, dash) { c.beginPath(); c.setLineDash(dash || []); pts.forEach((q, i) => i ? c.lineTo(q[0], q[1]) : c.moveTo(q[0], q[1])); c.strokeStyle = col; c.lineWidth = lw; c.lineJoin = c.lineCap = 'round'; c.stroke(); c.setLineDash([]); },
    dot(x, y, r, col, ring) { c.beginPath(); c.arc(x, y, r, 0, 7); c.fillStyle = col; c.fill(); if (ring) { c.strokeStyle = ring; c.lineWidth = 2.5; c.stroke(); } },
    arrow(x1, y1, x2, y2, col, lw = 3) { const a = Math.atan2(y2 - y1, x2 - x1); p.l([[x1, y1], [x2, y2]], col, lw); c.beginPath(); c.moveTo(x2, y2); c.lineTo(x2 - 13 * Math.cos(a - 0.45), y2 - 13 * Math.sin(a - 0.45)); c.lineTo(x2 - 13 * Math.cos(a + 0.45), y2 - 13 * Math.sin(a + 0.45)); c.fillStyle = col; c.fill(); }
  };
  return p;
}
const diverge = (val, m) => mix('#10194A', val >= 0 ? C.cyan : C.coral, Math.abs(val) / m);
const flat = (id, o) => { SCENES[id] = Object.assign({ flat: true, cam: {} }, o); };

flat(1, { title: 'Tokens to vectors', sub: 'Six rows selected from the 29 x 32 embedding matrix E',
  controls: [choice('Token', 'tok', sent.map((s, i) => [i, s]), 2)],
  draw(p, S, B) {
    const m = maxAbs(L.emb), tok = +S.tok, E_ = L.words.length;
    const left = B.narrow ? null : { x: B.x, y: B.y + 36, w: 330, h: B.h - 80 };
    const rx = B.narrow ? B.x + 130 : B.x + 620, rw = B.x + B.w - rx, ry = B.y + 46, rh = Math.min(B.h - 130, 540), ch = rh / n, cw = rw / 32;
    if (left) { const h = left.h / E_, sel = sent.map(s => L.words.indexOf(s));
      p.t('E  (29 words x 32)', left.x + left.w / 2 + 40, B.y + 12, C.sky, 24);
      L.words.forEach((w, i) => { const on = sel.indexOf(i), y = left.y + i * h; p.r(left.x + 90, y + 1, left.w - 90, h - 2, on >= 0 ? (on === tok ? C.cyan : C.royal) : '#1B2A6B', null, 3);
        if (on >= 0) { p.t(w, left.x + 80, y + h / 2, on === tok ? C.cyan : C.ice, 17, 'right'); p.l([[left.x + left.w, y + h / 2], [left.x + left.w + 50, y + h / 2], [rx - 130, ry + on * ch + ch / 2]], on === tok ? C.cyan : 'rgba(141,182,242,.35)', on === tok ? 3 : 1.5); } }); }
    p.t(B.narrow ? '6 rows of E (row number at left)' : 'selected rows  (6 x 32)', rx + rw / 2, B.y + 12, C.sky, 24);
    sent.forEach((s, i) => { const y = ry + i * ch, on = i === tok; p.t(B.narrow ? s + ' ' + L.words.indexOf(s) : s, rx - 14, y + ch / 2, on ? C.cyan : C.ice, B.narrow ? 19 : 22, 'right');
      for (let c = 0; c < 32; c++) p.r(rx + c * cw + 1, y + 4, cw - 2, ch - 8, diverge(L.emb[i][c], m), null, 3);
      if (on) p.r(rx - 2, y + 1, rw + 4, ch - 2, null, C.white, 6, 3); });
    p.t('row "' + sent[tok] + '", first values: ' + L.emb[tok].slice(0, B.narrow ? 2 : 5).map(v => v.toFixed(3)).join(', ') + ' ...', rx + rw / 2, ry + rh + 32, C.ice, B.narrow ? 20 : 22);
    p.t('cyan = positive component, coral = negative, brighter = larger', B.x + B.w / 2, B.y + B.h - 8, C.muted, B.narrow ? 18 : 20);
  } });

flat(2, { title: 'Positional information', sub: 'Each frequency pair of the sinusoidal code turns like a clock hand along the positions', anim: false,
  controls: [range('Position', 'pos', 0, 63, 1, 12, v => v)],
  draw(p, S, B) {
    const pairs = [[0, C.cyan, 'dims 0,1'], [4, C.amber, 'dims 4,5'], [8, C.mint, 'dims 8,9'], [12, C.coral, 'dims 12,13']], rowH = (B.h - 70) / 4, dial = Math.min(rowH * 0.4, B.narrow ? 46 : 68);
    const x0 = B.x + 10, x1 = B.x + B.w - dial * 2 - 50, X = q => x0 + q / 63 * (x1 - x0);
    pairs.forEach(([d, col, name], k) => { const mid = B.y + 24 + rowH * k + rowH / 2, A = rowH * 0.34, f = Math.pow(10000, -d / 32);
      p.t(name, x0, mid - rowH / 2 + 6, col, 20, 'left'); p.l([[x0, mid], [x1, mid]], C.line, 1.5);
      const sn = [], cs = []; for (let q = 0; q <= 63.001; q += 0.25) { sn.push([X(q), mid - Math.sin(q * f) * A]); cs.push([X(q), mid - Math.cos(q * f) * A]); }
      p.l(sn, col, 3.5); p.l(cs, shade(col, 1, 0.55), 2.5, [7, 7]);
      p.dot(X(S.pos), mid - Math.sin(S.pos * f) * A, 8, col, C.white); p.dot(X(S.pos), mid - Math.cos(S.pos * f) * A, 6, shade(col, 0.6), C.white);
      const cx = B.x + B.w - dial - 8, a = S.pos * f; p.dot(cx, mid, dial, 'rgba(11,22,64,.9)', C.line); p.arrow(cx, mid, cx + Math.cos(a) * dial * 0.86, mid - Math.sin(a) * dial * 0.86, col, 4); });
    p.l([[X(S.pos), B.y + 24], [X(S.pos), B.y + B.h - 46]], 'rgba(244,248,255,.45)', 1.5, [6, 6]);
    p.t('position ' + S.pos + ' of 63, d = 32', x0, B.y + B.h - 10, C.muted, 20, 'left');
    p.t('solid = sine, dashed = cosine', x1, B.y + B.h - (B.narrow ? 36 : 10), C.muted, B.narrow ? 17 : 20, 'right');
  } });

flat(3, { title: 'Input representation', sub: 'The trained 29-word vocabulary projected on its first two principal components', controls: [],
  draw(p, S, B) {
    const xs = L.pca.map(q => q[0]), ys = L.pca.map(q => q[1]), mx = (Math.min(...xs) + Math.max(...xs)) / 2, my = (Math.min(...ys) + Math.max(...ys)) / 2;
    const k = Math.min((B.w - 120) / (Math.max(...xs) - Math.min(...xs)), (B.h - 110) / (Math.max(...ys) - Math.min(...ys)));
    const cx = B.x + B.w / 2 - mx * k, cy = B.y + (B.h - 40) / 2 + my * k;
    const P = L.pca.map(q => [cx + q[0] * k, cy - q[1] * k]), idx = sent.map(s => L.words.indexOf(s));
    p.l([[B.x + 10, cy], [B.x + B.w - 10, cy]], C.line, 1.5); p.l([[cx, B.y + 8], [cx, B.y + B.h - 48]], C.line, 1.5);
    p.t('PC1', B.x + B.w - 10, cy - 16, C.muted, 18, 'right');
    p.l(idx.map(i => P[i]), 'rgba(255,200,87,.85)', 3);
    const used = [[cx - 70, B.y, 140, 30]], size = i => idx.includes(i) ? (B.narrow ? 24 : 25) : (B.narrow ? 17 : 18);
    p.t('PC2', cx - 10, B.y + 14, C.muted, 18, 'right');
    P.forEach((q, i) => p.dot(q[0], q[1], idx.includes(i) ? 11 : 6, idx.includes(i) ? C.cyan : C.royal));
    const segs = idx.slice(1).map((j, k) => [P[idx[k]], P[j]]);
    const hits = (b, i, avoidPath) => b[0] < B.x || b[0] + b[2] > B.x + B.w || b[1] < B.y || b[1] + b[3] > B.y + B.h - 34 ||
      used.some(u => b[0] < u[0] + u[2] && u[0] < b[0] + b[2] && b[1] < u[1] + u[3] && u[1] < b[1] + b[3]) ||
      P.some((q, j) => j !== i && q[0] > b[0] - 9 && q[0] < b[0] + b[2] + 9 && q[1] > b[1] - 9 && q[1] < b[1] + b[3] + 9) ||
      (avoidPath && segs.some(([u, v]) => { for (let t = 0; t <= 1; t += 0.02) { const x = u[0] + (v[0] - u[0]) * t, y = u[1] + (v[1] - u[1]) * t; if (x > b[0] && x < b[0] + b[2] && y > b[1] && y < b[1] + b[3]) return true; } return false; }));
    const order = idx.concat(L.words.map((w, i) => i).filter(i => !idx.includes(i)));
    order.forEach(i => { const on = idx.includes(i), s = L.words[i], sz = size(i), w = s.length * sz * 0.62, h = sz * 1.1;
      let found = null;
      for (const avoidPath of [true, false]) { for (let r = 0; r <= 240 && !found; r += 8) for (const a of [-90, 90, 0, 180, -45, -135, 45, 135, -20, -160, 20, 160, -70, -110, 70, 110]) {
        const c = Math.cos(a * Math.PI / 180), d = Math.sin(a * Math.PI / 180), x = P[i][0] + c * (r + w / 2 + 12), y = P[i][1] + d * (r + h / 2 + 10), b = [x - w / 2, y - h / 2, w, h];
        if (!hits(b, i, avoidPath)) { found = [x, y, r, b]; break; } } if (found) break; }
      if (!found) return; const [x, y, r, b] = found; used.push(b);
      if (r > 10) p.l([P[i], [Math.max(b[0], Math.min(b[0] + b[2], P[i][0])), Math.max(b[1], Math.min(b[1] + b[3], P[i][1]))]], 'rgba(141,182,242,.55)', 1.2);
      p.t(s, x, y, on ? C.white : C.muted, sz); });
    if (window.XCDEBUG) window.XCDEBUG.labels = used.length - 1;
    p.t('amber path = reading order; same scale on both axes', B.x + 10, B.y + B.h - 10, C.muted, 20, 'left');
  } });

function grid(p, A, x0, y0, cell, col, sel, mask, numbers) {
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { const a = A[i][j], x = x0 + j * cell, y = y0 + i * cell, dim = sel >= 0 && sel !== i, masked = mask && j > i;
    p.r(x + 3, y + 3, cell - 6, cell - 6, masked ? '#0A1238' : shade(mix('#16245E', col, a), 1, dim ? 0.3 : 1), masked ? C.line : null, 8);
    if (masked) p.l([[x + 12, y + cell - 12], [x + cell - 12, y + 12]], C.line, 1.5);
    else if (numbers) p.t(a.toFixed(2), x + cell / 2, y + cell / 2, a > 0.55 ? '#06102E' : C.white, Math.min(26, cell * 0.28)); }
}
flat(4, { title: 'Causal self-attention', sub: 'Attention weights: each row is a query token, each column a key it may read',
  controls: [choice('Block', 'layer', [[0, '1'], [1, '2']], 1), choice('Head', 'head', [[0, '1'], [1, '2'], [2, '3'], [3, '4']], 0), choice('Divide by sqrt(d_k)', 'scale', [[1, 'on'], [0, 'off']], 1), choice('Causal mask', 'mask', [[1, 'on'], [0, 'off']], 1), choice('Query row', 'row', [[-1, 'all']].concat(sent.map((s, i) => [i, s])), -1)],
  draw(p, S, B) {
    const cell = Math.min((B.h - 105) / n, (B.w - 150) / n), x0 = B.x + (B.w - cell * n + 130) / 2, y0 = B.y + 56;
    grid(p, attn(S.layer, S.head, S.scale, S.mask), x0, y0, cell, HEADS[S.head], +S.row, !!+S.mask, true);
    p.t('keys (columns)', x0 + cell * n / 2, B.y + 8, C.sky, 22);
    sent.forEach((s, i) => { p.t(s, x0 + i * cell + cell / 2, y0 - 18, C.sky, Math.min(B.narrow ? 19 : 22, cell * 0.19)); p.t(s, x0 - 12, y0 + i * cell + cell / 2, C.ice, 22, 'right'); });
    if (!B.narrow) { p.t('queries (rows)', x0 - 190, y0 + cell * n / 2, C.ice, 22, 'right'); p.t('each row sums to 1', x0 + cell * n + 40, y0 + cell * n / 2, C.muted, 20, 'left'); }
    p.t(+S.mask ? (B.narrow ? 'above the diagonal: exactly zero' : 'every entry above the diagonal is exactly zero') : (B.narrow ? 'mask off: rows read the future' : 'mask off: what-if on the masked-trained weights, rows read the future'), B.x + B.w / 2, B.y + B.h - 12, +S.mask ? C.muted : C.coral, B.narrow ? 19 : 22);
  } });

const gelu = x => 0.5 * x * (1 + Math.tanh(Math.sqrt(2 / Math.PI) * (x + 0.044715 * x ** 3)));
flat(6, { title: 'Position-wise feed-forward network', sub: 'Each token on its own: widen 32 to 128, bend with GELU, narrow back to 32',
  controls: [range('Input value to GELU', 'x', -3, 3, 0.1, 1, v => v.toFixed(1)), choice('Token', 'tok', sent.map((s, i) => [i, s]), 3)],
  draw(p, S, B) {
    const inp = L.input[+S.tok], m = Math.max(...inp.map(Math.abs)), nw = B.narrow;
    const top = B.y + 40, hh = nw ? B.h * 0.46 : B.h - 90, U = B.w / 100;
    const col = (x, w, fill, label) => { for (let k = 0; k < 32; k++) p.r(x, top + k * hh / 32 + 1, w, hh / 32 - 2, fill(k), null, 2); p.t(label, x + w / 2, top - 20, C.ice, 22); };
    col(B.x + U * 2, U * (nw ? 10 : 5), k => diverge(inp[k], m), 'input (32)');
    const gx = B.x + U * (nw ? 34 : 16), gw = U * (nw ? 32 : 16); for (let k = 0; k < 128; k++) p.r(gx + (k % 8) * gw / 8 + 1, top + Math.floor(k / 8) * hh / 16 + 1, gw / 8 - 2, hh / 16 - 2, mix(C.royal, C.cyan, k / 128), null, 3);
    p.t('x W1 + b1 (128)', gx + gw / 2, top - 20, C.ice, 22);
    col(B.x + U * (nw ? 87 : 93), U * (nw ? 10 : 5), () => C.mint, 'out (32)');
    const q = nw ? { x: B.x + U * 8, y: top + hh + 70, w: B.w - U * 16, h: B.h - hh - 140 } : { x: B.x + U * 42, y: top + 30, w: U * 40, h: hh - 30 };
    const X = v => q.x + (v + 3) / 6 * q.w, Y = v => q.y + q.h - (v + 0.4) / 3.5 * q.h;
    p.l([[q.x, Y(0)], [q.x + q.w, Y(0)]], C.line, 2); p.l([[X(0), q.y], [X(0), q.y + q.h]], C.line, 2);
    const pts = []; for (let v = -3; v <= 3.001; v += 0.1) pts.push([X(v), Y(gelu(v))]); p.l(pts, C.amber, 5);
    p.dot(X(+S.x), Y(gelu(+S.x)), 11, C.white, C.amber);
    p.t('GELU(' + (+S.x).toFixed(1) + ') = ' + gelu(+S.x).toFixed(3), q.x + q.w / 2, q.y - 8, C.amber, 26);
    if (nw) { p.arrow(B.x + U * 15, top + hh / 2, gx - U * 3, top + hh / 2, C.sky); p.arrow(gx + gw / 2, top + hh + 4, gx + gw / 2, q.y - 30, C.sky); p.arrow(q.x + q.w - 10, q.y + 10, B.x + U * 92, top + hh + 8, C.sky); }
    else { p.arrow(B.x + U * 9, top + hh / 2, gx - U, top + hh / 2, C.sky); p.arrow(gx + gw + U, top + hh / 2, q.x - U, top + hh / 2, C.sky); p.arrow(q.x + q.w + U, top + hh / 2, B.x + U * 91, top + hh / 2, C.sky); }
    p.t((nw ? 'block input of "' : 'column shows the block input of "') + sent[+S.tok] + (nw ? '"; the FFN reads LN(r)' : '"; inside a block the FFN reads LN(r) after attention'), B.x + B.w / 2, B.y + B.h - 10, C.muted, nw ? 18 : 22);
  } });

flat(7, { title: 'The Transformer block', sub: 'The residual stream of the sentence through two pre-norm blocks (vector length per token)',
  controls: [range('Stage shown', 'stage', 0, 2, 1, 2, v => ['input', 'after block 1', 'after block 2'][v])],
  draw(p, S, B) {
    const stages = [L.input, L.hidden[0], L.hidden[1]], norm = r => Math.hypot(...r), m = Math.max(...stages.flat().map(norm)), cols = [C.royal, C.cyan, C.mint], nw = B.narrow;
    const y = B.y + 92, names = ['input', 'block 1', 'block 2'], U = B.w / 100;
    [0, 1].forEach(b => { const x = B.x + U * (4 + b * 48), w = U * 44, on = b < S.stage, a = on ? 1 : 0.3;
      p.r(x, B.y + 44, w, 96, null, on ? C.sky : C.line, 14); p.t('block ' + (b + 1), x + w / 2, B.y + 26, on ? C.white : C.muted, 22);
      p.l([[x - U * 3, y], [x + w + U * 2, y]], on ? C.ice : C.line, 4);
      [['LN+MHA', C.royal], ['LN+FFN', C.amber]].forEach(([s, col], k) => { const bx = x + w * (0.08 + k * 0.48), bw = w * 0.34;
        p.l([[bx - w * 0.03, y], [bx - w * 0.03, y - 28], [bx, y - 28]], on ? col : C.line, 2.5); p.r(bx, y - 44, bw, 32, shade(col, 1, a * 0.85), null, 8); p.t(s, bx + bw / 2, y - 28, on ? (k ? '#06102E' : C.white) : C.muted, nw ? 15 : 20);
        p.arrow(bx + bw, y - 28, bx + bw + w * 0.045, y - 4, on ? col : C.line, 2.5); p.dot(bx + bw + w * 0.05, y, 14, '#0B1640', on ? C.ice : C.line); p.t('+', bx + bw + w * 0.05, y, C.ice, 22); }); });
    const base = B.y + B.h - 62, hmax = base - (B.y + 205), gw = B.w / n;
    sent.forEach((s, i) => { const x = B.x + i * gw, tags = []; p.t(s, x + gw / 2, base + 22, C.ice, nw ? 19 : 23);
      stages.forEach((st, k) => { const v = norm(st[i]), h = v / m * hmax, bw = gw * 0.24, bx = x + gw * 0.12 + k * gw * 0.26, on = k <= S.stage;
        p.r(bx, base - h, bw, h, on ? cols[k] : '#1B2A6B', null, 5); if (on && (!nw || k === +S.stage)) tags.push([v.toFixed(1), bx + bw / 2, base - h - 14]); }); tags.forEach(q => p.t(q[0], q[1], q[2], C.white, 18)); });
    names.forEach((s, k) => { const x = B.x + B.w - (3 - k) * 150; p.r(x, B.y + 166, 18, 18, cols[k], null, 4); p.t(s, x + 26, B.y + 175, C.ice, 19, 'left'); });
    p.t(nw ? 'x + sublayer(LN(x)): identity path stays open' : 'x + sublayer(LayerNorm(x)): the identity path never closes', B.x + B.w / 2, B.y + B.h - 8, C.muted, nw ? 18 : 22);
  } });

function topk(pr, k) { return pr.map((v, i) => [v, L.words[i]]).sort((a, b) => b[0] - a[0]).slice(0, k); }
flat(8, { title: 'Next-token prediction', sub: 'Softmax over the vocabulary at every position of the sentence: the six likeliest tokens',
  controls: [range('Read up to', 'pos', 0, 4, 1, 3, v => sent.slice(0, v + 1).join(' '))],
  draw(p, S, B) {
    const nw = B.narrow, cw = B.w / 5;
    for (let q = 0; q <= 4; q++) { const x = B.x + q * cw, on = q === +S.pos, [pr, w] = topk(softmax(L.logits[q]), 1)[0];
      p.r(x + 6, B.y, cw - 12, 108, on ? '#1B2A6B' : '#0B1640', on ? C.cyan : C.line, 14, on ? 3 : 1.5);
      p.t('after ' + sent[q], x + cw / 2, B.y + 26, on ? C.cyan : C.muted, nw ? 14 : 21); p.t(w, x + cw / 2, B.y + 58, C.white, nw ? 20 : 28); p.t(pr.toFixed(3), x + cw / 2, B.y + 88, C.sky, nw ? 17 : 21); }
    const lx = B.x + (nw ? 140 : 250), bw = B.w - (nw ? 260 : 430), y0 = B.y + 175, rh = (B.h - 185) / 6;
    p.t('after "' + sent.slice(0, +S.pos + 1).join(' ') + '"', B.x + B.w / 2, B.y + 142, C.ice, nw ? 20 : 25);
    topk(softmax(L.logits[+S.pos]), 6).forEach(([pr, w], k) => { const y = y0 + k * rh; p.t(w, lx - 16, y + rh / 2, C.white, 24, 'right'); p.r(lx, y + 7, bw, rh - 14, '#101C55', null, 8); p.r(lx, y + 7, Math.max(4, bw * pr), rh - 14, mix(C.royal, C.cyan, pr * 1.6), null, 8); p.t(pr.toFixed(3), lx + bw + 14, y + rh / 2, C.cyan, 22, 'left'); });
  } });

flat(9, { title: 'Loss and backpropagation', sub: 'The measured cross-entropy over 900 updates, and the gradient travelling back through the model', anim: true,
  controls: [range('Training step', 'step', 0, 899, 1, 120, v => v)],
  draw(p, S, B, t) {
    const nw = B.narrow, ch = (B.h - 60) * 0.64, x0 = B.x + 70, x1 = B.x + B.w - 20;
    const X = i => x0 + i / 899 * (x1 - x0), Y = l => B.y + 20 + (1 - Math.log10(l / 0.45) / Math.log10(4.6 / 0.45)) * ch;
    [0.5, 1, 2, 4].forEach(v => { p.l([[x0, Y(v)], [x1, Y(v)]], 'rgba(74,108,240,.25)', 1.5); p.t(String(v), x0 - 12, Y(v), C.muted, 19, 'right'); });
    p.t('loss (log scale)', x0, B.y + 2, C.muted, 18, 'left'); p.t('900 updates', x1, Y(0.45) + 16, C.muted, 18, 'right');
    p.l([[x0, Y(L.floor)], [x1, Y(L.floor)]], C.mint, 2.5, [10, 8]); p.t('entropy floor ' + L.floor.toFixed(3), x1, Y(L.floor) + 22, C.mint, 20, 'right');
    p.l(L.loss.map((l, i) => [X(i), Y(l)]).filter((_, i) => i % 3 === 0 || i === 899), C.cyan, 4);
    p.dot(X(+S.step), Y(L.loss[S.step]), 10, C.white, C.cyan); p.t('loss ' + L.loss[S.step].toFixed(3), Math.min(x1 - 80, Math.max(x0 + 80, X(+S.step))), Y(L.loss[S.step]) - 30, C.white, 24);
    const names = ['embeddings', 'block 1', 'block 2', 'logits', 'loss'], y = B.y + 20 + ch + 80, gap = B.w / 5, bw = gap * 0.72;
    names.forEach((s, i) => { const x = B.x + i * gap + (gap - bw) / 2; p.r(x, y - 30, bw, 60, i === 4 ? C.coral : '#243A9A', C.sky, 12); p.t(s, x + bw / 2, y, C.white, nw ? 16 : 22);
      if (i < 4) { p.arrow(x + gap - 6, y, x + bw + 6, y, C.amber, 2.5); const g = Math.min(1, 0.25 + L.gnorm[S.step] / 2), u = (t * 0.6) % 1; p.dot(x + gap - u * (gap - bw), y, 4 + g * 7, C.amber); } });
    p.t(nw ? 'amber = gradient' : 'amber = gradient, from the loss back to E', B.x, B.y + B.h - 10, C.muted, 20, 'left'); p.t('gradient norm ' + L.gnorm[S.step].toFixed(3), B.x + B.w, B.y + B.h - 10, C.amber, 20, 'right');
  } });

function sampling(T, topp, pos) {
  const pr = softmax(L.logits[pos].map(z => z / T)), ord = pr.map((v, i) => [v, i]).sort((a, b) => b[0] - a[0]);
  let c = 0; const keep = [];
  for (const [v, i] of ord) { keep.push([v, i]); c += v; if (c >= topp) break; }
  return { top: ord.slice(0, 6), keep: new Set(keep.map(k => k[1])), mass: c };
}
flat(11, { title: 'Generation: cache, temperature, top-p', sub: 'Keys and values are kept for past tokens; the next token is sampled from the filtered distribution',
  controls: [range('Tokens in cache', 'len', 1, 5, 1, 4, v => v), range('Temperature', 'T', 0.2, 3, 0.05, 1, v => v.toFixed(2)), range('top-p', 'p', 0.5, 1, 0.01, 0.9, v => v.toFixed(2))],
  draw(p, S, B) {
    const nw = B.narrow, cache = nw ? { x: B.x + 130, y: B.y + 40, w: B.w - 140, h: 240 } : { x: B.x + 130, y: B.y + 60, w: 420, h: B.h - 130 }, rh = cache.h / 6, cw = cache.w / 4;
    p.t('KV cache: 1 of 2 blocks, 4 heads', cache.x + cache.w / 2, cache.y - 24, C.ice, 23);
    for (let i = 0; i < 6; i++) { const on = i < +S.len, last = i === S.len - 1, y = cache.y + i * rh;
      p.t(sent[i], cache.x - 14, y + rh / 2, on ? C.white : C.muted, 21, 'right');
      for (let h = 0; h < 4; h++) { p.r(cache.x + h * cw + 4, y + 4, cw - 8, rh - 8, on ? shade(HEADS[h], 1, last ? 1 : 0.45) : '#101C55', on ? null : C.line, 7); if (on) p.t('K,V', cache.x + h * cw + cw / 2, y + rh / 2, last ? '#06102E' : C.white, 17); } }
    const s = sampling(S.T, S.p, S.len - 1), ch = nw ? { x: B.x, y: cache.y + cache.h + 70, w: B.w, h: B.h - cache.h - 190 } : { x: B.x + 660, y: B.y + 70, w: B.w - 660, h: B.h - 190 }, gw = ch.w / 6, base = ch.y + ch.h;
    p.t('kept: ' + s.keep.size + ' token(s), mass ' + s.mass.toFixed(3), ch.x + ch.w / 2, ch.y - 30, C.cyan, 23);
    s.top.forEach(([pr, i], k) => { const x = ch.x + k * gw + gw * 0.16, w = gw * 0.68, h = Math.max(4, pr * (ch.h - 30)), on = s.keep.has(i); p.r(x, base - h, w, h, on ? C.cyan : '#5B2A48', null, 7); p.t(pr.toFixed(3), x + w / 2, base - h - 16, on ? C.cyan : C.coral, nw ? 18 : 21); p.t(L.words[i], x + w / 2, base + 24, on ? C.white : C.muted, nw ? 18 : 23); });
    p.l([[ch.x, base], [ch.x + ch.w, base]], C.line, 2);
    p.t('positions processed per step: 1 with cache, ' + S.len + ' without', B.x + B.w / 2, B.y + B.h - 10, C.muted, nw ? 19 : 22);
  } });

flat(12, { title: 'From predictor to assistant', sub: 'Toy DPO: prefer "risk" over "options" after "the trader hedges", and watch where the mass goes',
  controls: [range('DPO step', 'step', 0, 60, 1, 60, v => v)],
  draw(p, S, B) {
    const nw = B.narrow, h = L.dpo[S.step], base = L.dpo[0], want = ['risk', 'options', 'trades', 'the'];
    const vals = want.map(w => { const i = L.words.indexOf(w); return [w, base.p_next[i], h.p_next[i]]; });
    vals.push(['all else', Math.max(0, 1 - vals.reduce((a, v) => a + v[1], 0)), Math.max(0, 1 - vals.reduce((a, v) => a + v[2], 0))]);
    const ch = nw ? { x: B.x, y: B.y + 60, w: B.w, h: B.h * 0.5 - 90 } : { x: B.x, y: B.y + 60, w: B.w * 0.6, h: B.h - 180 }, gw = ch.w / 5, bot = ch.y + ch.h, cols = [C.mint, C.coral, C.amber, C.amber, C.royal];
    vals.forEach(([w, a, b], k) => { const x = ch.x + k * gw, bw = gw * 0.32; [[a, '#3A4C8F', 0.14], [b, cols[k], 0.52]].forEach(([v, col, o]) => { const hh = Math.max(3, v * (ch.h - 30)); p.r(x + gw * o, bot - hh, bw, hh, col, null, 6); }); p.t(a.toFixed(3), x + gw * 0.26, bot - Math.max(3, a * (ch.h - 30)) - 16, C.muted, nw ? 16 : 20); p.t(b.toFixed(3), x + gw * 0.74, bot - Math.max(3, b * (ch.h - 30)) - 16, C.white, nw ? 18 : 22); p.t(w, x + gw / 2, bot + 24, C.ice, nw ? 19 : 23); });
    p.l([[ch.x, bot], [ch.x + ch.w, bot]], C.line, 2); p.t('left bar: before   right bar: step ' + S.step, ch.x + ch.w / 2, B.y + 16, C.muted, 21);
    const q = nw ? { x: B.x + 50, y: bot + 100, w: B.w - 80, h: B.y + B.h - bot - 170 } : { x: B.x + B.w * 0.68, y: B.y + 60, w: B.w * 0.3, h: B.h - 180 };
    const X = i => q.x + i / 60 * q.w, Y = v => q.y + q.h - v * q.h;
    [0, 0.5, 1].forEach(v => { p.l([[q.x, Y(v)], [q.x + q.w, Y(v)]], C.line, 1.5); p.t(v.toFixed(1), q.x - 10, Y(v), C.muted, 18, 'right'); });
    [['risk', C.mint], ['options', C.coral]].forEach(([w, col], k) => { const i = L.words.indexOf(w); p.l(L.dpo.map((d, s) => [X(s), Y(d.p_next[i])]), col, 4); p.dot(X(+S.step), Y(h.p_next[i]), 8, col, C.white); p.t(w, q.x + q.w * (0.25 + k * 0.5), q.y - 22, col, 21); });
    p.t('DPO step 0 to 60', q.x + q.w / 2, q.y + q.h + 24, C.muted, 18);
    p.t('loss ' + h.loss.toFixed(3) + '   KL to reference ' + h.kl.toFixed(3), B.x + B.w / 2, B.y + B.h - 10, C.amber, 22);
  } });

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
  if (SCENES[id].flat) { const narrow = W / (dpr || 1) < 600, LW = narrow ? 720 : 1600, k = W / LW, pad = cam.pad || [22, 22];
    ctx.setTransform(k, 0, 0, k, 0, 0); SCENES[id].draw(Pen(ctx), S, { x: 30, y: pad[0], w: LW - 60, h: H / k - pad[0] - pad[1], narrow }, t); return; }
  const v = View(ctx, W, H, Object.assign({ dpr }, cam)); SCENES[id].draw(v, S, t); v.flush();
}
const defaults = id => Object.fromEntries(SCENES[id].controls.map(c => [c.key, c.val]));
window.XC = { SCENES, paint, defaults, C };
})();
