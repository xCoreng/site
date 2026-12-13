initFigure({ num: 7, kicker: 'True cut-through', title: 'At which byte do you know?',
  subtitle: 'Wire time of an ITCH "Add Order" frame (bytes counted from the Ethernet header) and the earliest moment an order can leave (illustrative)',
  source: 'byte layout per ITCH 5.0 [18], MoldUDP64 [19]' });
const ax0 = 300, ax1 = 1500, tmax = 180;
const X = t => ax0 + t / tmax * (ax1 - ax0);
for (let t = 0; t <= tmax; t += 20) {
  el('line', { x1: X(t), y1: 222, x2: X(t), y2: 790, stroke: C.line, 'stroke-dasharray': t % 60 ? '2 6' : '4 4', opacity: t % 60 ? .6 : 1 });
  txt(X(t), 214, t + ' ns', { size: 12, anchor: 'middle', fill: C.sky, mono: true });
}
// frame layout: preamble 8, eth/ip/udp 42, mold 20, len 2, itch A 36 (price ends byte 108?), fcs 4
function frame(y, nsPerByte, label, col) {
  txt(64, y + 8, label, { size: 17, weight: 700, display: true });
  txt(64, y + 30, `${nsPerByte} ns per byte`, { size: 13, fill: C.sky, mono: true });
  const parts = [['ETH · IP · UDP', 42, '#2B4597'], ['MOLDUDP64', 22, '#3456B8'], ['ITCH hdr + ref', 19, '#3B6CE0'], ['SIDE QTY STOCK', 13, '#4F86F0'], ['PRICE', 4, C.cyan], ['FCS', 4, '#24336F']];
  let b = 0;
  parts.forEach(([n, len, c]) => {
    const x = X(b * nsPerByte), w = X((b + len) * nsPerByte) - x;
    el('rect', { x: x + .5, y: y - 12, width: w - 1, height: 34, rx: 4, fill: c, opacity: n === 'PRICE' ? 1 : .85, filter: n === 'PRICE' ? 'url(#glow)' : undefined });
    if (n.length * 7.2 + 8 < w) txt(x + w / 2, y + 10, n, { size: 11, anchor: 'middle', fill: C.white, mono: true, weight: 700 });
    b += len;
  });
  return b;
}
const y10 = 290, y25 = 400;
frame(y10, 0.8, 'Inbound frame · 10 GbE', C.cyan);
frame(y25, 0.32, 'Inbound frame · 25 GbE', C.cyan);
// price complete markers (byte ~111 with layout above; article uses byte 100)
const p10 = 100 * 0.8, p25 = 100 * 0.32;
[[p10, y10], [p25, y25]].forEach(([t, y]) => { pulse(X(t), y - 24, C.cyan, 5); chip(X(t), y - 34, `price known ≈ ${Math.round(t)} ns`, { anchor: 'middle', color: C.cyan, size: 11.5 }); });
// decision + TX lanes at 25 GbE
const dec0 = p25, dec1 = p25 + 60;
txt(64, 518, 'Book + strategy + risk', { size: 17, weight: 700, display: true });
txt(64, 540, 'after the field, 25 GbE', { size: 13, fill: C.sky, mono: true });
el('rect', { x: X(dec0), y: 498, width: X(dec1) - X(dec0), height: 34, rx: 6, fill: C.amber, opacity: .9 });
txt((X(dec0) + X(dec1)) / 2, 520, 'decision ≈ 60 ns', { size: 12, anchor: 'middle', fill: C.ink1, mono: true, weight: 700 });
// TX non speculative
txt(64, 618, 'Outbound order', { size: 17, weight: 700, display: true });
txt(64, 640, 'conventional', { size: 13, fill: C.sky, mono: true });
el('rect', { x: X(dec1), y: 598, width: X(dec1 + 130 * .32) - X(dec1), height: 34, rx: 6, fill: C.mint, opacity: .9 });
txt(X(dec1) + 8, 620, 'TX starts after decision', { size: 11.5, fill: C.ink1, mono: true, weight: 700 });
// speculative
const s0 = dec1 - 50 * .32;
txt(64, 718, 'Outbound order', { size: 17, weight: 700, display: true });
txt(64, 740, 'speculative headers', { size: 13, fill: C.sky, mono: true });
el('rect', { x: X(s0), y: 698, width: X(dec1) - X(s0), height: 34, rx: 6, fill: C.mint, opacity: .45, stroke: C.mint, 'stroke-dasharray': '4 3' });
el('rect', { x: X(dec1), y: 698, width: X(s0 + 130 * .32) - X(dec1), height: 34, rx: 6, fill: C.mint, opacity: .9 });
el('line', { x1: X(dec1), y1: 480, x2: X(dec1), y2: 770, stroke: C.coral, 'stroke-width': 2, 'stroke-dasharray': '5 4' });
chip(X(dec1) + 8, 782, 'TCP checksum at byte 50 must be known here', { color: C.coral, size: 11.5 });
chip(X(s0) - 6, 690, 'gain ≈ 16 ns', { anchor: 'end', color: C.mint, size: 11.5 });
// insight card
card(1180, 330, 330, 140, { accent: C.cyan, title: 'Design rule', lines: ['Start from "at which byte do I', 'know?", not from the technique.', 'Moving from 10 to 25 GbE saves', 'more than most logic tuning.'], size: 13.5, titleSize: 17 });
