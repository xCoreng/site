// simple line icons, drawn in a 40x40 box at (x,y)
function icon(kind, x, y, color = C.cyan, s = 1) {
  const g = el('g', { transform: `translate(${x},${y}) scale(${s})`, fill: 'none', stroke: color, 'stroke-width': 2, 'stroke-linecap': 'round', 'stroke-linejoin': 'round' });
  const p = d => el('path', { d }, g);
  switch (kind) {
    case 'exchange': p('M4 16L20 6L36 16Z'); p('M8 18V32M16 18V32M24 18V32M32 18V32'); p('M4 35H36'); break;
    case 'fiber': p('M2 12C12 4 18 20 28 12S38 10 38 10'); p('M2 22C12 14 18 30 28 22S38 20 38 20'); p('M2 32C12 24 18 40 28 32S38 30 38 30'); break;
    case 'serdes': el('rect', { x: 6, y: 6, width: 28, height: 28, rx: 4 }, g); p('M2 14H6M2 20H6M2 26H6M34 14H38M34 20H38M34 26H38M14 2V6M20 2V6M26 2V6M14 34V38M20 34V38M26 34V38'); p('M15 16L20 20L15 24M21 24H26'); break;
    case 'parser': p('M12 6C6 6 8 18 3 20C8 22 6 34 12 34'); p('M28 6C34 6 32 18 37 20C32 22 34 34 28 34'); p('M16 15H24M16 20H24M16 25H21'); break;
    case 'book': p('M6 8H18M6 14H22M6 20H14'); p('M22 26H34M18 32H34M26 20H34'); p('M20 4V36'); break;
    case 'bolt': p('M23 3L9 23H20L17 37L31 16H20Z'); break;
    case 'shield': p('M20 3L34 9V19C34 28 28 34 20 37C12 34 6 28 6 19V9Z'); p('M13 20L18 25L27 15'); break;
    case 'send': p('M4 20H30'); p('M22 11L31 20L22 29'); p('M34 8V32'); break;
    case 'cpu': el('rect', { x: 8, y: 8, width: 24, height: 24, rx: 3 }, g); el('rect', { x: 14, y: 14, width: 12, height: 12, rx: 2 }, g); p('M14 2V8M20 2V8M26 2V8M14 32V38M20 32V38M26 32V38M2 14H8M2 20H8M2 26H8M32 14H38M32 20H38M32 26H38'); break;
    case 'clock': el('circle', { cx: 20, cy: 20, r: 15 }, g); p('M20 10V20L27 24'); break;
    case 'people': el('circle', { cx: 13, cy: 13, r: 5 }, g); el('circle', { cx: 28, cy: 13, r: 5 }, g); p('M3 34C3 25 23 25 23 34M18 34C18 25 38 25 38 34'); break;
    case 'gauge': p('M5 28A15 15 0 0 1 35 28'); p('M20 28L28 16'); el('circle', { cx: 20, cy: 28, r: 2.5 }, g); break;
    case 'db': el('ellipse', { cx: 20, cy: 9, rx: 13, ry: 5 }, g); p('M7 9V31C7 34 33 34 33 31V9M7 20C7 23 33 23 33 20'); break;
    case 'rack': el('rect', { x: 7, y: 3, width: 26, height: 34, rx: 3 }, g); p('M11 11H29M11 19H29M11 27H29'); break;
    case 'kill': el('circle', { cx: 20, cy: 20, r: 15 }, g); p('M20 9V20'); p('M13 13A10 10 0 1 0 27 13'); break;
  }
  return g;
}
