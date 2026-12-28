// xCoreng article library: search, filters, topic groups and quick links
// (progressive enhancement). Without JavaScript every article stays listed.
// Each <li> in ul.article-list carries data-topic, data-tech ("A|B") and data-code (yes|no).
(() => {
    const list = document.querySelector('ul.article-list');
    const controls = document.getElementById('library-controls');
    const view = document.getElementById('library-view');
    if (!list || !controls || !view) return;

    const PER_GROUP = 3;
    const LATEST = 6; // cards in the newest-first section above the topic groups
    const STEP = 12;
    // "Popular" quick links: each one is a search query. The seven with the most articles show.
    // Candidates are these subjects plus every technology in data-tech.
    const QUICK = 7;
    const SUBJECTS = [['Machine learning', 'machine learning'], ['AI agents', 'agent'], ['Payments', 'payment']];
    const NOT_A_SUBJECT = ['Docker']; // how the labs run, not what an article is about
    const TIMES = { short: ['Under 45 min', (m) => m < 45], medium: ['45 to 60 min', (m) => m >= 45 && m <= 60], long: ['Over 60 min', (m) => m > 60] };

    const el = (tag, attrs = {}, ...kids) => {
        const e = document.createElement(tag);
        Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v));
        e.append(...kids);
        return e;
    };
    const fold = (s) => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

    const articles = [...list.children].map((li, order) => {
        const tech = li.dataset.tech ? li.dataset.tech.split('|') : [];
        const meta = li.querySelector('.article-meta');
        const topic = li.dataset.topic || 'Other';
        const body = li.querySelector('.article-body');
        const tags = el('p', { class: 'card-tags' }, ...tech.slice(0, 4).map((t) => el('span', {}, t)));
        if (li.dataset.code === 'yes') tags.append(el('span', { class: 'card-code' }, 'Code / lab'));
        meta.before(el('p', { class: 'card-topic' }, topic));
        body.append(tags);
        const h2 = body.querySelector('h2').textContent;
        return {
            li, order, topic, tech,
            series: li.dataset.series || '',
            code: li.dataset.code === 'yes',
            minutes: parseInt((meta.textContent.match(/(\d+) min/) || [])[1], 10) || 0,
            slug: li.querySelector('a').getAttribute('href').split('/').filter(Boolean).pop(),
            text: fold(`${h2} ${body.querySelector('h2 + p').textContent} ${topic} ${tech.join(' ')}`),
        };
    });

    const count = (fn) => articles.filter(fn).length;
    const topics = [...new Set(articles.map((a) => a.topic))].sort((a, b) => count((x) => x.topic === b) - count((x) => x.topic === a));
    const techs = [...new Set(articles.flatMap((a) => a.tech))].sort((a, b) => a.localeCompare(b));

    const defaults = { q: '', topic: '', tech: '', time: '', code: '', series: '', sort: 'new', view: 'topics' };
    // Every word of a query must start a word of the article ("rust" does not match "trust").
    const wordStarts = (query) => fold(query).split(/\s+/).filter(Boolean)
        .map((t) => new RegExp(`(^|[^a-z0-9])${t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}`));
    const hits = (a, query) => wordStarts(query).every((re) => re.test(a.text));
    const quick = [...SUBJECTS, ...techs.filter((t) => t.length > 1 && !NOT_A_SUBJECT.includes(t)).map((t) => [t, fold(t)])]
        .map(([label, q]) => ({ label, q, n: count((a) => hits(a, q)) }))
        .filter((l) => l.n)
        .sort((a, b) => b.n - a.n || a.label.localeCompare(b.label))
        .slice(0, QUICK);

    const fromUrl = () => {
        const p = new URLSearchParams(location.search);
        const s = {};
        Object.keys(defaults).forEach((k) => { s[k] = p.get(k) || defaults[k]; });
        if (!TIMES[s.time]) s.time = '';
        // Links shared before the topics were renamed.
        s.topic = { 'LLMs and machine learning': 'Artificial intelligence', 'Data and graphs': 'Technology', 'Systems and hardware': 'Technology', 'Payments and trading': 'Financial markets' }[s.topic] || s.topic;
        return s;
    };
    let state = fromUrl();
    let limit = STEP;

    // ---------- Controls ----------
    const search = el('input', { type: 'search', id: 'lib-q', placeholder: 'Search articles, e.g. Kafka, KV cache, PIX', autocomplete: 'off', 'aria-label': 'Search articles' });
    const select = (label, options) => el('select', { 'aria-label': label }, ...options.map(([v, t]) => el('option', { value: v }, t)));
    const tech = select('Technology', [['', 'All technologies'], ...techs.map((t) => [t, `${t} (${count((a) => a.tech.includes(t))})`])]);
    const time = select('Reading time', [['', 'Any length'], ...Object.entries(TIMES).map(([k, [t, f]]) => [k, `${t} (${count((a) => f(a.minutes))})`])]);
    const sort = select('Sort by', [['new', 'Newest first'], ['short', 'Shortest first'], ['long', 'Longest first']]);
    const codeBox = el('input', { type: 'checkbox' });
    const code = el('label', { class: 'lib-switch' }, codeBox, el('span', {}, 'Code or lab'));
    const toggle = el('button', { type: 'button', class: 'lib-filters-btn', 'aria-expanded': 'false' }, 'Filters');
    const panel = el('div', { class: 'lib-selects' }, tech, time, sort, code);
    const chips = el('div', { class: 'lib-chips', role: 'group', 'aria-label': 'Topic' },
        ...['', ...topics].map((t) => el('button', { type: 'button', 'data-topic': t }, el('span', {}, t || 'All'), el('b', {}))));
    const bar = el('div', { class: 'lib-bar' }, el('div', { class: 'lib-row' }, search, toggle, panel), chips);
    const links = el('div', { class: 'lib-quick', role: 'group', 'aria-label': 'Popular searches' },
        el('span', { class: 'lib-label', 'aria-hidden': 'true' }, 'Popular'),
        ...quick.map((l) => el('button', { type: 'button', 'data-q': l.q }, l.label, el('b', {}, String(l.n)))));
    const status = el('p', { class: 'lib-status', 'aria-live': 'polite' });
    const clear = el('button', { type: 'button', class: 'lib-link' }, 'Clear all');
    const views = el('div', { class: 'lib-views', role: 'group', 'aria-label': 'Grouping' },
        el('button', { type: 'button', 'data-view': 'topics' }, 'By topic'),
        el('button', { type: 'button', 'data-view': 'all' }, 'All, newest'));
    controls.append(links, bar, el('div', { class: 'lib-head' }, status, clear, views));
    list.hidden = true;

    // ---------- Rendering ----------
    const filtered = () => Boolean(state.q || state.topic || state.tech || state.time || state.code || state.series);
    const matches = (a, skip) => {
        return hits(a, state.q)
            && (skip === 'topic' || !state.topic || a.topic === state.topic)
            && (!state.tech || a.tech.includes(state.tech))
            && (!state.time || TIMES[state.time][1](a.minutes))
            && (!state.code || a.code)
            && (!state.series || a.series === state.series);
    };
    const card = (a) => a.li.cloneNode(true);
    const grid = (items, attrs = {}) => el('ul', { class: 'lib-grid', ...attrs }, ...items.map(card));
    const plural = (n) => `${n} article${n === 1 ? '' : 's'}`;

    const render = () => {
        if (search.value !== state.q) search.value = state.q;
        tech.value = state.tech;
        time.value = state.time;
        sort.value = state.sort;
        codeBox.checked = Boolean(state.code);
        chips.querySelectorAll('button').forEach((b) => {
            const t = b.dataset.topic;
            b.setAttribute('aria-pressed', String(state.topic === t));
            b.querySelector('b').textContent = count((a) => matches(a, 'topic') && (!t || a.topic === t));
        });
        links.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(state.q === b.dataset.q)));
        const active = [state.tech, state.time, state.code].filter(Boolean).length + (state.sort !== 'new' ? 1 : 0);
        toggle.textContent = active ? `Filters (${active})` : 'Filters';

        view.replaceChildren();
        const grouped = !filtered() && state.sort === 'new' && state.view === 'topics';
        views.hidden = filtered() || state.sort !== 'new';
        views.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.view === state.view)));
        clear.hidden = !(filtered() || state.sort !== 'new');

        const result = articles.filter((a) => matches(a));
        if (state.sort === 'short') result.sort((a, b) => a.minutes - b.minutes);
        else if (state.sort === 'long') result.sort((a, b) => b.minutes - a.minutes);
        status.textContent = plural(result.length) + (state.series ? ` in the ${state.series} series` : '');

        if (grouped) {
            const newest = articles[0];
            const feature = card(newest);
            const img = feature.querySelector('img');
            img.src = img.getAttribute('src').replace('thumb.jpg', 'cover.jpg');
            img.loading = 'eager';
            feature.querySelector('.card-topic').prepend('Latest · ');
            view.append(el('ul', { class: 'lib-feature' }, feature));
            // The list is kept newest first, so these follow the featured article by date.
            const latest = articles.slice(1, 1 + LATEST);
            const shown = new Set([newest, ...latest]);
            const group = (title, total, items, more) => {
                const head = el('div', { class: 'lib-group-head' }, el('h2', {}, title), el('span', {}, plural(total)));
                if (more) head.append(el('button', { type: 'button', class: 'lib-link', ...more }, `See all ${total}`));
                view.append(el('section', { class: 'lib-group' }, head, grid(items)));
            };
            group('Latest articles', result.length, latest, { 'data-newest': '' });
            topics.forEach((t) => {
                const all = result.filter((a) => a.topic === t);
                const items = all.filter((a) => !shown.has(a)).slice(0, PER_GROUP);
                if (items.length) group(t, all.length, items, all.length > items.length && { 'data-see': t });
            });
        } else if (!result.length) {
            view.append(el('p', { class: 'lib-empty' }, 'No article matches these filters. Remove one, or clear all.'));
        } else {
            view.append(grid(result.slice(0, limit)));
            if (result.length > limit) view.append(el('button', { type: 'button', class: 'xc-btn xc-btn-ghost lib-more' }, `Show more (${result.length - limit} left)`));
        }
    };

    const update = (patch, push = true) => {
        state = { ...state, ...patch };
        limit = STEP;
        const url = new URL(location.href);
        url.searchParams.delete('page'); // links from the old paginated list
        Object.entries(state).forEach(([k, v]) => {
            if (v === defaults[k]) url.searchParams.delete(k); else url.searchParams.set(k, v);
        });
        history[push ? 'pushState' : 'replaceState'](null, '', url);
        render();
    };
    const reset = { q: '', topic: '', tech: '', time: '', code: '', series: '', sort: 'new' };

    search.addEventListener('input', () => update({ q: search.value }, false));
    tech.addEventListener('change', () => update({ tech: tech.value }));
    time.addEventListener('change', () => update({ time: time.value }));
    sort.addEventListener('change', () => update({ sort: sort.value }));
    codeBox.addEventListener('change', () => update({ code: codeBox.checked ? '1' : '' }));
    toggle.addEventListener('click', () => toggle.setAttribute('aria-expanded', String(bar.classList.toggle('open'))));
    chips.addEventListener('click', (e) => {
        const b = e.target.closest('button');
        if (b) update({ topic: b.dataset.topic });
    });
    links.addEventListener('click', (e) => {
        const b = e.target.closest('button');
        if (b) update({ ...reset, q: state.q === b.dataset.q ? '' : b.dataset.q });
    });
    views.addEventListener('click', (e) => {
        const b = e.target.closest('button');
        if (b) update({ view: b.dataset.view });
    });
    clear.addEventListener('click', () => { update(reset); search.focus(); });
    view.addEventListener('click', (e) => {
        const see = e.target.closest('[data-see]');
        if (see) { update({ topic: see.dataset.see }); scrollTo(0, 0); }
        if (e.target.closest('[data-newest]')) { update({ view: 'all' }); scrollTo(0, 0); }
        if (e.target.closest('.lib-more')) {
            const first = limit;
            limit += STEP;
            render();
            view.querySelectorAll('.lib-grid a')[first]?.focus();
        }
    });
    addEventListener('keydown', (e) => {
        if (e.key === '/' && !e.target.closest('input, select, textarea')) { e.preventDefault(); search.focus(); }
    });
    addEventListener('popstate', () => { state = fromUrl(); limit = STEP; render(); });

    update({}, false);
})();
