initFigure({ num: 3, kicker: 'Latency budget', title: 'Where the nanoseconds go',
  subtitle: 'Wire-to-wire budget of a 25 GbE reference design: floating bars show the reference value of each stage, whiskers show the plausible range',
  source: 'orders of magnitude, not a product measurement' });
const st = [
  ['RX', 'Transceiver, PCS, MAC', 45, 30, 80, C.cyan],
  ['Parser', 'incl. wire time to field', 55, 40, 90, '#36B8F0'],
  ['Order book', 'top of book or MBO', 25, 15, 50, C.blue],
  ['Strategy', 'signal and trigger', 15, 5, 40, C.amber],
  ['Risk + assembly', 'parallel checks, template', 20, 15, 40, C.coral],
  ['Integration', 'CDC, FIFOs, A/B arbitration', 25, 15, 70, C.royal],
  ['TX', 'MAC, PCS, transceiver', 45, 30, 80, C.mint],
];
const gx0 = 150, gx1 = 1500, gy0 = 700, gy1 = 230, max = 250;
const Y = v => gy0 - v / max * (gy0 - gy1);
[0, 50, 100, 150, 200, 250].forEach(v => {
  el('line', { x1: gx0, y1: Y(v), x2: gx1, y2: Y(v), stroke: C.line, 'stroke-dasharray': v ? '3 6' : null });
  txt(gx0 - 14, Y(v) + 5, v + ' ns', { size: 13, anchor: 'end', fill: C.sky, mono: true });
});
const n = st.length + 1, slot = (gx1 - gx0) / n, bw = slot * .56;
let acc = 0;
st.forEach((s, i) => {
  const [name, sub, v, lo, hi, col] = s;
  const cx = gx0 + slot * (i + .5), x = cx - bw / 2;
  el('rect', { x, y: Y(acc + v), width: bw, height: Y(acc) - Y(acc + v), rx: 6, fill: col, filter: 'url(#glow)' });
  el('rect', { x, y: Y(acc + v), width: bw, height: Math.min(14, Y(acc) - Y(acc + v)), rx: 6, fill: '#fff', opacity: .22 });
  // whisker for range of this stage on top of acc
  const wx = x + bw + 10;
  el('line', { x1: wx, y1: Y(acc + lo), x2: wx, y2: Y(acc + hi), stroke: col, 'stroke-width': 2 });
  el('line', { x1: wx - 5, y1: Y(acc + lo), x2: wx + 5, y2: Y(acc + lo), stroke: col, 'stroke-width': 2 });
  el('line', { x1: wx - 5, y1: Y(acc + hi), x2: wx + 5, y2: Y(acc + hi), stroke: col, 'stroke-width': 2 });
  txt(cx, Y(acc + v) - 12, `+${v}`, { size: 17, anchor: 'middle', fill: C.white, weight: 700, mono: true });
  txt(cx, gy0 + 30, name, { size: 15, anchor: 'middle', weight: 700, display: true });
  txt(cx, gy0 + 50, sub, { size: 11.5, anchor: 'middle', fill: C.sky });
  txt(cx, gy0 + 70, `${lo} to ${hi} ns`, { size: 11.5, anchor: 'middle', fill: col, mono: true, weight: 700 });
  if (i < st.length) el('line', { x1: x + bw, y1: Y(acc + v), x2: x + slot, y2: Y(acc + v), stroke: C.mute, 'stroke-dasharray': '2 4' });
  acc += v;
});
const cx = gx0 + slot * (st.length + .5), x = cx - bw / 2;
el('rect', { x, y: Y(acc), width: bw, height: Y(0) - Y(acc), rx: 8, fill: 'url(#flowV)', filter: 'url(#glowBig)', opacity: .95 });
txt(cx, Y(acc) - 14, '≈230', { size: 22, anchor: 'middle', weight: 700, mono: true, fill: C.cyan });
txt(cx, gy0 + 30, 'Total', { size: 16, anchor: 'middle', weight: 700, display: true });
txt(cx, gy0 + 50, 'wire-to-wire', { size: 11.5, anchor: 'middle', fill: C.sky });
txt(cx, gy0 + 70, '150 to 450 ns', { size: 11.5, anchor: 'middle', fill: C.cyan, mono: true, weight: 700 });
// insight callout
card(170, 236, 430, 118, { accent: C.cyan, title: 'Nearly half sits at the edges', lines: ['RX, TX and wire time consume more than', 'the strategy itself; transceivers and MAC', 'IP are where the race is fought.'], size: 14 });
