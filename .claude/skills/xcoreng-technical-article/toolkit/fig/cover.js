initFigure({ bg: true });
// remove footer (cover has its own layout): clear and redraw background only
while (layer.childNodes.length > 3) layer.removeChild(layer.lastChild);
const U = 44, c30 = Math.cos(Math.PI / 6), s30 = 0.5, OX = 1090, OY = 150;
const P = (x, y, z) => [OX + (x - y) * c30 * U, OY + (x + y) * s30 * U - z * U];
const poly = (pts, attrs) => el('polygon', Object.assign({ points: pts.map(p => p.join(',')).join(' ') }, attrs));
function shade(hex, f) { const n = parseInt(hex.slice(1), 16); let r = n >> 16, g = n >> 8 & 255, b = n & 255; r = Math.min(255, Math.round(r * f)); g = Math.min(255, Math.round(g * f)); b = Math.min(255, Math.round(b * f)); return `rgb(${r},${g},${b})`; }
el('defs').innerHTML = `
 <linearGradient id="topGloss" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#fff" stop-opacity=".35"/><stop offset=".5" stop-color="#fff" stop-opacity=".06"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>
 <radialGradient id="dieGlow" cx=".5" cy=".5" r=".6"><stop offset="0" stop-color="#7FE8FF"/><stop offset=".6" stop-color="#2F8CFF"/><stop offset="1" stop-color="#1B2A6B"/></radialGradient>
 <linearGradient id="vig" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#050A1C" stop-opacity=".97"/><stop offset=".42" stop-color="#050A1C" stop-opacity=".85"/><stop offset=".62" stop-color="#050A1C" stop-opacity="0"/></linearGradient>
 <linearGradient id="beam" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#4FD8FF" stop-opacity="0"/><stop offset="1" stop-color="#4FD8FF" stop-opacity="1"/></linearGradient>`;
