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

/* ---------- scenes (all numbers come from window.LAB, the measured run) ---------- */
const range = (label, key, min, max, step, val, fmt) => ({ type: 'range', label, key, min, max, step, val, fmt });
const choice = (label, key, opts, val) => ({ type: 'choice', label, key, opts, val });
const NAMES = { bm25: 'BM25', minilm: 'MiniLM', bge: 'BGE-small', e5: 'E5-small', nomic: 'Nomic' };
const COL = { bm25: '#8FA3CF', minilm: '#4FD8FF', bge: '#3DDC97', e5: '#FFC857', nomic: '#FF6B6B' };
const MK = ['minilm', 'bge', 'e5', 'nomic'];
const pct = x => (100 * x).toFixed(0) + '%';
const rnd = s => () => (s = (s * 16807) % 2147483647) / 2147483647;
const sph = (th, ph, r) => [r * Math.cos(ph) * Math.cos(th), r * Math.sin(ph), r * Math.cos(ph) * Math.sin(th)];
const add = (a, b) => a.map((v, i) => v + b[i]);
const globe = (v, c, r, col = 'rgba(141,182,242,.22)') => {
  for (let k = -2; k <= 2; k++) { const ph = k * 0.45; v.path(Array.from({ length: 49 }, (_, i) => add(c, sph(i / 48 * 6.2832, ph, r))), col, 1, -0.3); }
  for (let m = 0; m < 8; m++) { const th = m / 8 * 3.1416; v.path(Array.from({ length: 49 }, (_, i) => add(c, sph(th, i / 48 * 6.2832, r))), col, 1, -0.3); }
};
const arrow = (v, a, b, col, lw = 4, r = 0.11) => { v.line(a, b, col, lw); v.ball(b, r, col, true); };
const SCENES = {};
/* grouped bars: one cluster per group along x, series side by side, so nothing hides behind */
const clusters = (v, groups, series, val, scale) => {
  const gw = 13 / groups.length, bw = gw * 0.82 / series.length; v.floor(0, 8, 1);
  groups.forEach((g, i) => { const cx = -6.5 + gw * (i + 0.5);
    series.forEach((s, j) => { const x = cx + (j - (series.length - 1) / 2) * bw, a = val(i, j), y = Math.max(0.05, a * scale); v.box(x, 0, 0, bw * 0.82, y, 0.7, s[1]); v.text([x, y + 0.27 + (j % 2) * 0.3, 0], (100 * a).toFixed(0), C.ice, 14); });
    v.text([cx, -0.55, 0.6], g, C.muted, 17); });
  series.forEach((s, j) => v.hud(0.035 + j * (series.length > 4 ? 0.13 : 0.16), 0.93, '■ ' + s[0], s[1], 18));
};
const FLAT = { yaw: -0.16, pitch: 0.24, zoom: 1.02, target: [0, 2.0, 0] };

/* 1: the real passage map */
SCENES[1] = { title: '1,500 filing passages, three axes', sub: '1,500 of the lab passages in the first three principal components (BGE-small)', cam: { yaw: 0.7, pitch: 0.42, zoom: 1.0, target: [0, 0.2, 0] }, spin: true,
  controls: [choice('Section', 'sec', [['all', 'All'], ['section_1', 'Business'], ['section_1A', 'Risk factors'], ['section_7', 'MD&A']], 'all')],
  draw(v, S) {
    const P = L.pca3, m = Math.max(...P.points.map(p => Math.max(...p.map(Math.abs)))), col = { section_1: '#4FD8FF', section_1A: '#FF6B6B', section_7: '#FFC857' };
    v.floor(-4, 6, 1);
    P.points.forEach((p, i) => { const s = P.section[i], on = S.sec === 'all' || S.sec === s; v.ball([p[0] / m * 6.2, p[1] / m * 4.2, p[2] / m * 6.2], on ? 0.075 : 0.035, on ? col[s] : '#2A3B7A'); });
    [['Business', '#4FD8FF'], ['Risk factors', '#FF6B6B'], ['MD&A', '#FFC857']].forEach(([t, c], i) => v.hud(0.035, 0.88 + i * 0.038, '● ' + t, c, 19));
    v.hud(0.97, 0.955, 'variance shown: ' + pct(P.explained.reduce((a, b) => a + b, 0)), C.muted, 18, 'right');
  } };

