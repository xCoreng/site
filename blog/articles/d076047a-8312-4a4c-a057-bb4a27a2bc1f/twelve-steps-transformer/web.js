/* page behaviour: interactive scenes, step tabs, step rail */
(function () {
  if (!window.XC) return;
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  document.documentElement.classList.add('js');
  document.querySelectorAll('figure.scene').forEach(fig => {
    const id = fig.dataset.scene, sc = XC.SCENES[id], stage = fig.querySelector('.stage'), bar = fig.querySelector('.ctrls');
    const canvas = document.createElement('canvas');
    canvas.setAttribute('role', 'img'); if (!sc.flat) canvas.tabIndex = 0;
    canvas.setAttribute('aria-label', sc.flat ? 'Interactive diagram: ' + sc.title + '. ' + sc.sub + '.' : 'Interactive 3D scene: ' + sc.title + '. ' + sc.sub + '. Drag or use the arrow keys to rotate.');
    stage.appendChild(canvas);
    const S = XC.defaults(id); let cam = Object.assign({}, sc.cam), visible = false, t = 0, last = 0, raf = 0, user = false;
    const draw = () => { const dpr = Math.min(2, devicePixelRatio || 1), w = stage.clientWidth, h = stage.clientHeight; if (!w || !h) return;
      if (canvas.width !== Math.round(w * dpr) || canvas.height !== Math.round(h * dpr)) { canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr); }
      XC.paint(canvas, id, S, t, cam, dpr); };
    const loop = now => { raf = 0; if (!visible) return; if (now - last > 40) { t += last ? Math.min(0.1, (now - last) / 1000) : 0; last = now; if (sc.spin && !user) cam.yaw += 0.006; draw(); } raf = requestAnimationFrame(loop); };
    const moving = () => (sc.anim || sc.spin) && !reduce;
    sc.controls.forEach(c => {
      const wrap = document.createElement(c.type === 'range' ? 'label' : 'div'); wrap.className = 'ctl ' + c.type;
      const name = document.createElement('span'); name.textContent = c.label; wrap.appendChild(name);
      if (c.type === 'range') {
        const inp = document.createElement('input'), out = document.createElement('output');
        Object.assign(inp, { type: 'range', min: c.min, max: c.max, step: c.step }); inp.value = c.val; out.textContent = c.fmt(+c.val);
        inp.addEventListener('input', () => { S[c.key] = +inp.value; out.textContent = c.fmt(+inp.value); draw(); });
        wrap.append(inp, out);
      } else {
        const g = document.createElement('div'); g.className = 'seg'; g.setAttribute('role', 'group'); g.setAttribute('aria-label', c.label);
        c.opts.forEach(([val, text]) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = text; b.setAttribute('aria-pressed', String(val === c.val));
          b.addEventListener('click', () => { S[c.key] = val; g.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', String(x === b))); draw(); }); g.appendChild(b); });
        wrap.appendChild(g);
      }
      bar.appendChild(wrap);
    });
    const tools = document.createElement('div'); tools.className = 'tools';
    const btn = (text, fn) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = text; b.addEventListener('click', fn); tools.appendChild(b); return b; };
    if (!sc.flat) {
    btn('Zoom out', () => { cam.zoom = Math.max(0.5, cam.zoom / 1.2); draw(); });
    btn('Zoom in', () => { cam.zoom = Math.min(3, cam.zoom * 1.2); draw(); });
    btn('Reset view', () => { cam = Object.assign({}, sc.cam); user = false; draw(); });
    }
    const full = btn('Full screen', () => { const on = fig.classList.toggle('full'); document.documentElement.classList.toggle('lb-lock', on); full.textContent = on ? 'Close' : 'Full screen'; draw(); });
    fig.addEventListener('keydown', e => { if (e.key === 'Escape' && fig.classList.contains('full')) full.click(); });
    bar.appendChild(tools);
    let drag = null;
    const turn = (dx, dy) => { user = true; cam.yaw += dx; cam.pitch = Math.max(0.05, Math.min(1.45, cam.pitch + dy)); draw(); };
    if (!sc.flat) {
    canvas.addEventListener('pointerdown', e => { drag = [e.clientX, e.clientY]; canvas.setPointerCapture(e.pointerId); });
    canvas.addEventListener('pointermove', e => { if (!drag) return; turn((e.clientX - drag[0]) * 0.008, (e.clientY - drag[1]) * 0.006); drag = [e.clientX, e.clientY]; });
    ['pointerup', 'pointercancel'].forEach(n => canvas.addEventListener(n, () => { drag = null; }));
    canvas.addEventListener('keydown', e => { const d = { ArrowLeft: [-0.12, 0], ArrowRight: [0.12, 0], ArrowUp: [0, -0.08], ArrowDown: [0, 0.08] }[e.key]; if (d) { e.preventDefault(); turn(d[0], d[1]); } });
    }
    fig.classList.add('live');
    new IntersectionObserver(es => { visible = es[0].isIntersecting; if (visible) { last = 0; document.fonts.ready.then(draw); draw(); if (moving() && !raf) raf = requestAnimationFrame(loop); } }, { rootMargin: '100px' }).observe(stage);
    new ResizeObserver(() => visible && draw()).observe(stage);
  });

  /* tabs: idea, mathematics, code */
  document.querySelectorAll('.tabs').forEach(box => {
    const tabs = [...box.querySelectorAll('[role=tab]')], panes = [...box.querySelectorAll('[role=tabpanel]')];
    const pick = i => tabs.forEach((t, k) => { t.setAttribute('aria-selected', String(k === i)); t.tabIndex = k === i ? 0 : -1; panes[k].hidden = k !== i; });
    tabs.forEach((t, i) => { t.addEventListener('click', () => pick(i)); t.addEventListener('keydown', e => { const d = e.key === 'ArrowRight' ? 1 : e.key === 'ArrowLeft' ? -1 : 0; if (d) { const j = (i + d + tabs.length) % tabs.length; pick(j); tabs[j].focus(); } }); });
    pick(0);
    addEventListener('beforeprint', () => panes.forEach(p => { p.hidden = false; }));
    addEventListener('afterprint', () => pick(Math.max(0, tabs.findIndex(t => t.getAttribute('aria-selected') === 'true'))));
  });

  /* twelve-step rail */
  const rail = document.querySelector('.rail'), steps = [...document.querySelectorAll('section.step')];
  if (rail && steps.length) {
    const links = [...rail.querySelectorAll('a')];
    let tick = false;
    const update = () => { tick = false; const mid = innerHeight * 0.4; let cur = -1; steps.forEach((s, i) => { if (s.getBoundingClientRect().top < mid) cur = i; });
      const end = steps[steps.length - 1].getBoundingClientRect().bottom < mid;
      rail.classList.toggle('on', cur >= 0 && !end);
      links.forEach((a, i) => { a.classList.toggle('done', i < cur); if (i === cur) { a.setAttribute('aria-current', 'step'); } else a.removeAttribute('aria-current'); }); };
    addEventListener('scroll', () => { if (!tick) { tick = true; requestAnimationFrame(update); } }, { passive: true }); update();
  }
})();
