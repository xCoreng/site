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