/* 2: cosine, dot, distance */
SCENES[2] = { title: 'Angle, length and distance', sub: 'Turn the passage vector: cosine sees the angle, the dot product also sees the length', cam: { yaw: -0.35, pitch: 0.35, zoom: 1.25, target: [0, 0.3, 0] }, anim: false,
  controls: [range('Angle', 'ang', 0, 180, 1, 38, x => x + '°'), range('Length of d', 'len', 0.4, 2, 0.05, 1.5, x => x.toFixed(2))],
  draw(v, S) {
    const R = 3, a = S.ang * Math.PI / 180, o = [0, 0, 0], q = [R, 0, 0], u = [R * Math.cos(a), R * Math.sin(a) * 0.8, R * Math.sin(a) * 0.6], d = u.map(x => x * S.len);
    v.floor(-3.4, 6, 1); globe(v, o, R);
    arrow(v, o, q, C.cyan); arrow(v, o, d, C.amber); v.ball(u, 0.09, C.white);
    v.line(q, d, C.coral, 2.5, [8, 7]); v.line(q, u, C.mint, 2.5, [8, 7]);
    v.path(Array.from({ length: 30 }, (_, i) => { const t = i / 29 * a; return [1.1 * Math.cos(t), 1.1 * Math.sin(t) * 0.8, 1.1 * Math.sin(t) * 0.6]; }), C.white, 2.5);
    v.text(add(q, [0.55, -0.25, 0]), 'q', C.cyan, 30); v.text(add(d, [0, 0.45, 0]), 'd', C.amber, 30); v.text(add(u, [-0.5, 0.2, 0]), 'd̂', C.white, 26);
    const c = Math.cos(a), dist = Math.sqrt(1 + S.len * S.len - 2 * S.len * c);
    [['cosine      ' + c.toFixed(3), C.white], ['dot product ' + (c * S.len).toFixed(3), C.amber], ['distance    ' + dist.toFixed(3), C.coral], ['unit dist.  ' + Math.sqrt(2 - 2 * c).toFixed(3), C.mint]].forEach(([t, col], i) => v.hud(0.035, 0.8 + i * 0.043, t, col, 21));
  } };

/* 3: concentration */
SCENES[3] = { title: 'Distances concentrate as dimensions grow', sub: 'Relative contrast (farthest minus nearest, over nearest) for random Gaussian points', cam: { yaw: -0.42, pitch: 0.38, zoom: 1.0, target: [0, 1.6, 0] },
  controls: [],
  draw(v) {
    const H = L.highdim, top = Math.log10(Math.max(...H.map(h => h.contrast)) * 10); v.floor(0, 8, 1);
    H.forEach((h, i) => { const x = -6.3 + i * 1.4, y = Math.max(0.08, Math.log10(h.contrast * 10) / top * 5); v.box(x, 0, 0, 0.9, y, 0.9, mix('#4FD8FF', '#4A6CF0', i / 9)); v.text([x, y + 0.35, 0], h.contrast >= 10 ? h.contrast.toFixed(0) : h.contrast.toFixed(2), C.ice, 19); v.text([x, -0.1, 1], 'd=' + h.d, C.muted, 16); });
    v.hud(0.035, 0.955, '10,000 points, 50 queries · log scale', C.muted, 18);
  } };

