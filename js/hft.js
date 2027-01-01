/* HFT signal path: isometric scene in the style of the article covers. */
(() => {
    const cv = document.getElementById('hft'), info = document.getElementById('hftinfo'), btn = document.getElementById('hft-btn');
    if (!cv) return;
    const rm = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const rnd = (a, b) => a + Math.random() * (b - a);
    const CY = '79,216,255', BL = '92,124,255', AM = '255,200,87', MI = '61,220,151', RD = '255,111,111', SL = '141,182,242';
    const HINT = info.textContent;

    /* ---------- modules: id, name, sub, colour, art, description ---------- */
    const MODS = [
        ['ex1', 'B3 · PUMA', 'Binary UMDF', CY, 'tower', 'B3 production feed: market by order, snapshot and incremental, with the aggressor side.'],
        ['ex2', 'B3 · Profit DLL', 'Windows bridge', CY, 'bridge', 'Book and times and trades through a bridge process outside the container.'],
        ['ex3', 'B3 · Cedro', 'data feed', CY, 'dish', 'Authorized B3 market data distributor with book and trades.'],
        ['ex4', 'Binance', 'open API', CY, 'coin', 'Public book snapshot plus incremental updates and the trade stream.'],
        ['news', 'News gateway', 'NDJSON · TCP 7400', SL, 'papers', 'News without duplicates, five impact levels, and external signals over NDJSON. Never sends orders.'],
        ['pix', 'Replay', 'shadow book', BL, 'replay', 'Recorded sessions; own orders sit in a shadow book with an estimated queue.'],
        ['visa', 'Matching', 'price-time', BL, 'match', 'A real price-time book with synthetic flow, to test protocol, states and rejections.'],
        ['mc', 'Chaos', 'gaps · drops', BL, 'chaos', 'Packet gaps, session drops and restarts mid-session, on a seeded simulated clock.'],
        ['feed', 'Data receive', 'one per source', CY, 'servers', 'One adapter per source: reconnection, gap and snapshot stay in the adapter.'],
        ['queue', 'SPSC queue', 'lock-free', CY, 'queue', 'Single-producer single-consumer queue. Back-pressure, never silent drops.'],
        ['norm', 'Translate', 'fixed point', CY, 'prism', 'Validates and converts to fixed point with the exchange tick, keyed by (exchange, asset).'],
        ['book', 'MarketEvent', 'one contract', CY, 'event', 'Every source becomes the same fixed-size event: trade, book update, snapshot, status.'],
        ['fs', 'Lab', 'backtest', BL, 'tubes', 'Backtest and optimization in batch on the Exchange SIM.'],
        ['mli', 'Models', 'votes with TTL', BL, 'atoms', 'Signal models vote into the consolidator; each vote expires.'],
        ['rl', 'xCTL', 'WASM sandbox', BL, 'cage', 'Custom indicators and strategies compiled to WebAssembly, with a fuel limit per bar.'],
        ['llm', 'AI agents', 'cold path', SL, 'agents', 'Agents summarize news, draft xCTL and review sessions. They never send orders or change risk.'],
        ['anom', 'Data quality', 'gaps · drift', BL, 'quality', 'Finds feed gaps, candles diverging from Profit and late sources.'],
        ['drift', 'Session review', 'real vs SIM', SL, 'lens', 'Explains results per series and compares real with the Exchange SIM.'],
        ['tsu', 'Sequence guard', 'stale · gap', MI, 'guard', 'With a gap, the instrument stops until the book is recovered.'],
        ['arb', 'Series', 'Renko + candles', MI, 'candles', 'One processor per (exchange, asset, timeframe), each in its own thread, identical to Profit.'],
        ['mm', 'Indicators', 'O(1) per event', MI, 'wave', '84 indicators updated incrementally in the thread of their series.'],
        ['cache', 'Book', 'MBO / L1', MI, 'depth', 'Market-by-order book with queue position; price levels are a derived view.'],
        ['dec', 'Consolidator', 'signal', CY, 'orb', 'Consolidates indicator and model votes with hysteresis into one deterministic signal.'],
        ['posn', 'Positions', 'per account', MI, 'coins', 'Positions per (account, portfolio, instrument), as on B3.'],
        ['pre', 'Risk inline', 'every order', AM, 'gate', 'Size, position, price band, rate, open orders and daily loss, before every send.'],
        ['pol', 'Kill switch', '3 layers', AM, 'kill', 'Manual, automatic in the gateway, and at the venue. Any one stops trading alone.'],
        ['hum', 'Human release', 'manual layer', AM, 'human', 'Only a person releases the manual kill switch. Reconciliation divergence stops and waits for a human.'],
        ['ort', 'Order gateway', 'routes · ids', MI, 'router', 'One active route per instrument: client ids, canonical states, filters, throttle.'],
        ['fix', 'Route adapter', 'Exchange SIM', MI, 'plug', 'Translates protocol only. Today the Exchange SIM; B3, Binance and Nasdaq later.'],
        ['hl', 'Journal', 'append-only', MI, 'stack', 'Data Consolidated: every input event, ordered, one file per session. Source of replay.'],
        ['rec', 'Reconciliation', 'continuous', MI, 'scales', 'Fills deduplicated by exec id; on divergence the platform stops.'],
        ['set', 'Renko Data', 'bricks', MI, 'bricks', 'Bricks stored per series; rebuilt from the journal when the mapping changes.'],
        ['pos2', 'Order journal', 'commands · fills', MI, 'ledger', 'Every OrderCommand and ExecutionEvent with timestamps: base of real vs SIM.'],
        ['rep', 'ClickHouse', 'query · Grafana', AM, 'db', 'History, projections, backtests and logs; dashboards in Grafana.']
    ];
    const AUDIT = { id: 'aud', n: 'Audit trail', d: 'Merkle-chained audit batches; the day root goes to the journal.' };
    const M = {};
    MODS.forEach(m => { M[m[0]] = { id: m[0], n: m[1], sub: m[2], c: m[3], art: m[4], d: m[5], f: 0 }; });

    /* ---------- layouts: module centres and zones, in logical pixels ---------- */
    const WIDE = {
        W: 1200, H: 940,
        at: {
            ex1: [105, 92], ex2: [105, 192], ex3: [105, 292], ex4: [105, 392], news: [105, 522], pix: [105, 658], visa: [105, 758], mc: [105, 858],
            feed: [290, 300], queue: [290, 410], norm: [290, 520], book: [290, 630],
            fs: [455, 100], mli: [585, 100], rl: [715, 100], llm: [845, 100], anom: [975, 100], drift: [1105, 100],
            tsu: [462, 320], arb: [597, 320], mm: [732, 320], cache: [462, 465], dec: [597, 465], posn: [732, 465],
            pre: [905, 320], pol: [905, 455], hum: [905, 590], ort: [1102, 320], fix: [1102, 465],
            hl: [462, 755], rec: [612, 755], set: [762, 755], pos2: [912, 755], rep: [1062, 755]
        },
        zones: [
            ['Sources', 22, 22, 166, 424, CY], ['External signals', 22, 456, 166, 128, SL], ['Exchange SIM · active route', 22, 594, 166, 322, BL],
            ['Acquisition', 222, 226, 160, 466, CY], ['Models and AI · cold path', 398, 29, 778, 167, BL],
            ['Instrument engine · thread per series', 398, 226, 402, 302, MI], ['Order manager', 820, 226, 170, 428, AM], ['Gateway', 1024, 226, 152, 302, MI],
            ['Journal and replay · off the critical path', 398, 686, 778, 134, MI]
        ],
        audit: [222, 850, 954, 66]
    };
    const TALL = {
        W: 400, H: 1920,
        at: {
            ex1: [105, 100], ex2: [295, 100], ex3: [105, 208], ex4: [295, 208], news: [200, 344],
            feed: [105, 482], queue: [295, 482], norm: [295, 590], book: [105, 590],
            fs: [70, 728], mli: [200, 728], rl: [330, 728], llm: [70, 836], anom: [200, 836], drift: [330, 836],
            tsu: [70, 974], arb: [200, 974], mm: [330, 974], cache: [70, 1092], dec: [200, 1092], posn: [330, 1092],
            pre: [70, 1236], pol: [200, 1236], hum: [330, 1236], ort: [105, 1374], fix: [295, 1374],
            hl: [70, 1512], rec: [200, 1512], set: [330, 1512], pos2: [105, 1620], rep: [295, 1620],
            pix: [70, 1758], visa: [200, 1758], mc: [330, 1758]
        },
        zones: [
            ['Sources', 6, 28, 388, 236, CY], ['External signals', 6, 272, 388, 130, SL], ['Acquisition', 6, 410, 388, 238, CY],
            ['Models and AI · cold path', 6, 656, 388, 238, BL], ['Instrument engine · thread per series', 6, 902, 388, 254, MI],
            ['Order manager', 6, 1164, 388, 130, AM], ['Gateway', 6, 1302, 388, 130, MI],
            ['Journal and replay · off the critical path', 6, 1440, 388, 238, MI], ['Exchange SIM · active route', 6, 1686, 388, 130, BL]
        ],
        audit: [6, 1830, 388, 74]
    };

    /* ---------- routes: from, to, colour, speed (px/ms), rate (/s), wide path, latency tag ---------- */
    const RT = [];
    const rt = (from, to, c, s, r, wide, o) => RT.push(Object.assign({ from, to, c, s, r, wide, acc: Math.random() }, o || {}));
    [['ex1', 92, 7], ['ex2', 192, 7], ['ex3', 292, 6], ['ex4', 392, 4]].forEach(v => rt(v[0], 'feed', CY, .5, v[2] * .6, [[105, v[1]], [206, v[1]], [206, 300], [290, 300]]));
    [['feed', 'queue', 300], ['queue', 'norm', 410], ['norm', 'book', 520]].forEach(v => rt(v[0], v[1], CY, .3, 6, [[290, v[2]], [366, v[2]], [366, v[2] + 110], [290, v[2] + 110]]));
    rt('book', 'tsu', CY, .55, 9, [[290, 630], [390, 630], [390, 320], [462, 320]]);
    rt('book', 'fs', BL, .45, 3, [[290, 630], [390, 630], [390, 100], [455, 100]]);
    rt('news', 'llm', SL, .3, 1.2, [[105, 522], [210, 522], [210, 212], [845, 212], [845, 100]]);
    rt('mli', 'dec', BL, .3, 3, [[585, 100], [529, 130], [529, 465], [597, 465]]);
    rt('tsu', 'dec', MI, .4, 6, [[462, 320], [529, 320], [529, 465], [597, 465]]);
    rt('cache', 'dec', MI, .25, 5, [[462, 465], [597, 465]]);
    rt('arb', 'dec', MI, .25, 5, [[597, 320], [597, 465]]);
    rt('mm', 'dec', MI, .35, 5, [[732, 320], [665, 320], [665, 465], [597, 465]]);
    rt('dec', 'posn', MI, .25, 2, [[597, 465], [732, 465]]);
    rt('dec', 'pre', AM, .4, 5, [[597, 465], [597, 546], [806, 546], [806, 320], [905, 320]], { order: 1 });
    rt('pre', 'pol', AM, .3, 4, [[905, 320], [976, 320], [976, 455], [905, 455]]);
    rt('hum', 'pol', AM, .2, .8, [[905, 590], [976, 590], [976, 455], [905, 455]]);
    rt('pol', 'ort', AM, .35, 4, [[905, 455], [1010, 455], [1010, 320], [1102, 320]]);
    rt('ort', 'ex1', MI, .9, 6, [[1102, 320], [1188, 320], [1188, 10], [105, 10], [105, 92]], { orders: 1 });
    rt('ort', 'fix', MI, .25, 4, [[1102, 320], [1164, 320], [1164, 465], [1102, 465]]);
    rt('fix', 'pos2', MI, .4, 4, [[1102, 465], [1102, 668], [912, 668], [912, 755]]);
    [['pix', 658, 3], ['visa', 758, 2], ['mc', 858, 2]].forEach(v => rt(v[0], 'hl', BL, .3, v[2], [[105, v[1]], [208, v[1]], [208, 755], [462, 755]]));
    [['hl', 'rec', 462], ['rec', 'set', 612], ['set', 'pos2', 762], ['pos2', 'rep', 912]].forEach(v => rt(v[0], v[1], SL, .18, 2.2, [[v[2], 755], [v[2] + 150, 755]]));

    const TAGS = [[206, 140, 'ns'], [366, 575, 'ns'], [390, 420, 'µs'], [700, 546, 'µs'], [1010, 388, 'ms'], [600, 10, 'µs'], [208, 722, 'ms'], [1010, 668, 'µs'], [837, 755, 'batch']];
    const NOTES = [['submitted orders', 880, 21], ['market data', 300, 706], ['fills', 1128, 640]];

    /* ---------- drawing helpers ---------- */
    let x, L, tall = false, scale = 1, dpr = 1, floor, T = 0, hov = null;
    const rgb = (c, a = 1) => `rgba(${c},${a})`;
    const shade = (c, f) => c.split(',').map(v => Math.round(f > 0 ? +v + (255 - v) * f : v * (1 + f))).join(',');
    const poly = (p, fill, stroke) => {
        x.beginPath(); p.forEach((q, i) => i ? x.lineTo(q[0], q[1]) : x.moveTo(q[0], q[1])); x.closePath();
        if (fill) { x.fillStyle = fill; x.fill(); }
        if (stroke) { x.strokeStyle = stroke; x.lineWidth = 1; x.stroke(); }
    };
    const slab = (cx, cy, r, ht, c, a = 1) => {
        const t = cy - ht, q = r * .5;
        poly([[cx - r, t], [cx, t + q], [cx, cy + q], [cx - r, cy]], rgb(shade(c, -.38), a));
        poly([[cx + r, t], [cx, t + q], [cx, cy + q], [cx + r, cy]], rgb(shade(c, -.6), a));
        poly([[cx - r, t], [cx, t - q], [cx + r, t], [cx, t + q]], rgb(c, a), rgb(shade(c, .55), a * .9));
    };
    const drum = (cx, cy, r, ht, c) => {
        const g = x.createLinearGradient(cx - r, 0, cx + r, 0);
        g.addColorStop(0, rgb(shade(c, -.2))); g.addColorStop(.35, rgb(shade(c, .25))); g.addColorStop(1, rgb(shade(c, -.65)));
        x.fillStyle = g; x.beginPath(); x.ellipse(cx, cy, r, r * .45, 0, 0, Math.PI); x.ellipse(cx, cy - ht, r, r * .45, 0, Math.PI, 0, true); x.closePath(); x.fill();
        x.fillStyle = rgb(shade(c, .2)); x.strokeStyle = rgb(shade(c, .7)); x.lineWidth = 1; x.beginPath(); x.ellipse(cx, cy - ht, r, r * .45, 0, 0, 6.283); x.fill(); x.stroke();
    };
    const glow = (cx, cy, r, c, a) => {
        const g = x.createRadialGradient(cx, cy, 0, cx, cy, r);
        g.addColorStop(0, rgb(c, a)); g.addColorStop(1, rgb(c, 0));
        x.fillStyle = g; x.beginPath(); x.arc(cx, cy, r, 0, 6.283); x.fill();
    };
    const cube = (cx, cy, c, s) => { glow(cx, cy - s * .6, s * 3.2, c, .55); slab(cx, cy, s, s * 1.1, c); };
    const orb = (cx, cy, r, c) => {
        const g = x.createRadialGradient(cx - r * .3, cy - r * .35, r * .1, cx, cy, r);
        g.addColorStop(0, '#fff'); g.addColorStop(.35, rgb(c)); g.addColorStop(1, '#17328f');
        x.fillStyle = g; x.beginPath(); x.arc(cx, cy, r, 0, 6.283); x.fill();
    };
    const line = (p, c, w) => { x.beginPath(); p.forEach((q, i) => i ? x.lineTo(q[0], q[1]) : x.moveTo(q[0], q[1])); x.strokeStyle = c; x.lineWidth = w; x.stroke(); };
    const ring = (cx, cy, rx, ry, c, w, a0 = 0, a1 = 6.283) => { x.beginPath(); x.ellipse(cx, cy, rx, ry, 0, a0, a1); x.strokeStyle = c; x.lineWidth = w; x.stroke(); };
    const box = (a, b, w, h, r) => { x.beginPath(); x.moveTo(a + r, b); x.arcTo(a + w, b, a + w, b + h, r); x.arcTo(a + w, b + h, a, b + h, r); x.arcTo(a, b + h, a, b, r); x.arcTo(a, b, a + w, b, r); x.closePath(); };
    const osc = (speed, phase = 0) => Math.abs(Math.sin(T / speed + phase));

    /* ---------- one small scene per module: (cx, cy) is the top of its pad, k = recent activity ---------- */
    const ART = {
        tower: (cx, cy, k) => { slab(cx, cy, 7, 30, CY); orb(cx, cy - 36, 6 + k * 2, CY); for (let i = 0; i < 2; i++) { const f = (T / 700 + i * .5) % 1; ring(cx, cy - 36, 8 + f * 18, (8 + f * 18) * .45, rgb(CY, 1 - f), 1.5); } },
        bridge: (cx, cy) => { slab(cx - 17, cy - 4, 8, 22, BL); slab(cx + 17, cy + 4, 8, 22, BL); line([[cx - 17, cy - 30], [cx + 17, cy - 22]], rgb(CY, .9), 3); const f = (T / 600) % 1; cube(cx - 17 + f * 34, cy - 31 + f * 8, CY, 4); },
        dish: (cx, cy, k) => { slab(cx, cy, 5, 14, SL); x.beginPath(); x.ellipse(cx, cy - 27, 19, 11, -.5, 0, 6.283); x.fillStyle = '#1B2F7A'; x.fill(); x.strokeStyle = rgb(CY); x.lineWidth = 2; x.stroke(); line([[cx, cy - 27], [cx + 11, cy - 40]], rgb(CY), 2); glow(cx + 11, cy - 40, 9 + k * 6, CY, .9); },
        coin: (cx, cy, k) => { const w = Math.max(3, 16 * osc(520)); x.beginPath(); x.ellipse(cx, cy - 24 - k * 4, w, 16, 0, 0, 6.283); x.fillStyle = rgb(AM); x.fill(); x.strokeStyle = '#FFF1C2'; x.lineWidth = 2; x.stroke(); poly([[cx, cy - 34 - k * 4], [cx + w * .45, cy - 24 - k * 4], [cx, cy - 14 - k * 4], [cx - w * .45, cy - 24 - k * 4]], '#8A6414'); },
        papers: (cx, cy, k) => { for (let i = 0; i < 4; i++) slab(cx, cy - i * 8 - (i === 3 ? 3 + k * 7 : 0), 20, 3, i === 3 ? '220,232,255' : SL); },
        replay: (cx, cy) => { drum(cx, cy, 21, 8, BL); const a = -T / 300; ring(cx, cy - 22, 15, 15, rgb(CY), 3, a, a + 4.6); const e = a + 4.6, ex = cx + Math.cos(e) * 15, ey = cy - 22 + Math.sin(e) * 15; orb(ex, ey, 4, CY); },
        match: (cx, cy) => { const g = osc(300) * 9; slab(cx - 11 - g / 2, cy - 3, 10, 22, MI); slab(cx + 11 + g / 2, cy + 3, 10, 22, RD); if (g < 2) glow(cx, cy - 20, 20, AM, .9); },
        chaos: (cx, cy) => { for (let i = 0; i < 4; i++) { const j = Math.floor(T / 140 + i * 1.7); cube(cx + [-16, 2, 15, -3][i] + Math.sin(j * 91) * 3, cy - [4, 22, 8, -3][i] + Math.sin(j * 53) * 3, j % 5 ? BL : RD, 7); } },
        servers: (cx, cy, k) => { [[-11, -3], [12, 4]].forEach(([dx, dy], n) => { slab(cx + dx, cy + dy, 10, 32, '60,80,190'); for (let i = 0; i < 4; i++) { x.fillStyle = rgb(Math.sin(T / 100 + i * 3 + n * 5) > .2 - k ? MI : BL); x.fillRect(cx + dx - 7, cy + dy - 27 + i * 6, 5, 2.5); } }); },
        queue: (cx, cy) => { ring(cx, cy - 17, 24, 11, rgb(CY, .6), 2); const c = []; for (let i = 0; i < 7; i++) { const a = T / 420 + i * .897; c.push([cx + Math.cos(a) * 24, cy - 17 + Math.sin(a) * 11, i < 5]); } c.sort((a, b) => a[1] - b[1]).forEach(p => cube(p[0], p[1], p[2] ? CY : '40,60,130', 5)); },
        prism: (cx, cy, k) => { const t = cy - 44 - k * 3; poly([[cx, t], [cx - 20, cy - 8], [cx, cy]], rgb(CY, .75), rgb('220,248,255')); poly([[cx, t], [cx + 20, cy - 8], [cx, cy]], rgb(BL, .75), rgb('220,248,255')); line([[cx - 34, cy - 22], [cx - 9, cy - 20]], rgb(SL), 2); line([[cx + 9, cy - 20], [cx + 34, cy - 26]], rgb(CY), 2); line([[cx + 9, cy - 18], [cx + 34, cy - 14]], rgb(MI), 2); },
        event: (cx, cy, k) => { const y = cy - 8 - osc(460) * 7; glow(cx, y - 10, 28 + k * 10, CY, .45 + k * .3); slab(cx, y, 15, 17, CY); },
        tubes: (cx, cy, k) => { [-15, 1, 17].forEach((d, i) => drum(cx + d, cy + (i === 1 ? 5 : 0), 7, 14 + 20 * osc(420, i * 2) + k * 6, i === 1 ? CY : BL)); },
        atoms: (cx, cy, k) => { orb(cx, cy - 22, 9 + k * 3, BL); for (let i = 0; i < 3; i++) { const a = T / 360 + i * 2.094, px = cx + Math.cos(a) * 24, py = cy - 22 + Math.sin(a) * 11; line([[cx, cy - 22], [px, py]], rgb(SL, .6), 1); orb(px, py, 4.5, [CY, MI, AM][i]); } },
        cage: (cx, cy) => { slab(cx, cy - 10 - osc(380) * 4, 9, 11, CY); const r = 20, t = cy - 34, w = rgb(SL, .9); [[cx - r, 0], [cx, r / 2], [cx + r, 0]].forEach(([px, d]) => line([[px, cy + d], [px, t + d]], w, 1.2)); line([[cx - r, t], [cx, t - r / 2], [cx + r, t], [cx, t + r / 2], [cx - r, t]], w, 1.2); },
        agents: (cx, cy, k) => { const y = cy - 24 + Math.sin(T / 300) * 3; glow(cx, y, 30 + k * 12, SL, .5); orb(cx, y, 13, SL); ring(cx, y, 22, 7, rgb(CY, .9), 1.5); const a = T / 250; glow(cx + Math.cos(a) * 22, y + Math.sin(a) * 7, 6, CY, 1); },
        quality: (cx, cy) => { for (let i = 0; i < 5; i++) { const bad = Math.floor(T / 700) % 5 === i; slab(cx - 22 + i * 11, cy - 4 + i * 2, 5, bad ? 6 : 16 + 12 * osc(500, i), bad ? RD : BL); } },
        lens: (cx, cy) => { slab(cx, cy, 20, 5, SL); const d = Math.sin(T / 500) * 9; ring(cx - 3 + d, cy - 27, 12, 12, rgb(CY), 4); line([[cx + 5 + d, cy - 18], [cx + 15 + d, cy - 8]], rgb(CY), 4); glow(cx - 3 + d, cy - 27, 11, CY, .35); },
        guard: (cx, cy, k) => { const t = cy - 38; poly([[cx, t], [cx + 18, t + 7], [cx + 14, cy - 12], [cx, cy], [cx - 14, cy - 12], [cx - 18, t + 7]], rgb(shade(MI, -.45), .95), rgb(MI)); line([[cx - 7, cy - 20], [cx - 1, cy - 14], [cx + 9, cy - 27]], rgb('220,255,238', .7 + k * .3), 3); },
        candles: (cx, cy) => { for (let i = 0; i < 5; i++) { const up = Math.sin(i * 2.3 + Math.floor(T / 600)) > 0, h = 8 + 14 * osc(330, i * 1.3), px = cx - 20 + i * 10, y = cy - 6 - i * 2; line([[px, y + 4], [px, y - h - 6]], rgb(up ? MI : RD), 1.2); x.fillStyle = rgb(up ? MI : RD); x.fillRect(px - 3.5, y - h, 7, h); } },
        wave: (cx, cy) => { for (let i = 0; i < 7; i++) cube(cx - 24 + i * 8, cy - 12 - Math.sin(T / 200 + i * .9) * 11, i % 2 ? CY : MI, 4); },
        depth: (cx, cy) => { for (let i = 0; i < 6; i++) { const bid = i < 3, d = (i - 2.5) * 10; slab(cx + d, cy + d * .25, 5, 6 + (bid ? 3 - i : i - 2) * 5 + 9 * osc(130, i * 1.7), bid ? MI : RD); } },
        orb: (cx, cy, k) => { slab(cx, cy, 17, 8, BL); const y = cy - 34 + Math.sin(T / 260) * 2, r = 16 + k * 4; glow(cx, y, r * 2.6, CY, .45 + k * .4); orb(cx, y, r, CY); ring(cx, y, r * 1.6, r * .5, rgb(CY, .85), 1.5); },
        coins: (cx, cy) => { [[-14, 4], [3, 7], [18, 3]].forEach(([d, n], i) => { for (let j = 0; j < n; j++) drum(cx + d, cy + (i === 1 ? 5 : 0) - j * 5, 8, 4, i === 1 ? AM : MI); }); },
        gate: (cx, cy, k) => { slab(cx - 20, cy - 4, 6, 36, AM); const sy = cy - 10 - 22 * osc(280); poly([[cx - 20, sy - 4], [cx + 20, sy + 6], [cx + 20, sy + 10], [cx - 20, sy]], rgb(AM, .6 + k * .4)); slab(cx + 20, cy + 6, 6, 36, AM); poly([[cx - 26, cy - 44], [cx - 20, cy - 48], [cx + 26, cy - 34], [cx + 20, cy - 30]], rgb(AM), rgb('255,240,200')); },
        kill: (cx, cy, k) => { drum(cx, cy, 20, 9, '120,94,40'); drum(cx, cy - 9, 11, 9 - k * 5, RD); for (let i = 0; i < 3; i++) glow(cx - 14 + i * 14, cy - 34, 6, Math.floor(T / 350) % 3 === i ? AM : '130,100,40', 1); },
        human: (cx, cy, k) => { glow(cx, cy - 20, 28 + k * 10, AM, .3); x.fillStyle = '#FFF0C8'; x.beginPath(); x.arc(cx, cy - 36, 8, 0, 6.283); x.fill(); x.beginPath(); x.arc(cx, cy - 10, 16, Math.PI, 0); x.fill(); const c = (T / 1400) % 1; ring(cx, cy - 20, 27, 27, rgb(AM, .9), 2, -1.57, -1.57 + c * 6.283); },
        router: (cx, cy, k) => { drum(cx, cy, 22, 11, BL); drum(cx, cy - 11, 10, 18 + k * 8, MI); for (let i = 0; i < 4; i++) { const a = T / 300 + i * 1.571; glow(cx + Math.cos(a) * 29, cy - 16 + Math.sin(a) * 13, 6, MI, .95); } },
        plug: (cx, cy) => { const g = osc(400) * 7; slab(cx - 13 - g / 2, cy - 5, 11, 16, BL); slab(cx + 13 + g / 2, cy + 5, 11, 16, MI); line([[cx - 4 - g / 2, cy - 14], [cx + 4 + g / 2, cy - 8]], rgb(CY), 3); if (g < 2) glow(cx, cy - 12, 16, CY, .9); },
        stack: (cx, cy, k) => { const n = 3 + Math.floor(T / 420) % 4; for (let i = 0; i < n; i++) slab(cx, cy - i * 7, 21, 4.5, i === n - 1 ? shade(MI, k * .6) : '52,150,130'); },
        scales: (cx, cy) => { slab(cx, cy, 5, 28, SL); const t = Math.sin(T / 420) * 5; line([[cx - 23, cy - 30 - t], [cx + 23, cy - 30 + t]], rgb('220,232,255'), 2.5); [[-23, -t], [23, t]].forEach(([d, o]) => { line([[cx + d, cy - 30 + o], [cx + d, cy - 16 + o]], rgb(SL), 1); drum(cx + d, cy - 11 + o, 9, 4, MI); }); },
        bricks: (cx, cy) => { const n = 2 + Math.floor(T / 300) % 5; for (let i = 0; i < n; i++) slab(cx - 22 + i * 9, cy + 4 - i * 6, 8, 8, i < 3 ? MI : CY); },
        ledger: (cx, cy) => { poly([[cx - 22, cy - 30], [cx, cy - 20], [cx, cy], [cx - 22, cy - 10]], '#DCE8FF', rgb(BL)); poly([[cx + 22, cy - 30], [cx, cy - 20], [cx, cy], [cx + 22, cy - 10]], '#B9CBF5', rgb(BL)); const n = Math.floor(T / 220) % 4; for (let i = 0; i <= n; i++) { line([[cx - 18, cy - 24 + i * 4.5], [cx - 4, cy - 18 + i * 4.5]], rgb(i % 2 ? RD : '23,120,90'), 1.6); line([[cx + 4, cy - 18 + i * 4.5], [cx + 18, cy - 24 + i * 4.5]], rgb('50,70,160'), 1.6); } },
        db: (cx, cy, k) => { for (let i = 0; i < 3; i++) drum(cx, cy - i * 13, 20, 10, i === Math.floor(T / 250) % 3 ? '255,222,130' : AM); }
    };

    /* ---------- geometry of the current layout ---------- */
    const pos = id => L.at[id];
    const pathOf = r => {
        if (!tall) return r.wide;
        const a = pos(r.from), b = pos(r.to);
        if (r.orders) return [a, [4, a[1]], [4, b[1]], b];
        if (a[1] === b[1] || a[0] === b[0]) return [a, b];
        const my = (a[1] + b[1]) / 2;
        return [a, [a[0], my], [b[0], my], b];
    };
    const measure = r => { r.p = pathOf(r); r.L = [0]; for (let i = 1; i < r.p.length; i++) r.L.push(r.L[i - 1] + Math.hypot(r.p[i][0] - r.p[i - 1][0], r.p[i][1] - r.p[i - 1][1])); r.len = r.L[r.L.length - 1] || 1; };
    const pt = (r, d) => { const s = r.L; let i = 1; while (i < s.length - 1 && s[i] < d) i++; const f = (d - s[i - 1]) / ((s[i] - s[i - 1]) || 1); return [r.p[i - 1][0] + (r.p[i][0] - r.p[i - 1][0]) * f, r.p[i - 1][1] + (r.p[i][1] - r.p[i - 1][1]) * f]; };

    /* static layer: tiled floor, zones and rails, drawn once per size */
    const paintFloor = () => {
        floor = document.createElement('canvas'); floor.width = cv.width; floor.height = cv.height;
        const main = x; x = floor.getContext('2d'); x.setTransform(dpr * scale, 0, 0, dpr * scale, 0, 0);
        x.fillStyle = '#070D24'; x.fillRect(0, 0, L.W, L.H);
        const s = 34;
        for (let j = 0; j * s / 2 < L.H + s; j++) for (let i = 0; i * s * 2 < L.W + s * 2; i++) {
            const cx = i * s * 2 + (j % 2) * s, cy = j * s / 2, n = Math.abs(Math.sin(i * 12.9 + j * 78.2) * 43758) % 1;
            if (n > .94) slab(cx, cy, s * .82, 5 + n * 4, '34,62,170', .45);
            else poly([[cx - s, cy], [cx, cy - s / 2], [cx + s, cy], [cx, cy + s / 2]], rgb(BL, n * .07), rgb(BL, .11));
        }
        for (const [title, zx, zy, zw, zh, c] of L.zones) {
            /* raised glass platform */
            box(zx, zy + 7, zw, zh, 14); x.fillStyle = rgb(shade(c, -.7), .55); x.fill();
            box(zx, zy, zw, zh, 14); const g = x.createLinearGradient(0, zy, 0, zy + zh); g.addColorStop(0, rgb(c, .13)); g.addColorStop(1, 'rgba(11,22,64,.62)'); x.fillStyle = g; x.fill();
            x.strokeStyle = rgb(c, .55); x.lineWidth = 1; x.stroke();
            let size = 11; const t = title.toUpperCase();
            do { x.font = `600 ${size}px "JetBrains Mono", monospace`; size -= .5; } while (x.measureText(t).width > zw - 14 && size > 7);
            x.textAlign = 'left'; x.textBaseline = 'middle'; x.fillStyle = rgb(c); x.fillText(t, zx + Math.max(7, Math.min(12, (zw - x.measureText(t).width) / 2)), zy + 14);
        }
        x.lineJoin = 'round'; x.lineCap = 'round';
        for (const r of RT) { line(r.p, rgb(r.c, .1), 9); line(r.p, rgb(r.c, .5), 1.6); }
        x = main;
    };
    const resize = () => {
        const css = cv.parentElement.clientWidth;
        tall = css < 760; L = tall ? TALL : WIDE; scale = css / L.W; dpr = Math.min(devicePixelRatio || 1, 2);
        cv.style.aspectRatio = L.W + ' / ' + L.H;
        cv.width = Math.round(css * dpr); cv.height = Math.round(css * L.H / L.W * dpr);
        x = cv.getContext('2d');
        RT.forEach(measure); SG.length = 0; paintFloor();
    };

    /* ---------- simulation ---------- */
    const SG = [], sparks = [];
    const burst = (p, c, n) => { for (let i = 0; i < n; i++) sparks.push({ x: p[0], y: p[1] - 14, vx: rnd(-.12, .12), vy: rnd(-.16, .02), t: 1, c }); };
    const step = dt => {
        T += dt;
        for (const r of RT) {
            r.acc += r.r * dt / 1000;
            while (r.acc >= 1) { r.acc--; if (SG.length < 220) SG.push({ r, t: 0, c: r.orders ? (Math.random() < .86 ? MI : RD) : r.c }); }
        }
        for (let i = SG.length - 1; i >= 0; i--) {
            const g = SG[i]; g.t += g.r.s * dt / g.r.len;
            if (g.t < 1) continue;
            const m = M[g.r.to]; m.f = 1;
            if (g.r.order) { if (Math.random() < .16) burst(pos('pre'), RD, 12); }
            if (g.r.to === 'ex1') burst(pos('ex1'), g.c, 5);
            SG.splice(i, 1);
        }
        const dec = Math.exp(-dt / 220); for (const id in M) M[id].f *= dec;
        for (let i = sparks.length - 1; i >= 0; i--) { const s = sparks[i]; s.x += s.vx * dt; s.y += s.vy * dt; s.vy += .0004 * dt; s.t -= dt / 520; if (s.t <= 0) sparks.splice(i, 1); }
    };

    const chip = (m, cx, cy, on) => {
        x.textAlign = 'center'; x.textBaseline = 'middle';
        x.font = '700 12.5px "Space Grotesk", sans-serif'; const a = x.measureText(m.n).width;
        x.font = '400 9.5px "JetBrains Mono", monospace'; const w = Math.min(126, Math.max(a, x.measureText(m.sub).width) + 14);
        box(cx - w / 2, cy + 19, w, 31, 7); x.fillStyle = on ? '#142566' : 'rgba(9,17,48,.93)'; x.fill();
        x.strokeStyle = rgb(m.c, on ? 1 : .6 + m.f * .4); x.lineWidth = on ? 2 : 1; x.stroke();
        x.fillStyle = rgb(m.c); x.fillText(m.sub, cx, cy + 42, w - 8);
        x.font = '700 12.5px "Space Grotesk", sans-serif'; x.fillStyle = '#E4ECFF'; x.fillText(m.n, cx, cy + 30, w - 8);
    };
    const audit = () => {
        const [ax, ay, aw, ah] = L.audit, on = hov === 'aud';
        box(ax, ay, aw, ah, 12); x.fillStyle = 'rgba(11,22,64,.92)'; x.fill(); x.strokeStyle = rgb(SL, on ? 1 : .55); x.lineWidth = on ? 2 : 1; x.stroke();
        x.textBaseline = 'middle'; x.textAlign = 'left'; x.font = '700 12.5px "Space Grotesk", sans-serif'; x.fillStyle = '#E4ECFF'; x.fillText('Audit trail', ax + 14, ay + 15);
        x.textAlign = 'right'; x.font = '400 9.5px "JetBrains Mono", monospace'; x.fillStyle = rgb(SL); x.fillText('every decision timestamped and sealed', ax + aw - 14, ay + 15);
        /* a chain of sealed blocks that keeps moving */
        const gap = 34, off = (T / 22) % gap, y = ay + 43;
        x.save(); box(ax + 4, ay + 24, aw - 8, ah - 26, 6); x.clip();
        line([[ax, y - 4], [ax + aw, y - 4]], rgb(SL, .5), 2);
        for (let i = -1; i * gap < aw + gap; i++) slab(ax + i * gap + off, y + 3, 10, 9, i % 5 ? SL : CY);
        x.restore();
    };

    const draw = () => {
        x.setTransform(1, 0, 0, 1, 0, 0); x.drawImage(floor, 0, 0);
        x.setTransform(dpr * scale, 0, 0, dpr * scale, 0, 0);
        x.lineCap = 'round'; x.lineJoin = 'round';
        if (hov) for (const r of RT) if (r.from === hov || r.to === hov) line(r.p, rgb(r.c, .95), 2.6);
        for (const g of SG) {
            const r = g.r, d = g.t * r.len, p = pt(r, d), q = pt(r, Math.max(0, d - 26));
            line([q, p], rgb(g.c, .6), 3.5); cube(p[0], p[1] + 2, g.c, 4.6);
        }
        /* latency tags and notes sit on the rails */
        if (!tall) {
            x.textAlign = 'center'; x.textBaseline = 'middle'; x.font = '600 9.5px "JetBrains Mono", monospace';
            for (const [tx, ty, t] of TAGS) { const w = x.measureText(t).width + 10; box(tx - w / 2, ty - 8, w, 16, 4); x.fillStyle = '#070D24'; x.fill(); x.strokeStyle = rgb(CY, .85); x.lineWidth = 1; x.stroke(); x.fillStyle = rgb(CY); x.fillText(t, tx, ty + .5); }
            x.font = '400 10px "JetBrains Mono", monospace'; x.fillStyle = '#8FA3CF';
            for (const [t, tx, ty] of NOTES) x.fillText(t, tx, ty);
        }
        for (const id in M) {
            const m = M[id], [cx, cy] = pos(id), on = hov === id, hit = on ? 1 : m.f;
            glow(cx, cy, 46 + hit * 16, m.c, .15 + hit * .3);
            slab(cx, cy + 9, 34, 5, shade(m.c, -.62));
            slab(cx, cy + 3, 28, 3, shade(m.c, -.45));
            ART[m.art](cx, cy, m.f);
            chip(m, cx, cy, on);
        }
        audit();
        for (const s of sparks) { x.fillStyle = rgb(s.c, Math.max(0, s.t)); x.fillRect(s.x - 2, s.y - 2, 4, 4); }
    };

    /* ---------- controls ---------- */
    const pick = e => {
        const b = cv.getBoundingClientRect(), px = (e.clientX - b.left) / scale, py = (e.clientY - b.top) / scale;
        let f = null;
        for (const id in M) { const [cx, cy] = pos(id); if (Math.abs(px - cx) <= 62 && py >= cy - 48 && py <= cy + 52) f = M[id]; }
        const [ax, ay, aw, ah] = L.audit;
        if (px >= ax && px <= ax + aw && py >= ay && py <= ay + ah) f = AUDIT;
        hov = f ? f.id : null; cv.style.cursor = f ? 'pointer' : 'default';
        info.textContent = f ? f.n + ': ' + f.d : HINT;
        if (paused) draw();
    };
    cv.addEventListener('pointermove', pick); cv.addEventListener('pointerdown', pick);
    cv.addEventListener('pointerleave', e => { if (e.pointerType === 'touch') return; hov = null; info.textContent = HINT; if (paused) draw(); });

    let vis = false, paused = rm, last = 0, raf = 0;
    const frame = ts => { const dt = Math.min(50, ts - last || 16); last = ts; step(dt); draw(); raf = requestAnimationFrame(frame); };
    const run = () => {
        cancelAnimationFrame(raf); last = 0;
        btn.textContent = paused ? 'Play' : 'Pause';
        btn.setAttribute('aria-pressed', String(paused));
        if (!paused && vis) raf = requestAnimationFrame(frame);
    };
    btn.addEventListener('click', () => { paused = !paused; run(); });
    const start = () => { resize(); for (let i = 0; i < 200; i++) step(16); /* already busy on first sight */ draw(); };
    start();
    let width = cv.parentElement.clientWidth;
    new ResizeObserver(() => { if (cv.parentElement.clientWidth !== width) { width = cv.parentElement.clientWidth; start(); } }).observe(cv.parentElement);
    if (document.fonts) document.fonts.ready.then(() => { paintFloor(); draw(); });
    new IntersectionObserver(e => { vis = e[0].isIntersecting; run(); }, { threshold: 0 }).observe(cv);
})();