function prism(x, y, w, d, h, col, o = {}) {
  const z0 = o.z0 || 0;
  const t = [P(x, y, z0 + h), P(x + w, y, z0 + h), P(x + w, y + d, z0 + h), P(x, y + d, z0 + h)];
  const r = [P(x + w, y, z0 + h), P(x + w, y + d, z0 + h), P(x + w, y + d, z0), P(x + w, y, z0)];
  const l = [P(x, y + d, z0 + h), P(x + w, y + d, z0 + h), P(x + w, y + d, z0), P(x, y + d, z0)];
  poly(r, { fill: shade(col, .55), stroke: shade(col, .45), 'stroke-width': .6 });
  poly(l, { fill: shade(col, .78), stroke: shade(col, .6), 'stroke-width': .6 });
  poly(t, { fill: o.topFill || col, stroke: o.edge || shade(col, 1.35), 'stroke-width': o.ew || .8 });
  if (o.gloss !== false) poly(t, { fill: 'url(#topGloss)' });
  return t;
}
// seeded random
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
const pal = ['#0B1640', '#14215A', '#1B2A6B', '#2443A8', '#2E56C4', '#3B6CE0', '#5E8FEA', '#8DB6F2'];
const N = 15, chip0 = 4.7, chip1 = 10.3;
const cells = [];
for (let i = 0; i < N; i++) for (let j = 0; j < N; j++) {
  const cx = i + .5, cy = j + .5;
  if (cx > chip0 - .6 && cx < chip1 + .6 && cy > chip0 - .6 && cy < chip1 + .6) continue;
  // occasionally merge into 2x1 tiles
  const dist = Math.hypot(cx - 7.5, cy - 7.5);
  const h = .15 + rnd() * .55 + Math.max(0, 1.4 - dist * .12) * rnd();
  const col = pal[Math.floor(Math.min(pal.length - 1, rnd() * 5 + (rnd() < .18 ? 3 : 0)))];
  cells.push([i, j, h, col]);
}
cells.sort((a, b) => (a[0] + a[1]) - (b[0] + b[1]));
const drawCell = c => prism(c[0] + .06, c[1] + .06, .88, .88, c[2], c[3]);
// draw cells behind chip first
const behind = cells.filter(c => c[0] + c[1] < chip0 * 2 + 4), front = cells.filter(c => c[0] + c[1] >= chip0 * 2 + 4);
behind.forEach(drawCell);
// chip package
const pkgH = .75;
prism(chip0, chip0, chip1 - chip0, chip1 - chip0, pkgH, '#101A44', { edge: '#4FD8FF', ew: 1.2 });
// pins (BGA balls hint) and edge contacts on top border
for (let k = 0; k < 22; k++) {
  const t = chip0 + .2 + k * ((chip1 - chip0 - .4) / 21);
  [[t, chip0 + .12], [t, chip1 - .12], [chip0 + .12, t], [chip1 - .12, t]].forEach(([px, py]) => {
    const [sx, sy] = P(px, py, pkgH); el('circle', { cx: sx, cy: sy, r: 1.7, fill: '#8DB6F2', opacity: .8 });
  });
}
// heat spreader / die
const d0 = chip0 + .8, d1 = chip1 - .8;
prism(d0, d0, d1 - d0, d1 - d0, .3, '#1B2A6B', { z0: pkgH, topFill: 'url(#dieGlow)', edge: '#BFF3FF', ew: 1.4 });
// logic-block grid on die
const zt = pkgH + .3;
for (let a = 0; a < 10; a++) for (let b = 0; b < 10; b++) {
  const x = d0 + .14 + a * ((d1 - d0 - .28) / 10), y = d0 + .14 + b * ((d1 - d0 - .28) / 10), s = (d1 - d0 - .28) / 10 * .78;
  poly([P(x, y, zt), P(x + s, y, zt), P(x + s, y + s, zt), P(x, y + s, zt)], { fill: (a * 3 + b * 5) % 7 === 0 ? '#E9FCFF' : '#0B1640', opacity: (a * 3 + b * 5) % 7 === 0 ? .9 : .35 });
}
// text on die top plane
// draw chip glow
const [gcx, gcy] = P(7.5, 7.5, zt);
el('ellipse', { cx: gcx, cy: gcy, rx: 260, ry: 150, fill: '#4FD8FF', opacity: .2, filter: 'url(#glowBig)' });
// front cells
front.forEach(drawCell);
// light beams (floating fiber paths) inbound and outbound
function beam(pts, col, w = 3) {
  const sp = pts.map(p => P(...p));
  const d = 'M' + sp.map(p => p.join(' ')).join(' L');
  el('path', { d, fill: 'none', stroke: col, 'stroke-width': w + 8, opacity: .15, 'stroke-linejoin': 'round' });
  el('path', { d, fill: 'none', stroke: col, 'stroke-width': w, filter: 'url(#glow)', 'stroke-linejoin': 'round' });
  return sp;
}
const Z = 1.75;
const inb = beam([[-1.5, 7.5, Z], [chip0 - .2, 7.5, Z], [chip0 + .4, 7.5, pkgH + .1]], C.cyan, 3.2);
const inb2 = beam([[-1.5, 6.6, Z], [chip0 - .2, 6.6, Z], [chip0 + .4, 6.6, pkgH + .1]], '#7FB8FF', 2);
const outb = beam([[7.5, chip1 - .4, pkgH + .1], [7.5, chip1 + .2, Z], [7.5, N + 1.5, Z]], C.mint, 3.2);
const ctl = beam([[chip1 - .4, 7.5, pkgH + .1], [chip1 + .2, 7.5, Z * .8], [N + 1.2, 7.5, Z * .8]], C.amber, 2);
// packets
[[-0.8, 7.5], [1.4, 7.5], [3.2, 7.5]].forEach(([x, y]) => { const [sx, sy] = P(x, y, Z); pulse(sx, sy, '#E9FCFF', 4.5); });
[[7.5, 11.6], [7.5, 13.8]].forEach(([x, y]) => { const [sx, sy] = P(x, y, Z); pulse(sx, sy, '#D9FFF0', 4.5); });
// HUD labels
function hud(x, y, z, label, val, col, dx, dy) {
  const [sx, sy] = P(x, y, z);
  el('line', { x1: sx, y1: sy, x2: sx + dx, y2: sy + dy, stroke: col, 'stroke-width': 1.2, opacity: .8 });
  el('circle', { cx: sx, cy: sy, r: 3.5, fill: col });
  const bx = sx + dx, by = sy + dy;
  const w = Math.max(label.length * 7.6, val.length * 11.5) + 28;
  const x0 = dx < 0 ? bx - w : bx;
  el('rect', { x: x0, y: by - 46, width: w, height: 54, rx: 10, fill: '#06102E', 'fill-opacity': .85, stroke: col, 'stroke-opacity': .8 });
  txt(x0 + 14, by - 26, label, { size: 11.5, fill: col, mono: true, weight: 700, ls: 1.2 });
  txt(x0 + 14, by - 4, val, { size: 18, fill: C.white, mono: true, weight: 700 });
}
hud(1.2, 7.5, Z, 'TICK IN · UDP', '25 GbE', C.cyan, 30, -70);
hud(7.5, 13.2, Z, 'ORDER OUT · TCP', '25 GbE TX', C.mint, 60, 40);
hud(8.6, 6.4, zt + .05, 'FPGA DATA PLANE', '≈230 ns', '#BFF3FF', 150, -190);
hud(13.5, 7.5, Z * .8, 'CONTROL PLANE · PCIe', 'host CPU', C.amber, 30, 110);
// vignette for text
el('rect', { x: 0, y: 0, width: W, height: H, fill: 'url(#vig)' });
// left text block
wordmark(72, 64, 1.25);
txt(72, 230, 'TECHNICAL WHITEPAPER  ·  LOW-LATENCY ENGINEERING', { size: 14, fill: C.cyan, mono: true, weight: 700, ls: 2.5 });
txt(68, 330, 'HFT on FPGA', { size: 104, weight: 700, display: true, ls: -2 });
txt(72, 392, 'Anatomy of an Order in Nanoseconds', { size: 36, weight: 500, display: true, fill: C.ice });
el('rect', { x: 72, y: 420, width: 110, height: 5, rx: 2.5, fill: 'url(#flow)' });
txt(72, 470, ['Architecture, the tick-to-trade journey, pre-trade risk,', 'regulation and the economics of ultra-low-latency', 'trading in silicon.'], { size: 19, fill: C.sky, lh: 28 });
const stats = [['13.9 ns', 'STAC-T0 network I/O record'], ['150 to 450 ns', 'full FPGA tick-to-trade'], ['5 ns / m', 'light in optical fiber']];
stats.forEach(([v, l], i) => {
  const x = 72 + [0, 210, 470][i];
  el('rect', { x, y: 590, width: 3, height: 62, fill: [C.mint, C.cyan, C.sky][i] });
  txt(x + 16, 618, v, { size: 26, weight: 700, mono: true, fill: [C.mint, C.cyan, C.sky][i] });
  txt(x + 16, 644, l, { size: 12.5, fill: C.ice });
});
el('line', { x1: 72, y1: 760, x2: 640, y2: 760, stroke: C.line });
txt(72, 796, 'Alexandre Brandão Lustosa', { size: 18, weight: 700, display: true });
txt(72, 822, 'Founder and CEO/CTO, xCoreng Technologies  ·  December 2026', { size: 14, fill: C.sky });
