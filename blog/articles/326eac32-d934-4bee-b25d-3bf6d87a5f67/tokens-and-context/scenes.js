/* xCoreng 3D scenes: canvas renderer and the figures of this article. Every number comes from window.LAB. */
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

/* ---------- scenes ---------- */
const SCENES = {};
const range = (label, key, min, max, step, val, fmt) => ({ type: 'range', label, key, min, max, step, val, fmt });
const choice = (label, key, opts, val) => ({ type: 'choice', label, key, opts, val });
const COL = [C.cyan, C.amber, C.mint, C.coral, C.sky, C.royal, '#B58BFF'];
const fmtN = x => x.toLocaleString('en-US');

/* 1. BPE: one row of pieces per word, plus the corpus size staircase */
SCENES[1] = { title: 'Merges turn bytes into pieces', sub: 'BPE trained on FOMC text before 2022, applied to words and to unseen 2022+ documents', cam: { yaw: -0.24, pitch: 0.66, zoom: 0.92, target: [0.2, 0.7, 0] },
  controls: [range('Merge rules applied', 'm', 0, 6, 1, 3, v => fmtN(L.bpe.curve[v].merges))],
  draw(v, S) {
    v.floor(-0.05, 9, 1);
    const c = L.bpe.curve[S.m], words = [' inflation', ' unemployment', ' securities', ' stablecoin', ' Selic'];
    words.forEach((w, r) => { const ps = c.demo[w], z = -4.6 + r * 2.15; let x = -7.6;
      ps.forEach((p, k) => { const wd = 0.36 * p.length + 0.18; v.box(x + wd / 2, 0, z, wd, 0.35, 0.8, COL[k % COL.length], 0.95); v.text([x + wd / 2, 0.62, z], p.replace('␣', '_'), C.white, 19, 'center', true, 10); x += wd + 0.14; });
      v.text([-8.1, 0.2, z], String(ps.length), C.cyan, 22, 'right'); });
    const max = L.bpe.curve[0].held_tokens;
    L.bpe.curve.forEach((d, i) => { const h = d.held_tokens / max * 4.6, x = 1.9 + i * 0.95, on = i === S.m; v.box(x, 0, 3.2, 0.7, h, 0.9, on ? C.cyan : C.royal, on ? 1 : 0.65); if (on) v.text([x, h + 0.55, 3.2], fmtN(d.held_tokens), C.white, 21, 'center', true, 50); });
    v.text([4.7, -0.55, 4.6], 'tokens in unseen documents', C.sky, 18);
    v.hud(0.03, 0.95, c.merges + ' merges, vocabulary ' + fmtN(c.vocab) + ', ' + (c.held_bytes / c.held_tokens).toFixed(2) + ' bytes per token');
  } };

