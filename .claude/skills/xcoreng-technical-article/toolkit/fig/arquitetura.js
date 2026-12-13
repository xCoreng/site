initFigure({ num: 4, kicker: 'Reference architecture', title: 'Data plane in silicon, control plane in software',
  subtitle: 'A narrow fast path on the FPGA handles every tick; a wide slow path on the host handles parameters, sessions, recovery and audit' });

// Exchange column
card(64, 236, 176, 350, { accent: C.sky, title: 'Exchange', lines: ['Matching engine', 'and co-location', 'switch'], size: 13.5 });
icon('exchange', 130, 290+250, C.sky, 1.1);
const feeds = [['Feed A · UDP', 380, 'cyan'], ['Feed B · UDP', 430, 'cyan'], ['Order entry · TCP', 520, 'mint']];
feeds.forEach(([l, y, c]) => { chip(84, y + 12, l, { color: C[c], size: 11.5 }); });

// data plane
zone(270, 226, 1266, 312, 'DATA PLANE · FPGA · NANOSECONDS', C.cyan, { fo: .07 });
const pipe = [
  ['RX', 'SerDes · PCS · MAC', 'serdes', C.cyan],
  ['A/B arbiter', 'dedup by seq. no.', 'gauge', C.cyan],
  ['Parser', 'byte-offset FSM', 'parser', C.cyan],
  ['Order book', 'BRAM / URAM hash', 'book', C.blue],
  ['Strategy', 'comparators, trigger', 'bolt', C.amber],
  ['Order gen.', 'templates, TCP seq.', 'send', C.mint],
  ['TX', 'MAC · PCS · SerDes', 'serdes', C.mint],
];
const px0 = 296, pw = 148, pg = 26, py = 262, ph = 116;
pipe.forEach((p, i) => {
  const x = px0 + i * (pw + pg);
  card(x, py, pw, ph, { accent: p[3], bar: false });
  icon(p[2], x + pw - 46, py + 12, p[3], .75);
  txt(x + 14, py + 62, p[0], { size: 16, weight: 700, display: true });
  txt(x + 14, py + 86, p[1], { size: 11.5, fill: C.sky });
  if (i < pipe.length - 1) arrow([[x + pw + 2, py + ph / 2], [x + pw + pg - 3, py + ph / 2]], { w: 2.2 });
});
arrow([[240, 368], [px0 - 4, 320]], { color: 'cyan', w: 2 });
arrow([[240, 418], [px0 - 4, 330]], { color: 'cyan', w: 2 });
const txX = px0 + 6 * (pw + pg) + pw;
arrow([[txX - 74, py + ph + 2], [txX - 74, 512], [240, 512]], { color: 'mint', w: 2 });
txt(760, 506, 'ORDERS OUT · ACKS AND FILLS BACK IN', { size: 11, fill: C.mint, mono: true, weight: 700, ls: 1.5 });
// risk
const rx = px0 + 4 * (pw + pg) - 10;
card(rx, 404, 2 * pw + pg + 20, 80, { accent: C.coral, title: 'Inline pre-trade risk', lines: ['collar · fat finger · notional · position · kill'], size: 12, titleSize: 15, padTop: 28 });
arrow([[rx + 60, py + ph + 2], [rx + 60, 402]], { color: 'coral', w: 2, both: true });
arrow([[rx + 2 * pw + pg - 30, 402], [rx + 2 * pw + pg - 30, py + ph + 2]], { color: 'coral', w: 2 });
chip(rx + 2 * pw + pg + 20 - 12, 404 + 34, '1 to 2 cycles', { anchor: 'end', color: C.coral, size: 11 });

// PCIe bus
el('rect', { x: 270, y: 560, width: 1266, height: 46, rx: 23, fill: '#102063', stroke: C.blue, 'stroke-width': 1.5 });
el('rect', { x: 270, y: 560, width: 1266, height: 20, rx: 10, fill: '#fff', opacity: .07 });
txt(903, 589, 'PCIe GEN4 / GEN5  ·  DMA RINGS  ·  CSR REGISTERS  ·  KERNEL BYPASS', { size: 14, anchor: 'middle', fill: C.ice, mono: true, weight: 700, ls: 1.5 });
[380, 640, 900, 1160].forEach(x => arrow([[x, 540], [x, 558]], { color: 'sky', w: 2, both: true, glow: false }));
[380, 640, 900, 1160].forEach(x => arrow([[x, 608], [x, 640]], { color: 'sky', w: 2, both: true, glow: false }));

// control plane
zone(270, 656, 900, 160, 'CONTROL PLANE · HOST CPU · MICROSECONDS', C.amber, { fo: .05 });
const ctl = [
  ['Strategy params', ['fair value, edges,', 'limits via CSR']],
  ['Sessions', ['TCP login, heartbeats,', 'retransmission']],
  ['Book recovery', ['snapshot + instrument', 'definition replay']],
  ['Risk, P&L, audit', ['global position, logs,', 'kill switch console']],
];
ctl.forEach((c, i) => card(290 + i * 218, 680, 204, 116, { accent: C.amber, title: c[0], lines: c[1], size: 13, titleSize: 16, bar: false }));
// timing
zone(1196, 656, 340, 160, 'TIME', C.mint, { fo: .05 });
icon('clock', 1218, 684, C.mint, 1);
txt(1270, 700, 'PTP grandmaster + PPS', { size: 16, weight: 700, display: true });
txt(1270, 722, ['Hardware timestamps at RX', 'and TX ports (IEEE 1588)'], { size: 13, fill: C.ice, lh: 19 });
chip(1218, 798, 'RTS 25: ≤100 µs to UTC · 1 µs', { color: C.mint, size: 11.5 });