/* 4: pipeline */
SCENES[4] = { title: 'From filing to ranked passage', sub: 'The offline path builds the index; the online path embeds the question and scores it', cam: { yaw: -0.38, pitch: 0.55, zoom: 0.98, target: [0, 0.4, 0] }, anim: true,
  controls: [],
  draw(v, S, t) {
    v.floor(0, 8, 1);
    const D = L.data, st = [[-6, -2, 'Filings', D.filings + ' 10-K', '#4A6CF0'], [-2.4, -2, 'Passages', (D.distractors + D.gold_chunks).toLocaleString('en-US'), '#3B6CE0'], [1.2, -2, 'Encoder', 'ONNX, CPU', '#4FD8FF'], [4.8, -2, 'Index', 'unit vectors', '#3DDC97'], [-2.4, 2.4, 'Question', D.queries + ' labelled', '#FFC857'], [1.2, 2.4, 'Encoder', 'same model', '#4FD8FF'], [4.8, 2.4, 'Top k', 'cosine', '#FF6B6B']];
    st.forEach(([x, z, a, b, c], i) => { const h = i === 3 ? 1.9 : 1.1; v.box(x, 0, z, 2.1, h, 1.6, c); v.text([x, h + 1.35, z], a, C.white, 24, 'center', false); v.text([x, h + 0.9, z], b, C.ice, 17); });
    const flow = (p, q, col) => { v.line(p, q, shade(col, 1, 0.7), 2.5); for (let k = 0; k < 3; k++) { const f = (t * 0.35 + k / 3) % 1; v.ball(p.map((x, i) => x + (q[i] - x) * f), 0.11, col, true); } };
    flow([-4.9, 0.5, -2], [-3.5, 0.5, -2], C.cyan); flow([-1.3, 0.5, -2], [0.1, 0.5, -2], C.cyan); flow([2.3, 0.5, -2], [3.7, 0.5, -2], C.cyan);
    flow([-1.3, 0.5, 2.4], [0.1, 0.5, 2.4], C.amber); flow([2.3, 0.5, 2.4], [3.7, 0.5, 2.4], C.amber); flow([4.8, 0.5, -1.1], [4.8, 0.5, 1.5], C.mint);
  } };

/* 5: recall by corpus size */
SCENES[5] = { title: 'Recall at 5 falls as the corpus grows', sub: '150 FinanceBench questions; evidence pages plus 0 to 20,000 distractor passages (percent)', cam: FLAT, controls: [],
  draw(v) { const keys = ['bm25', ...MK]; clusters(v, L.scale.sizes.map(n => n.toLocaleString('en-US') + ' docs'), keys.map(k => [NAMES[k], COL[k]]), (i, j) => L.scale[keys[j]][i], 5.6); } };

/* 6: dimensionality */
SCENES[6] = { title: 'What survives when dimensions are removed', sub: 'Recall at 5 on the full corpus for ways of shortening a vector (percent)', cam: FLAT,
  controls: [choice('Model', 'm', MK.map(k => [k, NAMES[k]]), 'nomic')],
  draw(v, S) { const r = L.models[S.m].reduction, rows = [['matryoshka', 'Matryoshka', '#FF6B6B'], ['truncate', 'Cut tail', '#4FD8FF'], ['pca', 'PCA', '#3DDC97'], ['random', 'Random projection', '#FFC857']].filter(x => r[x[0]]);
    clusters(v, r.dims.map(d => d + ' dims'), rows.map(x => [x[1], x[2]]), (i, j) => r[rows[j][0]][i], 6.4); } };

/* 7: memory per vector */
SCENES[7] = { title: 'Bytes per vector against recall', sub: 'Block height is memory per passage; the label is recall at 5', cam: { yaw: -0.5, pitch: 0.42, zoom: 1.0, target: [0, 1.7, 0] },
  controls: [choice('Model', 'm', MK.map(k => [k, NAMES[k]]), 'bge')],
  draw(v, S) {
    const q = L.models[S.m].quant; v.floor(0, 8, 1);
    [['float32', 'float32', '#4A6CF0'], ['int8', 'int8', '#4FD8FF'], ['binary', 'binary', '#FF6B6B'], ['binary_rescore200', 'binary + rescore', '#3DDC97']].forEach(([k, name, c], i) => {
      const x = -4.8 + i * 3.2, y = Math.max(0.12, (q[k].bytes + (k === 'binary_rescore200' ? q.int8.bytes : 0)) / q.float32.bytes * 4.6); v.box(x, 0, 0, 1.7, y, 1.7, c);
      v.text([x, y + 1.15, 0], 'R@5 ' + pct(q[k].r5), C.white, 22); v.text([x, y + 0.7, 0], (k === 'binary_rescore200' ? q[k].bytes + ' + ' + q.int8.bytes : q[k].bytes) + ' B', C.ice, 17); v.text([x, -0.15, 1.7], name, c, 17); });
    v.hud(0.035, 0.955, 'binary + rescore stores the binary code plus an int8 copy of every passage', C.muted, 17);
  } };

