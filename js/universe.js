/* Universe background: nebulae, galaxy band, three drifting star layers, constellations
   and an occasional shooting star, on a fixed canvas behind the page.
   With reduced motion it is drawn once and stays still. */
(() => {
    const cv = document.getElementById('universe');
    const g = cv && cv.getContext('2d');
    if (!g) return;

    const still = matchMedia('(prefers-reduced-motion: reduce)');
    const FRAME = 1000 / 30;
    let W, H, s, base, layers, twinkles, shot, nextShot = 4000, raf = 0, last = 0;

    /* fixed seed, so the sky is the same on every visit */
    let seed;
    const R = () => (seed = (seed * 16807) % 2147483647) / 2147483647;

    const sheet = () => { const c = document.createElement('canvas'); c.width = W; c.height = H; return [c, c.getContext('2d')]; };
    const glow = (x, px, py, r, color) => {
        const gr = x.createRadialGradient(px, py, 0, px, py, r);
        gr.addColorStop(0, color); gr.addColorStop(1, 'rgba(0,0,0,0)');
        x.fillStyle = gr; x.fillRect(px - r, py - r, r * 2, r * 2);
    };

    const build = () => {
        s = Math.min(devicePixelRatio || 1, 2);
        W = cv.width = Math.max(1, Math.round(cv.clientWidth * s));
        H = cv.height = Math.max(1, Math.round(cv.clientHeight * s));
        seed = 7;
        const area = Math.min(1.4, (W * H) / (s * s) / (1440 * 900));

        const [b, bx] = sheet();
        bx.fillStyle = '#040817'; bx.fillRect(0, 0, W, H);
        glow(bx, W * .82, H * .18, W * .45, 'rgba(79,216,255,.15)');
        glow(bx, W * .12, H * .85, W * .5, 'rgba(110,90,255,.16)');
        glow(bx, W * .55, H * .55, W * .3, 'rgba(141,182,242,.07)');
        for (let i = 0; i < 2600 * area; i++) { /* galaxy band */
            const t = R(), px = t * W, py = H * (.95 - .85 * t) + (R() + R() + R() - 1.5) * H * .13;
            bx.fillStyle = `rgba(190,210,255,${R() * .32})`;
            bx.fillRect(px, py, s * R() * 1.3, s * R() * 1.3);
        }
        base = b;

        /* far to near: star count, radius, drift (px/s), scroll parallax */
        layers = [[420, .8, 1.2, .02], [200, 1.2, 2.6, .05], [80, 1.7, 4.5, .1]].map(([n, rad, speed, depth], k) => {
            const [c, x] = sheet();
            for (let i = 0; i < n * area; i++) {
                x.fillStyle = R() < .15 ? '#4FD8FF' : '#E4ECFF';
                x.globalAlpha = .25 + R() * .7;
                x.beginPath(); x.arc(R() * W, R() * H, (R() ** 3 * rad + .3) * s, 0, 7); x.fill();
            }
            x.globalAlpha = 1;
            if (k === 1) { /* constellations */
                const pts = Array.from({ length: Math.round(46 * area) + 8 }, () => [R() * W, R() * H]);
                x.lineWidth = s * .6;
                pts.forEach((a, i) => pts.slice(i + 1).forEach(p => {
                    const d = Math.hypot(a[0] - p[0], a[1] - p[1]);
                    if (d >= 170 * s) return;
                    x.strokeStyle = `rgba(79,216,255,${.26 * (1 - d / (170 * s))})`;
                    x.beginPath(); x.moveTo(...a); x.lineTo(...p); x.stroke();
                }));
            }
            return { c, speed, depth };
        });

        twinkles = Array.from({ length: Math.round(14 * area) + 4 }, () => ({ x: R() * W, y: R() * H, p: R() * 7, f: .6 + R() }));
    };

    const draw = t => {
        g.drawImage(base, 0, 0);
        const moving = !still.matches;
        for (const l of layers) { /* each sheet is drawn four times so it wraps */
            const ox = moving ? Math.round((t / 1000 * l.speed * s) % W) : 0;
            const oy = moving ? Math.round((scrollY * l.depth * s) % H) : 0;
            for (const x of [-ox, W - ox]) for (const y of [-oy, H - oy]) g.drawImage(l.c, x, y);
        }
        for (const w of twinkles) glow(g, w.x, w.y, 9 * s, `rgba(160,220,255,${moving ? .4 + .35 * Math.sin(t / 1000 * w.f + w.p) : .65})`);

        if (!moving) return;
        if (!shot && t > nextShot) shot = { x: W * (.15 + Math.random() * .6), y: H * (.05 + Math.random() * .35), t };
        if (!shot) return;
        const k = (t - shot.t) / 900;
        if (k >= 1) { shot = null; nextShot = t + 6000 + Math.random() * 8000; return; }
        const hx = shot.x + k * 320 * s, hy = shot.y + k * 150 * s;
        const gr = g.createLinearGradient(hx - 130 * s, hy - 61 * s, hx, hy);
        gr.addColorStop(0, 'rgba(79,216,255,0)'); gr.addColorStop(1, `rgba(228,236,255,${Math.sin(Math.PI * k)})`);
        g.strokeStyle = gr; g.lineWidth = 1.6 * s;
        g.beginPath(); g.moveTo(hx - 130 * s, hy - 61 * s); g.lineTo(hx, hy); g.stroke();
    };

    const loop = t => {
        raf = requestAnimationFrame(loop);
        if (t - last < FRAME - 2) return;
        last = t;
        draw(t);
    };
    const start = () => {
        cancelAnimationFrame(raf);
        if (still.matches) draw(0); else raf = requestAnimationFrame(loop);
    };

    let timer;
    addEventListener('resize', () => {
        clearTimeout(timer);
        timer = setTimeout(() => {
            const k = Math.min(devicePixelRatio || 1, 2);
            if (Math.round(cv.clientWidth * k) === W && Math.round(cv.clientHeight * k) === H) return;
            build(); start();
        }, 150);
    });
    still.addEventListener('change', start);

    build(); draw(0); start();
})();
