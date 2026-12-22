/* xCoreng Design System helpers. No dependencies. Exposes window.xc. */
(() => {
    'use strict';
    const reduced = matchMedia('(prefers-reduced-motion: reduce)');

    /* Resolve a color token to rgb(). getPropertyValue() would return raw light-dark(). */
    const color = (name, scope = document.body) => {
        const el = document.createElement('i');
        el.style.cssText = `display:none;color:var(${name})`;
        scope.appendChild(el);
        const value = getComputedStyle(el).color;
        el.remove();
        return value;
    };

    /* Size a canvas for the screen density (capped at 2x). Returns [context, width, height]. */
    const fit = (canvas) => {
        const dpr = Math.min(devicePixelRatio || 1, 2);
        const w = canvas.clientWidth, h = canvas.clientHeight;
        canvas.width = Math.max(1, Math.round(w * dpr));
        canvas.height = Math.max(1, Math.round(h * dpr));
        const ctx = canvas.getContext('2d');
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
        return [ctx, w, h];
    };

    /* Run draw(time) only while the element is on screen; one still frame with reduced motion. */
    const animate = (el, draw) => {
        if (reduced.matches) { draw(0); return; }
        let id = 0;
        const loop = (t) => { draw(t); id = requestAnimationFrame(loop); };
        new IntersectionObserver(([e]) => {
            cancelAnimationFrame(id);
            if (e.isIntersecting) id = requestAnimationFrame(loop);
        }).observe(el);
    };

    /* Slight tilt and sheen on a glass terminal, mouse only. */
    const tilt = (el) => {
        if (reduced.matches || !matchMedia('(hover: hover) and (pointer: fine)').matches) return;
        const set = (k, v) => el.style.setProperty(k, v);
        el.addEventListener('pointermove', (e) => {
            const r = el.getBoundingClientRect();
            const x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
            set('--ry', `${(x - .5) * 4}deg`); set('--rx', `${(.5 - y) * 3}deg`);
            set('--mx', `${x * 100}%`); set('--my', `${y * 100}%`);
        });
        el.addEventListener('pointerleave', () => { set('--rx', '0deg'); set('--ry', '0deg'); });
    };

    /* theme: 'dark', 'light' or null (follow the system). Fires "xc:theme" so canvases can redraw. */
    const theme = (value) => {
        if (value) document.documentElement.dataset.theme = value;
        else delete document.documentElement.dataset.theme;
        document.dispatchEvent(new CustomEvent('xc:theme', { detail: value }));
    };

    window.xc = { color, fit, animate, tilt, theme };
    const init = () => document.querySelectorAll('.xc-term').forEach(tilt);
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
