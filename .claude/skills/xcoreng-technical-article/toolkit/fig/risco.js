initFigure({ num: 8, kicker: 'Pre-trade risk in hardware', title: 'Six checks, one AND gate, no exceptions',
  subtitle: 'Risk comparators run in parallel with order assembly; the order is released only when every check passes' });
// regulation chips
const regs = [['SEC Rule 15c3-5', C.sky], ['MiFID II RTS 6', C.sky], ['CVM Resolution 35, Art. 16', C.sky], ['B3 LiNe / Line EntryPoint', C.sky]];
let rx = 64;
txt(64, 214, 'REGULATORY ANCHORS', { size: 11.5, fill: C.mute, mono: true, weight: 700, ls: 2 });
regs.forEach(([r, c]) => { const g = chip(rx, 250, r, { color: c, size: 12, h: 28 }); rx += r.length * 7.44 + 34; });
// candidate order
card(64, 400, 220, 150, { accent: C.amber, title: 'Order candidate', lines: ['from strategy trigger:', 'side, price, quantity,', 'instrument'], size: 13.5 });
icon('bolt', 228, 414, C.amber, .9);
const checks = [
  ['Price collar', 'price within reference ± band', '1 cycle'],
  ['Fat-finger size', 'qty ≤ per-instrument max', '1 cycle'],
  ['Max notional', 'price × qty (DSP) ≤ limit', '1 to 2 cycles'],
  ['Exposure & position', 'position + open + new ≤ limit', '1 to 2 cycles'],
  ['Message throttle', 'orders per window ≤ rate', '1 cycle'],
  ['Kill switch', 'CSR bit or physical input', '0 to 1 cycle'],
];
const cx = 420, cwid = 430, ch = 64, cg = 12, cy0 = 300;
checks.forEach((c, i) => {
  const y = cy0 + i * (ch + cg);
  card(cx, y, cwid, ch, { accent: i === 5 ? C.coral : C.cyan, bar: false, noShadow: true });
  txt(cx + 18, y + 27, c[0], { size: 15.5, weight: 700, display: true });
  txt(cx + 18, y + 48, c[1], { size: 12.5, fill: C.sky });
  chip(cx + cwid - 14, y + 44, c[2], { anchor: 'end', color: i === 5 ? C.coral : C.cyan, size: 11 });
  arrow([[286, 475], [340, 475], [340, y + ch / 2], [cx - 3, y + ch / 2]], { color: 'amber', w: 1.6, glow: false });
  arrow([[cx + cwid + 2, y + ch / 2], [930, y + ch / 2], [930, 475], [962, 475]], { color: 'cyan', w: 1.6, glow: false, noHead: true });
});
// AND gate
const gx = 965, gy = 425;
el('path', { d: `M${gx} ${gy} h50 a50 50 0 0 1 0 100 h-50 z`, fill: '#0E1A4C', stroke: C.cyan, 'stroke-width': 2.5, filter: 'url(#glow)' });
txt(gx + 42, gy + 58, 'AND', { size: 20, anchor: 'middle', weight: 700, mono: true, fill: C.cyan });
// pass
arrow([[gx + 102, 475], [1180, 475], [1180, 380], [1210, 380]], { color: 'mint' });
card(1212, 320, 324, 120, { accent: C.mint, title: 'PASS · release to TX MAC', lines: ['order leaves the card;', 'state and counters updated'], size: 13.5, titleSize: 16 });
// fail
arrow([[1180, 475], [1180, 570], [1210, 570]], { color: 'coral' });
card(1212, 510, 324, 120, { accent: C.coral, title: 'FAIL · block and alert', lines: ['order never starts; reject', 'logged; host alerted via DMA'], size: 13.5, titleSize: 16 });
// last resort
el('rect', { x: 64, y: 760, width: 1472, height: 56, rx: 12, fill: C.coral, opacity: .08, stroke: C.coral, 'stroke-dasharray': '6 5' });
txt(84, 794, 'LAST RESORT ONLY', { size: 12.5, fill: C.coral, mono: true, weight: 700, ls: 1.5 });
txt(250, 794, 'If a frame is already on the wire (speculative TX), the MAC can append an invalid FCS so the receiver drops it. Not a primary control: it raises link errors and must be validated by compliance.', { size: 13.5, fill: C.ice });
chip(cx + cwid, cy0 - 18, 'ALL CHECKS IN PARALLEL · ≈3 to 6 ns', { anchor: 'end', color: C.cyan, size: 11.5 });
