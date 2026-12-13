// xCoreng figure toolkit: renders SVG figures at 1600x900 (CSS px)
const C = {
  ink0:'#050A1C', ink1:'#070D24', navy:'#0B1640', indigo:'#1B2A6B', royal:'#4A6CF0',
  blue:'#3B6CE0', sky:'#8DB6F2', ice:'#D6E6FF', cyan:'#4FD8FF', coral:'#FF6B6B',
  mint:'#3DDC97', amber:'#FFC857', white:'#F4F8FF', mute:'#8FA3CF', line:'#2A3B7A'
};
const W = 1600, H = 900;
const NS = 'http://www.w3.org/2000/svg';
let svg, layer;

function el(tag, attrs = {}, parent) {
  const e = document.createElementNS(NS, tag);
  for (const k in attrs) if (attrs[k] !== undefined && attrs[k] !== null) e.setAttribute(k, attrs[k]);
  (parent || layer || svg).appendChild(e);
  return e;
}
function txt(x, y, s, o = {}, parent) {
  const t = el('text', {
    x, y, fill: o.fill || C.white, 'font-size': o.size || 16,
    'font-family': o.mono ? 'JBM' : (o.display ? 'SG' : 'Inter'),
    'font-weight': o.weight || 400, 'text-anchor': o.anchor || 'start',
    'letter-spacing': o.ls, opacity: o.opacity, 'dominant-baseline': o.baseline,
    'font-style': o.italic ? 'italic' : undefined
  }, parent);
  const lines = Array.isArray(s) ? s : [s];
  if (lines.length === 1) t.textContent = lines[0];
  else lines.forEach((ln, i) => {
    const ts = el('tspan', { x, dy: i === 0 ? 0 : (o.lh || (o.size || 16) * 1.3) }, t);
    ts.textContent = ln;
  });
  return t;
}

function initFigure({ num, kicker, title, subtitle, source, bg = true }) {
  document.body.style.margin = 0;
  document.body.style.background = C.ink1;
  svg = document.createElementNS(NS, 'svg');
  svg.setAttribute('width', W); svg.setAttribute('height', H);
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
  document.body.appendChild(svg);
  const defs = el('defs');
  defs.innerHTML = `
  <radialGradient id="bgGrad" cx="75%" cy="10%" r="95%">
    <stop offset="0" stop-color="#16246A"/><stop offset=".45" stop-color="#0B1640"/><stop offset="1" stop-color="#050A1C"/>
  </radialGradient>
  <linearGradient id="cardGrad" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#1E2F7A" stop-opacity=".95"/><stop offset="1" stop-color="#0E1A4C" stop-opacity=".95"/>
  </linearGradient>
  <linearGradient id="cardGradDark" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#14215A" stop-opacity=".9"/><stop offset="1" stop-color="#0A1338" stop-opacity=".9"/>
  </linearGradient>
  <linearGradient id="gloss" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#FFFFFF" stop-opacity=".16"/><stop offset=".5" stop-color="#FFFFFF" stop-opacity=".02"/><stop offset="1" stop-color="#FFFFFF" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="flow" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="${C.blue}"/><stop offset="1" stop-color="${C.cyan}"/>
  </linearGradient>
  <linearGradient id="flowV" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="${C.cyan}"/><stop offset="1" stop-color="${C.blue}"/>
  </linearGradient>
  <linearGradient id="fadeR" x1="0" y1="0" x2="1" y2="0">
    <stop offset="0" stop-color="#050A1C" stop-opacity="1"/><stop offset=".55" stop-color="#050A1C" stop-opacity=".2"/><stop offset="1" stop-color="#050A1C" stop-opacity="0"/>
  </linearGradient>
  <linearGradient id="fadeB" x1="0" y1="0" x2="0" y2="1">
    <stop offset="0" stop-color="#050A1C" stop-opacity="0"/><stop offset="1" stop-color="#050A1C" stop-opacity="1"/>
  </linearGradient>
  <filter id="glow" x="-50%" y="-50%" width="200%" height="200%">
    <feGaussianBlur stdDeviation="4" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <filter id="glowBig" x="-50%" y="-50%" width="200%" height="200%">
    <feGaussianBlur stdDeviation="12" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge>
  </filter>
  <filter id="shadow" x="-20%" y="-20%" width="140%" height="150%">
    <feDropShadow dx="0" dy="10" stdDeviation="12" flood-color="#000" flood-opacity=".45"/>
  </filter>
  <radialGradient id="texFade" cx="1" cy="0" r="1"><stop offset="0" stop-color="#fff"/><stop offset=".55" stop-color="#fff" stop-opacity=".5"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient>
  <mask id="texMask" maskUnits="userSpaceOnUse" x="0" y="0" width="1600" height="900"><rect x="1000" y="-60" width="640" height="656" fill="url(#texFade)"/></mask>
  <pattern id="grid" width="32" height="32" patternUnits="userSpaceOnUse">
    <path d="M32 0H0V32" fill="none" stroke="#3B6CE0" stroke-opacity=".07" stroke-width="1"/>
  </pattern>`;
  ['cyan', 'sky', 'coral', 'mint', 'amber', 'mute', 'white'].forEach(c => {
    defs.innerHTML += `<marker id="ah-${c}" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0 0L10 5L0 10z" fill="${C[c]}"/></marker>`;
  });
  layer = el('g');
  if (bg) {
    el('rect', { x: 0, y: 0, width: W, height: H, fill: 'url(#bgGrad)' });
    // brand texture (xCoreng blue tiles) top-right, faded
    el('image', { href: 'tiles.png', x: 1000, y: -60, width: 640, height: 656, opacity: .30, preserveAspectRatio: 'xMidYMid slice', mask: 'url(#texMask)' });
    el('rect', { x: 0, y: 0, width: W, height: H, fill: 'url(#grid)' });
  }
  if (title) {
    txt(64, 70, (kicker || '').toUpperCase(), { size: 14, fill: C.cyan, weight: 600, ls: 3, mono: true });
    txt(64, 116, title, { size: 40, weight: 700, display: true });
    if (subtitle) txt(64, 152, subtitle, { size: 19, fill: C.sky });
    el('rect', { x: 64, y: 172, width: 72, height: 4, rx: 2, fill: 'url(#flow)' });
  }
  footer(num, source);
}

