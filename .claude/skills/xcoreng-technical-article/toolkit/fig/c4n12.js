initFigure({ num: 5, kicker: 'C4 model · levels 1 and 2', title: 'System context and containers',
  subtitle: 'Level 1 places the trading system between the exchange and the trading desk; Level 2 opens the co-location rack into its two containers' });
// LEVEL 1
zone(64, 226, 690, 570, 'LEVEL 1 · SYSTEM CONTEXT', C.cyan, { fo: .05 });
card(96, 300, 230, 170, { accent: C.coral, tag: 'EXTERNAL SYSTEM', title: 'Exchange', lines: ['Matching engine', '(B3, CME, Nasdaq)'], size: 14 });
icon('exchange', 270, 300 + 14, C.coral, .9);
card(480, 300, 240, 170, { accent: C.cyan, tag: 'SOFTWARE SYSTEM', title: 'HFT system', lines: ['FPGA card + x86 host', 'in co-location'], size: 14 });
icon('cpu', 668, 314, C.cyan, .9);
card(300, 590, 260, 170, { accent: C.amber, tag: 'PEOPLE', title: 'Trading desk & risk', lines: ['Supervision, limits,', 'monitoring, kill switch'], size: 14 });
icon('people', 504, 604, C.amber, .9);
arrow([[328, 350], [478, 350]], { color: 'cyan' });
txt(403, 340, 'Market data', { size: 13, anchor: 'middle', weight: 700 });
txt(403, 372, 'UDP multicast', { size: 11.5, anchor: 'middle', fill: C.sky, mono: true });
arrow([[478, 420], [328, 420]], { color: 'mint' });
txt(403, 410, 'Orders', { size: 13, anchor: 'middle', weight: 700 });
txt(403, 442, 'TCP · FIX / binary', { size: 11.5, anchor: 'middle', fill: C.sky, mono: true });
arrow([[470, 588], [560, 474]], { color: 'amber' });
arrow([[620, 474], [530, 588]], { color: 'sky' });
txt(430, 540, ['Parameters', 'and limits'], { size: 12.5, fill: C.amber, anchor: 'end' });
txt(612, 540, ['Telemetry, logs,', 'reconciliation'], { size: 12.5, fill: C.sky });
// LEVEL 2
zone(790, 226, 746, 570, 'LEVEL 2 · CONTAINERS', C.amber, { fo: .05 });
el('rect', { x: 820, y: 270, width: 686, height: 360, rx: 14, fill: '#081236', stroke: C.line, 'stroke-width': 1.5 });
txt(1163, 298, 'CO-LOCATION RACK · EXCHANGE DATA CENTER', { size: 12, anchor: 'middle', fill: C.sky, mono: true, weight: 700, ls: 1.5 });
card(846, 318, 290, 288, { accent: C.cyan, tag: 'CONTAINER · HARDWARE', title: 'FPGA accelerator card', lines: ['Data plane, wire-to-wire', '150 to 450 ns', ' ', '• Cut-through RX/TX', '• Market-by-order book (BRAM/URAM)', '• Strategy trigger', '• Inline pre-trade risk'], size: 13 });
card(1192, 318, 290, 288, { accent: C.amber, tag: 'CONTAINER · SOFTWARE', title: 'Host server (Linux, C++)', lines: ['Control plane, microseconds', ' ', ' ', '• Strategy parameters (CSR)', '• Sessions and book recovery', '• Global risk, P&L and audit', '• Kill switch console'], size: 13 });
arrow([[1138, 440], [1190, 440]], { color: 'sky', both: true });
txt(1164, 470, 'PCIe', { size: 12, anchor: 'middle', mono: true, fill: C.sky, weight: 700 });
txt(1164, 486, 'DMA', { size: 12, anchor: 'middle', mono: true, fill: C.sky, weight: 700 });
card(846, 670, 290, 96, { accent: C.cyan, dark: true, title: 'Exchange fibers', lines: ['market data A/B and order entry'], size: 13, titleSize: 16 });
card(1192, 670, 290, 96, { accent: C.amber, dark: true, title: 'Corporate network', lines: ['admin, logs, desk access'], size: 13, titleSize: 16 });
arrow([[990, 668], [990, 608]], { color: 'cyan', both: true });
arrow([[1336, 668], [1336, 608]], { color: 'amber', both: true });
