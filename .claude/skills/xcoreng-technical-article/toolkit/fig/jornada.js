initFigure({ num: 2, kicker: 'The tick-to-trade journey', title: 'One market event, eight blocks, a few hundred nanoseconds',
  subtitle: 'From the exchange matching engine to the order leaving the card: what happens in each block and how long it takes (25 GbE reference design)' });

const blocks = [
  ['exchange','Matching engine','The event is born',['A trade or new order','changes the book. The','exchange publishes it','over UDP multicast','(ITCH, UMDF/SBE).'],'outside', C.sky],
  ['fiber','Fiber & switch','Co-location network',['Equalized cables and','L1/L2 switching carry','feeds A and B to the','rack; light travels','~2/3 of c in glass.'],'~5 ns / m', C.sky],
  ['serdes','RX: SerDes, PCS, MAC','Light becomes words',['Serial bits become','64-bit words at','390.6 MHz (2.56 ns','per cycle). FCS is','checked in parallel.'],'30 to 80 ns', C.cyan],
  ['parser','Protocol parser','From packet to field',['Fixed byte offsets,','no strings: type,','instrument, side, price','and quantity extracted','as they arrive.'],'40 to 90 ns', C.cyan],
  ['book','Order book','Hardware book',['Hash tables in BRAM/','URAM keep the market','by order book; top of','book is refreshed in a','few clock cycles.'],'15 to 50 ns', C.cyan],
  ['bolt','Strategy & signal','The decision',['Parallel comparators','test best price versus','fair value and edge;','the trigger fires in','one to a few cycles.'],'5 to 40 ns', C.amber],
  ['shield','Risk & assembly','The safety gate',['Collar, fat-finger,','notional, position and','kill-switch checks run','in parallel; a template','gets price, qty, ID.'],'15 to 40 ns', C.coral],
  ['send','TX · ack · reconcile','Out to the exchange',['MAC, PCS and SerDes','transmit the order;','fills update position;','a DMA copy feeds the','host for audit and P&L.'],'30 to 80 ns', C.mint],
];
const x0 = 64, cw = 170, gap = 16, cy = 262, ch = 300;
zone(x0 - 14, cy - 34, 2 * cw + gap + 28, ch + 70, 'OUTSIDE THE FPGA', C.sky);
zone(x0 + 2 * (cw + gap) - 6, cy - 34, 6 * cw + 5 * gap + 20, ch + 70, 'FPGA CRITICAL PATH · WIRE-TO-WIRE', C.cyan, { fo: .07 });
blocks.forEach((b, i) => {
  const x = x0 + i * (cw + gap);
  const [ic, title, sub, lines, t, col] = b;
  card(x, cy, cw, ch, { accent: col, bar: false });
  numBadge(x + 30, cy + 32, i + 1, col, 15);
  icon(ic, x + cw - 56, cy + 14, col, 1);
  txt(x + 16, cy + 86, title, { size: 15, weight: 700, display: true });
  txt(x + 16, cy + 108, sub.toUpperCase(), { size: 10.5, fill: col, mono: true, weight: 700, ls: 1 });
  el('line', { x1: x + 16, y1: cy + 122, x2: x + cw - 16, y2: cy + 122, stroke: col, 'stroke-opacity': .3 });
  txt(x + 16, cy + 148, lines, { size: 13, fill: C.ice, lh: 20 });
  chip(x + cw / 2, cy + ch - 16, t, { anchor: 'middle', color: col });
  if (i < 7) arrow([[x + cw + 1, cy + ch / 2], [x + cw + gap - 2, cy + ch / 2]], { color: 'cyan', w: 2, glow: false });
});

// cumulative timeline (reference values)
const segs = [['RX', 45, C.cyan], ['Parser', 55, '#36B8F0'], ['Book', 25, C.blue], ['Strategy', 15, C.amber], ['Risk', 20, C.coral], ['CDC · A/B', 25, C.royal], ['TX', 45, C.mint]];
const tx0 = x0 + 2 * (cw + gap) + 6, tw = 6 * cw + 5 * gap - 12, total = 230, ty = 720;
txt(tx0, ty - 30, 'CUMULATIVE WIRE-TO-WIRE BUDGET · REFERENCE VALUES', { size: 12, fill: C.sky, mono: true, weight: 700, ls: 1.5 });
let acc = 0;
segs.forEach(([n, v, c], i) => {
  const sx = tx0 + acc / total * tw, sw = v / total * tw;
  el('rect', { x: sx + 1, y: ty, width: sw - 2, height: 26, rx: 5, fill: c, opacity: .9 });
  el('rect', { x: sx + 1, y: ty, width: sw - 2, height: 11, rx: 5, fill: '#fff', opacity: .18 });
  txt(sx + sw / 2, ty + 18, `${v}`, { size: 12, anchor: 'middle', fill: C.ink1, weight: 700, mono: true });
  txt(sx + sw / 2, ty + 46, n, { size: 11.5, anchor: 'middle', fill: C.ice });
  acc += v;
});
[0, 50, 100, 150, 200, 230].forEach(v => {
  const x = tx0 + v / total * tw;
  el('line', { x1: x, y1: ty - 8, x2: x, y2: ty - 2, stroke: C.mute });
  txt(x, ty - 12, v + ' ns', { size: 11, anchor: 'middle', fill: C.mute, mono: true });
});
chip(tx0 + tw, ty + 80, 'TOTAL ≈ 230 ns  ·  RANGE 150 to 450 ns', { anchor: 'end', color: C.cyan, size: 13, h: 28 });
txt(x0, ty + 4, ['Blocks 1 and 2 sit outside the', 'wire-to-wire measurement: every', 'extra meter of fiber adds ~5 ns,', 'so cable length is engineered', 'as carefully as the logic.'], { size: 13.5, fill: C.sky, lh: 20 });