/* 2. languages */
const TK = ['GPT-2', 'SmolLM2', 'o200k (gpt-oss)', 'Qwen2.5', 'DeepSeek-V3', 'mBERT (WordPiece)', 'XLM-R (unigram)'];
const LG = ['Portuguese (BR)', 'Spanish', 'French', 'German', 'Chinese', 'Japanese', 'Korean', 'Hindi', 'Arabic'];
SCENES[2] = { title: 'The language premium', sub: 'Tokens needed for the same 960 segments, relative to English (= 1.00)', cam: { yaw: -0.5, pitch: 0.5, zoom: 0.7, target: [0, 2.2, 0] },
  controls: [choice('Highlight', 't', [[-1, 'all']].concat(TK.map((t, i) => [i, t.replace(/ \(.*/, '')])), -1)],
  draw(v, S) {
    v.floor(0, 9, 1);
    TK.forEach((t, r) => { const z = -4.5 + r * 1.5, row = L.lang.tokenisers[t].ratio, on = S.t < 0 || S.t === r;
      LG.forEach((l, k) => { const x = -5.6 + k * 1.45, val = row[l], h = val * 0.68; v.box(x, 0, z, 0.8, h, 0.8, COL[r], on ? 0.95 : 0.14); if (on && (S.t === r || (r === 0 && val > 6 && S.t < 0) )) v.text([x, h + 0.4, z], val.toFixed(2), C.white, 18, 'center', true, 40); });
      v.text([-6.8, 0.25, z], t.replace(/ \(.*/, ''), on ? COL[r] : C.muted, 19, 'right'); });
    LG.forEach((l, k) => v.text([-5.6 + k * 1.45, -0.15, 5.7 + (k % 2) * 0.8], l.replace(' (BR)', ''), C.ice, 17));
    for (let k = 0; k < 9; k++) v.poly([[-6.2 + k * 1.45, 0.68, -5.2], [-4.9 + k * 1.45, 0.68, -5.2]], null, C.white, 0, 2);
    v.hud(0.03, 0.95, 'white dashes at the back mark English = 1.00');
  } };

/* 3. formats */
const FM = ['CSV', 'CSV, pt-BR numbers', 'Markdown table', 'JSON, compact', 'JSON, indented'];
SCENES[3] = { title: 'What a record costs', sub: 'Tokens per price record (7 fields), mean of 500 synthetic records', cam: { yaw: -0.42, pitch: 0.4, zoom: 0.95, target: [0, 1.6, 0] },
  controls: [choice('Tokeniser', 't', [['o200k (gpt-oss)', 'o200k'], ['Qwen2.5', 'Qwen2.5'], ['GPT-2', 'GPT-2'], ['XLM-R (unigram)', 'XLM-R']], 'o200k (gpt-oss)')],
  draw(v, S) {
    v.floor(0, 8, 1);
    FM.forEach((f, i) => { const x = -5.6 + i * 2.8, val = L.fmt.formats[f][S.t], k = Math.round(val);
      for (let j = 0; j < k; j += 2) v.box(x, j * 0.052, 0, 1.5, 0.08, 1.5, mix(C.cyan, C.coral, i / 4));
      v.text([x, k * 0.052 + 0.55, 0], val.toFixed(1), C.white, 27);
      v.text([x, -0.35, 1.7 + (i % 2) * 0.9], f.replace(' numbers', ''), C.ice, 18); });
    v.hud(0.03, 0.95, 'each slab is two tokens');
  } };

/* 4. window budget */
SCENES[4] = { title: 'One window, many tenants', sub: 'Illustrative allocation of an 8,192-token window: the documents get what is left', cam: { yaw: -0.55, pitch: 0.32, zoom: 0.95, target: [0, 0.3, 0] },
  controls: [range('Reserved for the answer', 'o', 0, 3000, 100, 1200, v => fmtN(v)), range('History', 'h', 0, 4000, 100, 1500, v => fmtN(v))],
  draw(v, S) {
    v.floor(-4.2, 8, 1);
    const fixed = [['instructions', 500, C.royal], ['tools', 700, '#B58BFF'], ['history', S.h, C.sky], ['question', 200, C.mint]];
    const margin = 300, docs = 8192 - fixed.reduce((a, f) => a + f[1], 0) - S.o - margin;
    const parts = fixed.concat([['documents', Math.max(0, docs), C.cyan], ['margin', margin, '#5B6A9C'], ['reserved output', S.o, C.amber]]);
    let y = -4; const sc = 8 / 8192; const lab = [];
    parts.forEach(([n, t, col]) => { const h = t * sc; if (h > 0) { v.box(0, y, 0, 3.6, Math.max(0.02, h - 0.05), 3.6, col, 0.9); lab.push([y + h / 2, n + '  ' + fmtN(t), col]); } y += h; });
    let prev = -9; lab.forEach(([yy, s, col], i) => { const ty = Math.max(yy, prev + 0.62); prev = ty; v.line([1.8, yy, 1.8], [3.7, ty, 1.8], col, 1.8, null, 6); v.text([3.9, ty, 1.8], s, col === '#5B6A9C' ? C.ice : col, 21, 'left', true, 50); });
    [[-2.2, -2.2], [2.2, -2.2], [-2.2, 2.2], [2.2, 2.2]].forEach(([x, z]) => v.line([x, -4, z], [x, 4.1, z], 'rgba(214,230,255,.7)', 2.5));
    v.path([[-2.2, 4.1, -2.2], [2.2, 4.1, -2.2], [2.2, 4.1, 2.2], [-2.2, 4.1, 2.2], [-2.2, 4.1, -2.2]], C.white, 3);
    v.text([-3, 4.1, 0], 'window 8,192', C.white, 22, 'right');
    v.hud(0.03, 0.95, docs < 0 ? 'over budget by ' + fmtN(-docs) + ' tokens' : 'room for documents: ' + fmtN(docs), docs < 0 ? C.coral : C.cyan);
  } };

/* 5. truncation: each tile is about 64 tokens */
SCENES[5] = { title: 'What the server actually read', sub: 'A 5,142-token prompt, window set to 2,048, Ollama 0.40.26 (a tile is about 64 tokens)', cam: { yaw: -0.3, pitch: 0.8, zoom: 0.93, target: [0, 0, 0.2] },
  controls: [choice('num_ctx', 'ctx', [[2048, '2,048'], [8192, '8,192']], 2048), choice('Fact placed at', 'at', [['start', 'start'], ['middle', 'middle'], ['end', 'end']], 'start')],
  draw(v, S) {
    v.floor(-0.3, 9, 1);
    const r = L.trunc.find(x => x.fact_at === S.at && x.num_ctx === S.ctx && x.endpoint === 'generate');
    const total = 81, read = Math.round(r.prompt_eval_count / 64), fact = S.at === 'start' ? 0 : S.at === 'middle' ? 40 : 80;
    for (let i = 0; i < total; i++) { const x = -6.2 + (i % 16) * 0.82, z = -2.6 + Math.floor(i / 16) * 1.05, seen = i >= total - read, isF = i === fact;
      v.box(x, seen ? 0 : -0.25, z, 0.66, isF ? 1.3 : 0.28, 0.82, isF ? C.amber : seen ? C.cyan : '#6B2A4E', seen || isF ? 1 : 0.7); }
    v.text([-6.2 + (fact % 16) * 0.82, 2, -2.6 + Math.floor(fact / 16) * 1.05], 'the fact', C.amber, 22);
    v.hud(0.03, 0.9, 'evaluated: ' + fmtN(r.prompt_eval_count) + ' of ' + fmtN(L.trunc.find(x => x.fact_at === S.at && x.num_ctx === 8192 && x.endpoint === 'generate').prompt_eval_count) + ' tokens', C.cyan);
    v.hud(0.03, 0.96, 'HTTP 200, answer: ' + r.answer.trim().slice(0, 24) + (r.correct ? '  (correct)' : '  (invented)'), r.correct ? C.mint : C.coral);
  } };

/* 6. position */
SCENES[6] = { title: 'Order beats position', sub: 'Current code returned, per position of the current notice, both prompt lengths together, Qwen2.5 1.5B', cam: { yaw: -0.52, pitch: 0.42, zoom: 0.95, target: [0, 1.6, 0] },
  controls: [choice('Prompt length', 'len', [[0, 'both'], [1000, '~1,000 tokens'], [4000, '~4,000 tokens']], 0)],
  draw(v, S) {
    v.floor(0, 8, 1);
    [0.05, 0.5, 0.95].forEach((p, i) => { [0, 1, 2].forEach(j => { const g = L.pos.filter(x => (!S.len || x.length === S.len) && x.pos === p && x.kind === j), d = { correct: g.reduce((a, q) => a + q.correct, 0), n: g.reduce((a, q) => a + q.n, 0) }, x = -5 + i * 5 + (j - 1) * 1.35, h = d.correct / d.n * 4.2;
        v.box(x, 0, 0, 1.05, Math.max(0.04, h), 1.1, [C.cyan, C.amber, C.coral][j]); v.text([x, h + 0.5, 0], d.correct + '/' + d.n, C.white, 21, 'center', true, 100); });
      v.text([-5 + i * 5, -0.45, 1.6], ['near the start', 'middle', 'near the end'][i], C.ice, 20); });
    v.hud(0.97, 0.8, 'cyan: only the current notice', C.cyan, 19, 'right'); v.hud(0.97, 0.855, 'amber: older notice after it', C.amber, 19, 'right'); v.hud(0.97, 0.91, 'coral: older notice before it', C.coral, 19, 'right');
  } };

/* 7. latency */
SCENES[7] = { title: 'Reading time grows with the prompt', sub: 'Prefill seconds against prompt tokens, four CPU cores, three runs per size', cam: { yaw: -0.3, pitch: 0.26, zoom: 0.93, target: [0, 1.2, 0] },
  controls: [],
  draw(v) {
    v.floor(-2, 8, 1);
    const tm = Math.max(...L.lat.map(d => d.prefill_s)), nm = 9000;
    const P = d => [-6.5 + d.tokens / nm * 13, -2 + d.prefill_s / tm * 6, 0];
    v.line([-6.5, -2, 0], [7, -2, 0], C.sky, 2.5); v.line([-6.5, -2, 0], [-6.5, 4.4, 0], C.sky, 2.5);
    L.lat.forEach(d => { const p = P(d); v.line([p[0], -2, 0], p, 'rgba(79,216,255,.3)', 3); v.ball(p, 0.17, C.cyan, true); });
    [256, 512, 1024, 2048, 4096, 8192].forEach((n, i) => { const g = L.lat.filter(d => d.target === n), t = g.map(d => d.tokens).sort((a, b) => a - b)[1], sec = g.map(d => d.prefill_s).sort((a, b) => a - b)[1], p = P({ tokens: t, prefill_s: sec });
      if (n >= 1024) { v.line([p[0] - 0.9, p[1], 0], [p[0] - 0.2, p[1], 0], C.white, 2); v.text([p[0] - 1.05, p[1], 0], (n <= 2048 ? 'median ' : '') + sec.toFixed(0) + ' s', C.white, 21, 'right', true, 80); }
      v.text([p[0], i === 1 ? -3.15 : -2.55, 0], fmtN(t), C.muted, 17); });
    v.text([7.2, -2, 0], 'tokens', C.sky, 18, 'left'); v.text([-6.5, 4.8, 0], 'seconds', C.sky, 18);
  } };

/* 8. budget coverage */
const PL = ['Most recent first', 'BM25', 'BM25 + MMR', 'BM25 + date header', 'BM25 + date header + MMR', 'Date filter, then BM25'];
SCENES[8] = { title: 'Which policy keeps the answer inside', sub: 'Share of 183 questions whose decision paragraph fits; highlighted: 8,000 tokens (FOMC, 2000 to 2024)', cam: { yaw: -0.6, pitch: 0.48, zoom: 0.85, target: [-0.8, 1.2, 0] },
  controls: [choice('Budget', 'b', [[-1, 'all'], [1000, '1,000'], [2000, '2,000'], [4000, '4,000'], [8000, '8,000']], 8000)],
  draw(v, S) {
    v.floor(0, 9, 1);
    const B = [1000, 2000, 4000, 8000];
    PL.forEach((p, r) => { const z = -4 + r * 1.55; B.forEach((b, k) => { const d = L.budget.coverage[p][b], x = -0.6 + k * 1.75, h = d.rate * 3.6, on = S.b < 0 || S.b === b;
          v.box(x, 0, z, 0.95, Math.max(0.04, h), 0.85, COL[k], on ? 0.95 : 0.14); if (S.b === b || (S.b < 0 && k === 3)) v.text([x, h + 0.35, z], Math.round(d.rate * 100) + '%', C.white, 19, 'center', true, 40); });
      v.text([-1.6, 0.2, z], p, C.ice, 17, 'right'); });
    B.forEach((b, k) => v.text([-0.6 + k * 1.75, -0.1, 5.1 + (k % 2) * 0.7], fmtN(b), COL[k], 19));
    v.hud(0.97, 0.9, S.b < 0 ? 'labels: 8,000-token budget' : 'budget ' + fmtN(S.b) + ' tokens', C.muted, 20, 'right');
  } };

/* cover: a tape of tokens running into a glass window; only what is inside is lit */
SCENES.cover = { title: 'cover', cam: { yaw: -0.5, pitch: 0.36, zoom: 0.86, target: [-4.6, 0.5, 0] }, controls: [],
  draw(v) {
    v.floor(-3.4, 14, 1.2, 'rgba(74,108,240,.18)');
    const words = ['rates', 'held', 'at', '4-3/4', 'to', '5', 'per', 'cent', ',', 'infl', 'ation', 'PETR', '4'];
    const P = i => { const u = i / 30; return [-9.5 + u * 16, -0.6 + Math.sin(u * 5.2) * 0.75, Math.cos(u * 4.1) * 1.1]; };
    for (let i = 0; i <= 30; i++) { const p = P(i), inside = i >= 16 && i <= 27, w = 0.42 + (i * 7 % 5) * 0.06;
      v.box(p[0], p[1], p[2], w, 0.62, 0.9, inside ? mix(C.cyan, C.royal, (i - 16) / 11) : (i < 16 ? '#7A2E52' : '#1B2A6B'), inside ? 1 : 0.8);
      if (inside && i % 3 === 1) v.text([p[0], p[1] + (i % 2 ? 1.15 : -0.55), p[2]], words[(i - 16) / 3 % words.length], C.white, 22); }
    const x0 = -9.5 + 15.5 / 30 * 16, x1 = -9.5 + 27.5 / 30 * 16, y0 = -2.6, y1 = 2.9, z0 = -2.1, z1 = 2.1;
    const q = (x, y, z) => [x, y, z];
    v.poly([q(x0, y0, z0), q(x1, y0, z0), q(x1, y1, z0), q(x0, y1, z0)], 'rgba(79,216,255,.07)', C.cyan, -3, 2);
    v.poly([q(x0, y0, z0), q(x1, y0, z0), q(x1, y0, z1), q(x0, y0, z1)], 'rgba(79,216,255,.12)', C.cyan, -3, 2);
    [[x0, y0], [x1, y0], [x0, y1], [x1, y1]].forEach(([x, y]) => v.line([x, y, z0], [x, y, z1], C.cyan, 3));
    v.path([q(x0, y0, z1), q(x1, y0, z1), q(x1, y1, z1), q(x0, y1, z1), q(x0, y0, z1)], C.white, 4, 6);
    v.text([(x0 + x1) / 2, y1 + 0.75, z1], 'CONTEXT WINDOW', C.cyan, 26);
    [[1.5, -2.2, 2.8], [3.4, -2.9, 3.3], [-0.4, -2.7, 2.4]].forEach((p, i) => { v.box(p[0] - 6, p[1], p[2], 0.6, 0.45, 0.7, '#7A2E52', 0.75); });
    v.text([-5.4, -2.9, 2.6], 'dropped', C.coral, 22);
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
