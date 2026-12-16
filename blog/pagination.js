// xCoreng article list pagination (progressive enhancement).
// Without JavaScript every article stays listed. With it, the list shows data-page-size items
// per page, keeps the page in the URL (?page=N) and supports back/forward navigation.
(() => {
    const list = document.querySelector('ul.article-list[data-page-size]');
    const mount = document.getElementById('article-pager');
    if (!list || !mount) return;

    const items = [...list.children].filter((el) => el.tagName === 'LI');
    const size = Math.max(1, parseInt(list.dataset.pageSize, 10) || 6);
    const pages = Math.max(1, Math.ceil(items.length / size));
    const heading = document.querySelector('.blog-title');
    const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;

    const status = document.createElement('p');
    status.className = 'xc-pager-status';
    status.setAttribute('aria-live', 'polite');
    const nav = document.createElement('nav');
    nav.className = 'xc-pager';
    nav.setAttribute('aria-label', 'Article pages');
    mount.classList.add('xc-pager-wrap');
    mount.append(status, nav);
    if (heading && !heading.hasAttribute('tabindex')) heading.setAttribute('tabindex', '-1');

    const clamp = (n) => Math.min(pages, Math.max(1, n));
    const fromUrl = () => clamp(parseInt(new URLSearchParams(location.search).get('page'), 10) || 1);
    const urlFor = (n) => {
        const u = new URL(location.href);
        if (n === 1) u.searchParams.delete('page'); else u.searchParams.set('page', String(n));
        return u.pathname + u.search + u.hash;
    };

    // Page numbers to show: first, last, current and its neighbours; gaps become an ellipsis.
    // On narrow screens only first, current and last stay, so the pager fits one row.
    const narrow = matchMedia('(max-width: 480px)');
    const visiblePages = (cur) => {
        const keep = new Set([1, pages, cur]);
        if (!narrow.matches) {
            [cur - 1, cur + 1].forEach((n) => keep.add(n));
            if (cur <= 3) [2, 3, 4].forEach((n) => keep.add(n));
            if (cur >= pages - 2) [pages - 3, pages - 2, pages - 1].forEach((n) => keep.add(n));
        }
        const nums = [...keep].filter((n) => n >= 1 && n <= pages).sort((a, b) => a - b);
        const out = [];
        nums.forEach((n, i) => {
            const gap = i ? n - nums[i - 1] : 0;
            if (gap === 2) out.push(n - 1); // a single hidden page is shown instead of an ellipsis
            else if (gap > 2) out.push(null);
            out.push(n);
        });
        return out;
    };

    const el = (tag, attrs, html) => {
        const e = document.createElement(tag);
        Object.entries(attrs || {}).forEach(([k, v]) => e.setAttribute(k, v));
        if (html != null) e.innerHTML = html;
        return e;
    };
    const arrow = (dir) => `<svg aria-hidden="true" viewBox="0 0 16 16" width="16" height="16"><path d="${dir < 0 ? 'M10 3 5 8l5 5' : 'M6 3l5 5-5 5'}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>`;

    const control = (label, target, enabled, dir) => {
        const text = `<span class="xc-pager-label">${label}</span>`;
        const inner = dir < 0 ? `${arrow(-1)}${text}` : `${text}${arrow(1)}`;
        if (!enabled) return el('span', { 'aria-disabled': 'true', 'class': 'xc-pager-step' }, inner);
        return el('a', { href: urlFor(target), 'data-page': String(target), rel: dir < 0 ? 'prev' : 'next', 'class': 'xc-pager-step', 'aria-label': `${label} page` }, inner);
    };

    let current = 1;
    const render = (n) => {
        current = n;
        const start = (n - 1) * size;
        items.forEach((li, i) => { li.hidden = i < start || i >= start + size; });
        const shownTo = Math.min(items.length, start + size);
        // One page only: no pager, the list speaks for itself.
        mount.hidden = pages <= 1;
        status.textContent = shownTo - start === 1
            ? `Article ${start + 1} of ${items.length}`
            : `Articles ${start + 1} to ${shownTo} of ${items.length}`;

        const ul = el('ul');
        const add = (node) => { const li = el('li'); li.append(node); ul.append(li); };
        add(control('Previous', n - 1, n > 1, -1));
        visiblePages(n).forEach((p) => {
            if (p === null) { add(el('span', { class: 'xc-gap', 'aria-hidden': 'true' }, '…')); return; }
            const a = el('a', { href: urlFor(p), 'data-page': String(p), 'aria-label': `Page ${p}` }, String(p));
            if (p === n) a.setAttribute('aria-current', 'page');
            add(a);
        });
        add(control('Next', n + 1, n < pages, 1));
        nav.replaceChildren(ul);
    };

    const go = (n, push) => {
        n = clamp(n);
        if (n === current && push) return;
        render(n);
        if (push) history.pushState({ page: n }, '', urlFor(n));
        if (heading) {
            heading.focus({ preventScroll: true });
            heading.scrollIntoView({ behavior: reduce ? 'auto' : 'smooth', block: 'start' });
        }
    };

    nav.addEventListener('click', (e) => {
        const a = e.target.closest('a[data-page]');
        if (!a || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) return;
        e.preventDefault();
        go(parseInt(a.dataset.page, 10), true);
    });
    addEventListener('popstate', () => { const n = fromUrl(); if (n !== current) go(n, false); });

    narrow.addEventListener('change', () => render(current));

    const initial = fromUrl();
    render(initial);
    // Normalise an out-of-range or page=1 URL without adding a history entry.
    if (urlFor(initial) !== location.pathname + location.search + location.hash) {
        history.replaceState({ page: initial }, '', urlFor(initial));
    }
})();
