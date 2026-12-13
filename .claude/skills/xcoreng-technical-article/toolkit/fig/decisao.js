initFigure({ num: 10, kicker: 'Cost-benefit', title: 'Should this strategy run in silicon?',
  subtitle: 'Five questions, in order: each "no" points to a cheaper and faster path to production' });
const qs = [
  ['Horizon', 'Does the edge decay within microseconds?', 'Stop: an FPGA will not pay for itself', 'Standard software'],
  ['Co-location', 'Is co-location at the venue available?', 'Fix geography and network first', 'No silicon yet'],
  ['Competition', 'Must you beat firms already on FPGAs?', 'C++ with kernel bypass, 1 to 3 µs', 'Edge is in the model'],
  ['Stability', 'Is the trading logic stable for weeks?', 'Hybrid: FPGA fires, CPU recomputes', 'Logic changes daily'],
  ['Budget', 'Dedicated team and a multi-year horizon?', 'Start with commercial IP or a risk gateway', 'Buy before you build'],
];
const qx = 64, qw = 430, qh = 96, qg = 24, y0 = 212;
qs.forEach((q, i) => {
  const y = y0 + i * (qh + qg);
  card(qx, y, qw, qh, { accent: C.cyan, bar: false });
  numBadge(qx + 36, y + qh / 2, i + 1, C.cyan, 16);
  txt(qx + 70, y + 38, q[0].toUpperCase(), { size: 12, fill: C.cyan, mono: true, weight: 700, ls: 1.5 });
  txt(qx + 70, y + 64, q[1], { size: 16, weight: 700, display: true });
  // NO branch
  arrow([[qx + qw + 2, y + qh / 2], [qx + qw + 170, y + qh / 2]], { color: 'coral', w: 2 });
  txt(qx + qw + 86, y + qh / 2 - 10, 'NO', { size: 12, anchor: 'middle', fill: C.coral, mono: true, weight: 700 });
  const ox = qx + qw + 174;
  el('rect', { x: ox, y: y + 14, width: 470, height: qh - 28, rx: 12, fill: C.coral, opacity: .08, stroke: C.coral, 'stroke-opacity': .5 });
  txt(ox + 20, y + 44, q[2], { size: 15.5, weight: 700, display: true });
  txt(ox + 20, y + 66, q[3], { size: 12.5, fill: C.sky, mono: true });
  // YES down
  if (i < qs.length - 1) {
    arrow([[qx + 60, y + qh + 2], [qx + 60, y + qh + qg - 3]], { color: 'mint', w: 2, glow: false });
    txt(qx + 74, y + qh + 17, 'YES', { size: 11, fill: C.mint, mono: true, weight: 700 });
  }
});
// final yes
const fy = y0 + 4 * (qh + qg) + qh / 2;
arrow([[qx + 60, y0 + 5 * (qh + qg) - qg + 2], [qx + 60, 820], [1230, 820], [1230, 684]], { color: 'mint', w: 2.5 });
txt(qx + 74, y0 + 5 * (qh + qg) - qg + 20, 'YES TO ALL', { size: 11, fill: C.mint, mono: true, weight: 700 });
const g = card(1210 - 40, 300, 370, 380, { accent: C.mint, title: 'Full FPGA tick-to-trade', lines: ['Parser, MBO book, strategy and', 'inline risk in hardware; host', 'as control plane.', ' ', 'Wire-to-wire: 150 to 450 ns', 'Team: RTL, networking, market', 'microstructure, verification.', ' ', 'Pays off in the contest for the', 'front of the queue, where six', 'firms win over 80% of races [5].'], size: 14, titleSize: 20, lh: 22 });
icon('cpu', 1480, 312, C.mint, 1);
