// xCoreng article library: search, filters, topic groups and reading paths
// (progressive enhancement). Without JavaScript every article stays listed.
// Each <li> in ul.article-list carries data-topic, data-tech ("A|B") and data-code (yes|no).
(() => {
    const list = document.querySelector('ul.article-list');
    const controls = document.getElementById('library-controls');
    const view = document.getElementById('library-view');
    if (!list || !controls || !view) return;

    const PER_GROUP = 3;
    const STEP = 12;
    const PATHS = [
        { id: 'agents', name: 'Build AI agents', slugs: ['rag-explained', 'ai-agent-protocols', 'ai-harness', 'ai-agent-design-patterns'] },
        { id: 'llm', name: 'Inside an LLM', slugs: ['math-for-machine-learning', 'mathematics-of-transformers', 'how-llms-run-locally', 'kv-cache-paged-attention'] },
        { id: 'graphs', name: 'Graphs with Neo4j', slugs: ['neo4j-in-practice', 'cypher-in-depth', 'neo4j-recommendations-fraud-graph-algorithms', 'neo4j-certification'] },
    ];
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
            code: li.dataset.code === 'yes',
            minutes: parseInt((meta.textContent.match(/(\d+) min/) || [])[1], 10) || 0,
            slug: li.querySelector('a').getAttribute('href').split('/').filter(Boolean).pop(),
            text: fold(`${h2} ${body.querySelector('h2 + p').textContent} ${topic} ${tech.join(' ')}`),
        };
    });

    const count = (fn) => articles.filter(fn).length;
    const topics = [...new Set(articles.map((a) => a.topic))].sort((a, b) => count((x) => x.topic === b) - count((x) => x.topic === a));
    const techs = [...new Set(articles.flatMap((a) => a.tech))].sort((a, b) => a.localeCompare(b));

    const defaults = { q: '', topic: '', tech: '', time: '', code: '', sort: 'new', view: 'topics', path: '' };
    const fromUrl = () => {
        const p = new URLSearchParams(location.search);
        const s = {};
        Object.keys(defaults).forEach((k) => { s[k] = p.get(k) || defaults[k]; });
        if (!TIMES[s.time]) s.time = '';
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
    const paths = el('div', { class: 'lib-paths' }, el('span', { class: 'lib-label' }, 'Start here'),
        ...PATHS.map((p) => el('button', { type: 'button', 'data-path': p.id }, p.name)));
    const status = el('p', { class: 'lib-status', 'aria-live': 'polite' });
    const clear = el('button', { type: 'button', class: 'lib-link' }, 'Clear all');
    const views = el('div', { class: 'lib-views', role: 'group', 'aria-label': 'Grouping' },
        el('button', { type: 'button', 'data-view': 'topics' }, 'By topic'),
        el('button', { type: 'button', 'data-view': 'all' }, 'All, newest'));
    controls.append(paths, bar, el('div', { class: 'lib-head' }, status, clear, views));
    list.hidden = true;

    // ---------- Rendering ----------
    const filtered = () => Boolean(state.q || state.topic || state.tech || state.time || state.code);
    const matches = (a, skip) => {
        const terms = fold(state.q).split(/\s+/).filter(Boolean);
        return terms.every((t) => a.text.includes(t))
            && (skip === 'topic' || !state.topic || a.topic === state.topic)
            && (!state.tech || a.tech.includes(state.tech))
            && (!state.time || TIMES[state.time][1](a.minutes))
            && (!state.code || a.code);
    };
    const card = (a) => a.li.cloneNode(true);
    const grid = (items, attrs = {}) => el('ul', { class: 'lib-grid', ...attrs }, ...items.map(card));
    const plural = (n) => `${n} article${n === 1 ? '' : 's'}`;

    const render = () => {
        const path = PATHS.find((p) => p.id === state.path);
        if (search.value !== state.q) search.value = state.q;
        tech.value = state.tech;
        time.value = state.time;
        sort.value = state.sort;
        codeBox.checked = Boolean(state.code);
        chips.querySelectorAll('button').forEach((b) => {
            const t = b.dataset.topic;
            b.setAttribute('aria-pressed', String(!path && state.topic === t));
            b.querySelector('b').textContent = count((a) => matches(a, 'topic') && (!t || a.topic === t));
        });
        paths.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(state.path === b.dataset.path)));
        const active = [state.tech, state.time, state.code].filter(Boolean).length + (state.sort !== 'new' ? 1 : 0);
        toggle.textContent = active ? `Filters (${active})` : 'Filters';

        view.replaceChildren();
        const grouped = !path && !filtered() && state.sort === 'new' && state.view === 'topics';
        views.hidden = Boolean(path) || filtered() || state.sort !== 'new';
        views.querySelectorAll('button').forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.view === state.view)));
        clear.hidden = !(path || filtered() || state.sort !== 'new');

        if (path) {
            const items = path.slugs.map((s) => articles.find((a) => a.slug === s)).filter(Boolean);
            const minutes = items.reduce((n, a) => n + a.minutes, 0);
            status.textContent = `${path.name}: ${plural(items.length)} in reading order, about ${Math.round(minutes / 60)} hours`;
            view.append(grid(items, { 'data-numbered': '' }));
            return;
        }

        const result = articles.filter((a) => matches(a));
        if (state.sort === 'short') result.sort((a, b) => a.minutes - b.minutes);
        else if (state.sort === 'long') result.sort((a, b) => b.minutes - a.minutes);
        status.textContent = plural(result.length);

        if (grouped) {
            const newest = articles[0];
            const feature = card(newest);
            const img = feature.querySelector('img');
            img.src = img.getAttribute('src').replace('thumb.jpg', 'cover.jpg');
            img.loading = 'eager';
            feature.querySelector('.card-topic').prepend('Latest · ');
            view.append(el('ul', { class: 'lib-feature' }, feature));
            topics.forEach((t) => {
                const all = result.filter((a) => a.topic === t);
                const head = el('div', { class: 'lib-group-head' }, el('h2', {}, t), el('span', {}, plural(all.length)));
                if (all.length > PER_GROUP) head.append(el('button', { type: 'button', class: 'lib-link', 'data-see': t }, `See all ${all.length}`));
                view.append(el('section', { class: 'lib-group' }, head, grid(all.filter((a) => a !== newest).slice(0, PER_GROUP))));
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
    const reset = { q: '', topic: '', tech: '', time: '', code: '', sort: 'new', path: '' };

    search.addEventListener('input', () => update({ q: search.value, path: '' }, false));
    tech.addEventListener('change', () => update({ tech: tech.value, path: '' }));
    time.addEventListener('change', () => update({ time: time.value, path: '' }));
    sort.addEventListener('change', () => update({ sort: sort.value, path: '' }));
    codeBox.addEventListener('change', () => update({ code: codeBox.checked ? '1' : '', path: '' }));
    toggle.addEventListener('click', () => toggle.setAttribute('aria-expanded', String(bar.classList.toggle('open'))));
    chips.addEventListener('click', (e) => {
        const b = e.target.closest('button');
        if (b) update({ topic: b.dataset.topic, path: '' });
    });
    paths.addEventListener('click', (e) => {
        const b = e.target.closest('button');
        if (b) update({ ...reset, path: state.path === b.dataset.path ? '' : b.dataset.path });
    });
    views.addEventListener('click', (e) => {
        const b = e.target.closest('button');
        if (b) update({ view: b.dataset.view });
    });
    clear.addEventListener('click', () => { update(reset); search.focus(); });
    view.addEventListener('click', (e) => {
        const see = e.target.closest('[data-see]');
        if (see) { update({ topic: see.dataset.see }); scrollTo(0, 0); }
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
