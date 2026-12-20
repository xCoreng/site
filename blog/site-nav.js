// xCoreng site bar: reading progress line under the sticky bar (progressive enhancement).
(() => {
    const bar = document.querySelector('.xc-progress');
    if (!bar) return;
    const root = document.documentElement;
    let queued = false;
    const update = () => {
        queued = false;
        const max = root.scrollHeight - root.clientHeight;
        const ratio = max > 0 ? Math.min(1, Math.max(0, root.scrollTop / max)) : 0;
        bar.style.setProperty('--xc-read', ratio.toFixed(4));
    };
    const onScroll = () => { if (!queued) { queued = true; requestAnimationFrame(update); } };
    addEventListener('scroll', onScroll, { passive: true });
    addEventListener('resize', onScroll, { passive: true });
    update();
})();

// Click-to-zoom for article figures and the cover: the first click shows the image at full
// size over a dark backdrop, the second click (or Esc) returns to the page.
// Author photo, logo and any image inside a link are left alone.
(() => {
    const MIN_WIDTH = 400;
    const zoomable = (img) => {
        if (img.closest('a, .xc-sitebar, .xc-zoom')) return false;
        const w = Number(img.getAttribute('width')) || img.naturalWidth || 0;
        return w === 0 || w >= MIN_WIDTH;
    };
    const imgs = [...document.querySelectorAll('article img, header img, main img, figure img')]
        .filter(zoomable);
    if (!imgs.length) return;

    let overlay = null;
    let opener = null;

    const close = () => {
        if (!overlay) return;
        overlay.remove();
        overlay = null;
        document.documentElement.classList.remove('xc-zoom-open');
        if (opener) opener.focus({ preventScroll: true });
        opener = null;
    };

    // The enlarged image is twice its on-page width (at least the screen width, at most its
    // real resolution). It opens centred on the point that was clicked; on a mouse the view
    // follows the pointer, on touch it scrolls with the finger.
    const open = (img, ev) => {
        opener = img;
        const r = img.getBoundingClientRect();
        const fx = ev && ev.clientX ? (ev.clientX - r.left) / r.width : 0.5;
        const fy = ev && ev.clientY ? (ev.clientY - r.top) / r.height : 0.5;
        const natural = img.naturalWidth || Number(img.getAttribute('width')) || r.width * 2;
        const width = Math.round(Math.min(natural, Math.max(innerWidth, r.width * 2)));

        overlay = document.createElement('div');
        overlay.className = 'xc-zoom';
        overlay.setAttribute('role', 'dialog');
        overlay.setAttribute('aria-modal', 'true');
        overlay.setAttribute('aria-label', 'Enlarged image. Click or press Escape to close.');
        overlay.tabIndex = -1;
        const big = document.createElement('img');
        big.src = img.currentSrc || img.src;
        big.alt = img.alt;
        big.style.width = width + 'px';
        overlay.appendChild(big);
        document.body.appendChild(overlay);
        document.documentElement.classList.add('xc-zoom-open');

        const pan = (x, y) => {
            overlay.scrollLeft = (overlay.scrollWidth - overlay.clientWidth) * x;
            overlay.scrollTop = (overlay.scrollHeight - overlay.clientHeight) * y;
        };
        pan(fx, fy);
        if (matchMedia('(hover: hover) and (pointer: fine)').matches) {
            overlay.addEventListener('mousemove', (e) => pan(e.clientX / innerWidth, e.clientY / innerHeight));
        }
        overlay.addEventListener('click', close);
        overlay.focus({ preventScroll: true });
    };

    imgs.forEach((img) => {
        img.classList.add('xc-zoomable');
        img.tabIndex = 0;
        img.setAttribute('role', 'button');
        img.setAttribute('aria-label', 'Enlarge image' + (img.alt ? ': ' + img.alt.slice(0, 120) : ''));
        img.addEventListener('click', (e) => open(img, e));
        img.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(img); }
        });
    });

    addEventListener('keydown', (e) => {
        if (overlay && (e.key === 'Escape' || e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); close(); }
    });
})();