/* 8: centring */
SCENES[8] = { title: 'Removing the direction every passage shares', sub: 'Recall at 5 before and after subtracting the mean passage vector', cam: { yaw: -0.55, pitch: 0.46, zoom: 0.95, target: [0, 1.5, 0] },
  controls: [choice('Codes', 'c', [['float', 'float32'], ['bin', 'binary']], 'float')],
  draw(v, S) {
    v.floor(0, 8, 1);
    MK.forEach((k, i) => { const a = S.c === 'float' ? L.retrieval[k].r5 : L.models[k].quant.binary.r5, b = S.c === 'float' ? L.extra[k].r5_centred : L.extra[k].binary_centred, x = -4.8 + i * 3.2;
      [[a, 1.1, '#4A6CF0'], [b, -1.1, '#3DDC97']].forEach(([val, z, c]) => { const y = val * 6; v.box(x, 0, z, 1.3, y, 1.3, c); v.text([x, y + 0.35, z], pct(val), C.ice, 17); });
      v.text([x, -0.15, 3], NAMES[k], COL[k], 19); });
    v.hud(0.035, 0.89, '■ as published', '#4A6CF0', 19); v.hud(0.035, 0.93, '■ centred', '#3DDC97', 19);
  } };

/* 9: failure probes */
SCENES[9] = { title: 'When the wrong sentence outranks the right one', sub: 'Percent of probes where an altered statement scores a higher cosine than a faithful paraphrase', cam: FLAT, controls: [],
  draw(v) { const kinds = [['negation', 'Negated'], ['number', 'Wrong number'], ['year', 'Wrong year'], ['company', 'Wrong company']];
    clusters(v, kinds.map(k => k[1]), MK.map(k => [NAMES[k], COL[k]]), (i, j) => L.models[MK[j]].probes[kinds[i][0]].beats_paraphrase, 4.8); } };

/* cover: a unit sphere of vectors, one query and its neighbours */
SCENES.cover = { title: 'Embeddings', sub: '', cam: { yaw: 0.55, pitch: 0.32, zoom: 1.08, target: [-3.4, 0.2, 0] }, controls: [],
  draw(v) {
    const c = [0, 0, 0], R = 4.1, r = rnd(11), q = [0.62, 0.55, 0.56].map(x => x / 1.0016);
    v.floor(-4.8, 9, 1.2); globe(v, c, R, 'rgba(79,216,255,.20)');
    const pts = Array.from({ length: 620 }, () => { const u = r() * 2 - 1, th = r() * 6.2832, s = Math.sqrt(1 - u * u); return [s * Math.cos(th), u, s * Math.sin(th)]; });
    for (let i = 0; i < 70; i++) { const p = q.map(x => x + (r() - 0.5) * 0.55), n = Math.hypot(...p); pts.push(p.map(x => x / n)); }
    const sim = p => p.reduce((a, x, i) => a + x * q[i], 0), near = [...pts].sort((a, b) => sim(b) - sim(a)).slice(0, 7);
    pts.forEach(p => { const s = sim(p); v.ball(p.map(x => x * R), s > 0.9 ? 0.085 : 0.055, mix('#2A3B7A', '#4FD8FF', (s + 0.2) / 1.2)); });
    near.forEach(p => { v.line(c, p.map(x => x * R), 'rgba(255,200,87,.55)', 2); v.ball(p.map(x => x * R), 0.13, '#FFC857', true); });
    arrow(v, c, q.map(x => x * R * 1.28), C.white, 6, 0.24); v.ball(c, 0.28, C.cyan, true);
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
