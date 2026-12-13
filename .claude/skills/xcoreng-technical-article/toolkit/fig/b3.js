initFigure({ num: 9, kicker: 'The Brazilian case', title: 'B3 in focus: protocols, risk and co-location',
  subtitle: 'Binary UMDF market data over multicast, TCP order entry through EntryPoint, and pre-trade limits ahead of the PUMA matching engine',
  source: 'B3 specifications [12][14][15][16]' });
// PUMA core
card(64, 330, 260, 250, { accent: C.coral, tag: 'B3 DATA CENTER', title: 'PUMA Trading System', lines: ['matching engine for', 'equities, derivatives', 'and FX (WIN, WDO,', 'DOL, IND, DI1)'], size: 13.5 });
icon('exchange', 268, 524, C.coral, .9);
// LiNe in front
card(360, 520, 250, 90, { accent: C.coral, title: 'LiNe · Line EntryPoint', lines: ['pre-trade limits: TMOC, TMOV,', 'SPCI, SPVI, STD'], size: 12.5, titleSize: 15.5, bar: false, padTop: 28 });
// market data zone
zone(360, 224, 560, 270, 'BINARY UMDF · SBE · UDP MULTICAST', C.cyan, { fo: .06 });
const md = [
  ['Incremental · Feed A', 'market by order, trades, status', C.cyan],
  ['Incremental · Feed B', 'same messages, arbitrate A/B', C.cyan],
  ['Instrument definition', 'periodic loop of all instruments', C.sky],
  ['Snapshot recovery', 'book replay; no TCP gap fill', C.sky],
  ['Feed C', 'disaster recovery', C.mute],
];
md.forEach((m, i) => {
  const y = 254 + i * 46;
  el('rect', { x: 384, y, width: 512, height: 38, rx: 8, fill: '#0E1A4C', stroke: m[2], 'stroke-opacity': .6 });
  txt(400, y + 24, m[0], { size: 14, weight: 700, display: true, fill: m[2] === C.mute ? C.sky : C.white });
  txt(880, y + 24, m[1], { size: 12, anchor: 'end', fill: C.sky });
});
arrow([[326, 400], [380, 330]], { color: 'cyan', w: 2 });
// order entry
zone(360, 650, 560, 150, 'ORDER ENTRY · TCP', C.mint, { fo: .06 });
txt(384, 694, 'EntryPoint FIX 4.4', { size: 15, weight: 700, display: true });
txt(384, 716, 'text protocol, widely supported', { size: 12.5, fill: C.sky });
txt(650, 694, 'Binary EntryPoint (BOE)', { size: 15, weight: 700, display: true });
txt(650, 716, 'FIXP session + SBE encoding', { size: 12.5, fill: C.sky });
txt(384, 770, 'Drop Copy · TCP Replayer · cancel-on-disconnect', { size: 12.5, fill: C.mint, mono: true });

arrow([[592, 648], [592, 614]], { color: 'mint', w: 2 });
arrow([[358, 565], [326, 540]], { color: 'mint', w: 2 });
// co-location rack
zone(960, 224, 576, 576, 'CO-LOCATION RACK · YOUR SYSTEM', C.amber, { fo: .05 });
arrow([[922, 330], [990, 330]], { color: 'cyan' });
arrow([[990, 690], [922, 690]], { color: 'mint' });
card(990, 262, 520, 240, { accent: C.cyan, title: 'FPGA: book build from UMDF', lines: ['1. Join incremental A/B, queue messages', '2. Read instrument definition loop', '3. Read snapshot loop until TotNumReports', '4. Drop queued seq ≤ LastMsgSeqNumProcessed', '5. Apply the rest; arbitrate A/B by sequence'], size: 13.5, titleSize: 17 });
card(990, 530, 250, 140, { accent: C.amber, title: 'Peak load', lines: ['883.2 M MBO messages', 'in one day (23 Mar 2026)', '0.26 M messages / second'], size: 13, titleSize: 16 });
card(1260, 530, 250, 140, { accent: C.mint, title: 'Order path', lines: ['hardware or hybrid TCP;', 'host keeps the session,', 'FPGA injects segments'], size: 13, titleSize: 16 });
txt(990, 712, ['Typical arbitrage pairs: WIN vs IND vs cash basket,', 'WDO vs DOL, spot vs futures.'], { size: 13, fill: C.ice, lh: 19 });
chip(990, 790, 'source for peak volumes: B3 [13]', { color: C.mute, size: 11 });