function wordmark(x, y, scale = 1, parent) {
  const g = el('g', { transform: `translate(${x},${y}) scale(${scale})` }, parent);
  // tile mark: 2x2 glossy blocks echoing the brand texture
  const tiles = [[0, 0, 15, 15, C.royal], [18, 0, 15, 15, C.sky], [0, 18, 15, 15, C.cyan], [18, 18, 15, 15, C.indigo]];
  tiles.forEach(([tx, ty, tw, th, f]) => {
    el('rect', { x: tx, y: ty, width: tw, height: th, rx: 3, fill: f }, g);
    el('rect', { x: tx, y: ty, width: tw, height: th / 2, rx: 3, fill: '#fff', opacity: .18 }, g);
  });
  const t = el('text', { x: 44, y: 22, 'font-family': 'SG', 'font-size': 26, 'font-weight': 700, fill: C.white, 'letter-spacing': .5 }, g);
  const a = el('tspan', { fill: C.cyan }, t); a.textContent = 'x';
  const b = el('tspan', {}, t); b.textContent = 'Coreng';
  txt(45, 36, 'TECHNOLOGIES', { size: 9.5, fill: C.sky, ls: 3.1, weight: 600, mono: true }, g);
  return g;
}

function footer(num, source) {
  el('line', { x1: 64, y1: H - 58, x2: W - 64, y2: H - 58, stroke: C.line, 'stroke-width': 1 });
  wordmark(64, H - 44, .8);
  txt(W / 2, H - 24, 'HFT on FPGA: Anatomy of an Order in Nanoseconds', { size: 13, fill: C.mute, anchor: 'middle' });
  txt(W - 64, H - 24, (num ? `FIGURE ${num}` : '') + (source ? `  ·  ${source}` : ''), { size: 12, fill: C.mute, anchor: 'end', mono: true, ls: 1 });
}

