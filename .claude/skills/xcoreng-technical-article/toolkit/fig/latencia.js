initFigure({ num: 1, kicker: 'Orders of magnitude', title: 'Tick-to-trade latency by technology',
  subtitle: 'Wire-to-wire latency on a logarithmic scale: each step to the right of the chart is ten times slower', source: 'STAC-T0 [1]; others are orders of magnitude' });

const ax0 = 430, ax1 = 1480, y0 = 250;
const lg = v => ax0 + (Math.log10(v) - 1) / 4 * (ax1 - ax0); // 10 ns .. 100 µs
// decade bands
[[10,'10 ns'],[100,'100 ns'],[1000,'1 µs'],[10000,'10 µs'],[100000,'100 µs']].forEach(([v,l],i) => {
  const x = lg(v);
  el('line', { x1: x, y1: y0 - 20, x2: x, y2: 700, stroke: C.line, 'stroke-dasharray': '3 5' });
  txt(x, 728, l, { size: 14, anchor: 'middle', fill: C.sky, mono: true, weight: 700 });
});
txt(ax0, 760, 'NANOSECONDS (LOG SCALE)', { size: 11, fill: C.mute, mono: true, ls: 2 });
const rows = [
  ['Linux kernel sockets', 'Interrupts, copies, context switches', 5000, 20000, 60000, C.coral, '5 to 20 µs', 'tails of tens of µs'],
  ['C++ with kernel bypass', 'OpenOnload / ef_vi, DPDK, pinned cores', 1000, 3000, 6000, C.amber, '1 to 3 µs', 'best cost-benefit for most desks'],
  ['FPGA, complete logic', 'Parser, book, strategy and inline risk', 150, 450, 470, C.cyan, '150 to 450 ns', 'jitter of a few cycles'],
  ['STAC-T0 record (Exegy + AMD)', 'Network I/O, minimal logic, April 2024', 13.9, 13.9, 13.9, C.mint, '13.9 ns', 'not a full strategy'],
];
rows.forEach((r, i) => {
  const y = y0 + 20 + i * 112;
  const [name, sub, a, b, tail, col, lab, note] = r;
  txt(64, y + 8, name, { size: 20, weight: 700, display: true });
  txt(64, y + 32, sub, { size: 13.5, fill: C.sky });
  el('rect', { x: ax0, y: y - 14, width: ax1 - ax0, height: 44, rx: 10, fill: '#0A1442', opacity: .6 });
  if (a === b) {
    const x = lg(a);
    el('line', { x1: ax0 + 6, y1: y + 8, x2: x, y2: y + 8, stroke: col, 'stroke-width': 2, 'stroke-dasharray': '2 6', opacity: .7 });
    pulse(x, y + 8, col, 9);
  } else {
    // tail
    el('rect', { x: lg(b), y: y + 4, width: lg(tail) - lg(b), height: 8, rx: 4, fill: col, opacity: .25 });
    const g = el('rect', { x: lg(a), y: y - 6, width: lg(b) - lg(a), height: 28, rx: 14, fill: col, filter: 'url(#glow)' });
    el('rect', { x: lg(a), y: y - 6, width: lg(b) - lg(a), height: 12, rx: 6, fill: '#fff', opacity: .25 });
  }
  const lx = a === b ? lg(a) + 175 : lg(tail) + 14;
  txt(lx, y + 6, lab, { size: 18, weight: 700, mono: true, fill: col });
  txt(lx, y + 26, note, { size: 12.5, fill: C.ice, opacity: .85 });
});
// fiber reference
const fx = lg(50);
el('line', { x1: fx, y1: y0 - 30, x2: fx, y2: 700, stroke: C.sky, 'stroke-width': 1.5, 'stroke-dasharray': '6 4', opacity: .6 });
chip(fx, y0 - 30, '10 m of fiber ≈ 50 ns', { anchor: 'middle', color: C.sky });
// takeaway
card(64, 790 - 40, 0, 0, { noShadow: true, bar: false });
