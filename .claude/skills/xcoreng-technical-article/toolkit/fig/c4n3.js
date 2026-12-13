initFigure({ num: 6, kicker: 'C4 model · level 3', title: 'Components inside the FPGA',
  subtitle: 'The critical path is a chain of synthesized components clocked from the transceiver; support components sit beside it, off the fast path' });
zone(64, 226, 1472, 420, 'FPGA FABRIC · CRITICAL PATH', C.cyan, { fo: .06 });
const comps = [
  ['GT RX', 'transceiver', C.cyan], ['PCS', '64b/66b', C.cyan], ['MAC RX', 'FCS in parallel', C.cyan], ['A/B arbiter', 'sequence dedup', C.cyan], ['Parser', 'UMDF / ITCH', C.cyan],
  ['Book engine', 'MBO hash, top of book', C.blue], ['Strategy', 'trigger', C.amber], ['Order gen.', 'templates, TCP', C.mint], ['MAC TX', 'FCS insert / abort', C.mint], ['PCS + GT TX', 'transceiver', C.mint],
];
const cw = 230, chh = 96, gx = 36;
comps.forEach((c, i) => {
  const row = i < 5 ? 0 : 1, col = row === 0 ? i : 9 - i;
  const x = 100 + col * (cw + gx + 12), y = row === 0 ? 270 : 470;
  card(x, y, cw, chh, { accent: c[2], title: c[0], lines: [c[1]], size: 13, titleSize: 17, padTop: 36 });
  numBadge(x + cw - 26, y + 26, i + 1, c[2], 12);
  if (row === 0 && col < 4) arrow([[x + cw + 2, y + chh / 2], [x + cw + gx + 10, y + chh / 2]]);
  if (row === 1 && col > 0) arrow([[x - 2, y + chh / 2], [x - gx - 10, y + chh / 2]], { color: 'mint' });
});
// turn from parser (col4 row0) down to book (col4 row1)
const tx = 100 + 4 * (cw + gx + 12) + cw / 2;
arrow([[tx, 368], [tx, 468]], { color: 'cyan' });
// risk beside strategy/order gen on row 1
const sx = 100 + 3 * (cw + gx + 12), ox = 100 + 2 * (cw + gx + 12);
card(ox + 40, 590 - 10, 2 * cw + gx + 12 - 80, 52, { accent: C.coral, title: 'Pre-trade risk · parallel comparators', titleSize: 14.5, padTop: 32, bar: false });
arrow([[sx + 60, 568], [sx + 60, 580]], { color: 'coral', w: 2, glow: false });
arrow([[ox + cw - 60, 580], [ox + cw - 60, 568]], { color: 'coral', w: 2, glow: false });
chip(100, 396, 'IN · market data', { color: C.cyan, size: 11 });
chip(96, 600, 'OUT · orders', { color: C.mint, size: 11 });
// support components
zone(64, 676, 1472, 130, 'SUPPORT COMPONENTS · OFF THE FAST PATH', C.amber, { fo: .04 });
const sup = [['CSR bank', 'parameters, limits, kill bit', 'gauge'], ['DMA engine', 'PCIe rings to host', 'db'], ['Timestamp unit', 'PTP-disciplined clock', 'clock'], ['Telemetry', 'counters, captures', 'rack']];
sup.forEach((s, i) => {
  const x = 96 + i * 362;
  icon(s[2], x, 716, C.amber, .9);
  txt(x + 50, 734, s[0], { size: 17, weight: 700, display: true });
  txt(x + 50, 758, s[1], { size: 13, fill: C.sky });
});