function card(x, y, w, h, o = {}) {
  const g = el('g', { filter: o.noShadow ? undefined : 'url(#shadow)' });
  const accent = o.accent || C.blue;
  el('rect', { x, y, width: w, height: h, rx: o.rx || 12, fill: o.dark ? 'url(#cardGradDark)' : 'url(#cardGrad)', stroke: accent, 'stroke-opacity': o.strokeOpacity || .75, 'stroke-width': o.sw || 1.5, 'stroke-dasharray': o.dash }, g);
  el('rect', { x: x + 1, y: y + 1, width: w - 2, height: Math.min(h / 2, 40), rx: (o.rx || 12) - 1, fill: 'url(#gloss)' }, g);
  if (o.bar !== false) el('rect', { x, y: y + 12, width: 4, height: h - 24, rx: 2, fill: accent }, g);
  let ty = y + (o.padTop || 30);
  if (o.tag) {
    const tw = o.tag.length * 7.6 + 18;
    el('rect', { x: x + 16, y: y + 14, width: tw, height: 22, rx: 11, fill: accent, opacity: .18 }, g);
    txt(x + 16 + tw / 2, y + 29, o.tag, { size: 11.5, fill: accent, anchor: 'middle', mono: true, weight: 700, ls: 1 }, g);
    ty += 30;
  }
  if (o.title) {
    txt(x + 18, ty, o.title, { size: o.titleSize || 18, weight: 700, display: true, fill: o.titleFill || C.white }, g);
    ty += (o.titleSize || 18) * 0.5 + 14;
  }
  if (o.lines) {
    txt(x + 18, ty + 4, o.lines, { size: o.size || 14, fill: o.lineFill || C.ice, lh: o.lh || 20 }, g);
  }
  if (o.chip) chip(x + w - 16, y + h - 16, o.chip, { anchor: 'end', color: o.chipColor || C.cyan }, g);
  return g;
}

function chip(x, y, s, o = {}, parent) {
  const g = el('g', {}, parent);
  const w = s.length * (o.size ? o.size * .62 : 7.6) + 20, h = o.h || 24;
  const x0 = o.anchor === 'end' ? x - w : (o.anchor === 'middle' ? x - w / 2 : x);
  el('rect', { x: x0, y: y - h, width: w, height: h, rx: h / 2, fill: o.fill || '#06102E', stroke: o.color || C.cyan, 'stroke-width': 1.2, 'stroke-opacity': .9 }, g);
  txt(x0 + w / 2, y - h / 2 + 4.5, s, { size: o.size || 12.5, fill: o.color || C.cyan, anchor: 'middle', mono: true, weight: 700 }, g);
  return g;
}

function arrow(pts, o = {}) {
  const color = o.color || 'cyan';
  const d = 'M' + pts.map(p => p.join(' ')).join(' L');
  if (o.glow !== false) el('path', { d, fill: 'none', stroke: C[color], 'stroke-width': (o.w || 2.5) + 5, 'stroke-opacity': .12, 'stroke-linejoin': 'round' });
  return el('path', { d, fill: 'none', stroke: C[color], 'stroke-width': o.w || 2.5, 'stroke-dasharray': o.dash, 'marker-end': o.noHead ? undefined : `url(#ah-${color})`, 'marker-start': o.both ? `url(#ah-${color})` : undefined, 'stroke-linejoin': 'round', 'stroke-linecap': 'round' });
}

function zone(x, y, w, h, label, color, o = {}) {
  el('rect', { x, y, width: w, height: h, rx: 18, fill: color, 'fill-opacity': o.fo || .05, stroke: color, 'stroke-opacity': .55, 'stroke-width': 1.5, 'stroke-dasharray': o.dash || '6 6' });
  if (label) {
    const tw = label.length * 9.6 + 30;
    el('rect', { x: x + 20, y: y - 13, width: tw, height: 26, rx: 13, fill: C.ink1, stroke: color, 'stroke-width': 1.5 });
    txt(x + 20 + tw / 2, y + 5, label, { size: 13, fill: color, anchor: 'middle', mono: true, weight: 700, ls: 1.5 });
  }
}

function numBadge(x, y, n, color = C.cyan, r = 17) {
  el('circle', { cx: x, cy: y, r: r + 5, fill: color, opacity: .15 });
  el('circle', { cx: x, cy: y, r, fill: C.ink1, stroke: color, 'stroke-width': 2 });
  txt(x, y + 5.5, String(n).padStart(2, '0'), { size: 15, anchor: 'middle', fill: color, weight: 700, mono: true });
}

function pulse(x, y, color = C.cyan, r = 5) {
  el('circle', { cx: x, cy: y, r: r * 2.6, fill: color, opacity: .12 });
  el('circle', { cx: x, cy: y, r, fill: color, filter: 'url(#glow)' });
}
