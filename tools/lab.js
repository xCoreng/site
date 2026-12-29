// xCoreng Lab: everything the homepage and the articles show about the research library is
// derived from the cards in blog/articles/index.html. Used by build.js (production) and
// server.js (local preview). Counts, latest articles and "next to read" are never typed by hand.
'use strict';
const fs = require('fs');
const path = require('path');

const LIBRARY = path.join(__dirname, '..', 'blog', 'articles', 'index.html');

// Library topics, one per Lab card.
const TOPICS = ['AI agents', 'Artificial intelligence', 'Machine learning', 'Technology', 'Mathematics', 'Financial markets'];
// Names used before the Lab. Still accepted (with a warning) so that an older article branch
// does not stop the deploy; they are rewritten to the new names in the published pages.
const LEGACY_TOPICS = {
    'LLMs and machine learning': 'Artificial intelligence',
    'Data and graphs': 'Technology',
    'Systems and hardware': 'Technology',
    'Payments and trading': 'Financial markets'
};

// Each front: its library topic, a short opening question and the article whose cover it shows.
const FRONTS = [
    ['AI agents', 'Can you trust an agent with real work?', 'agent-model-harness'],
    ['Artificial intelligence', 'When does a model make things up?', 'twelve-kinds-of-rag'],
    ['Machine learning', 'Which network does your problem need?', 'choose-the-network-by-the-problem'],
    ['Technology', 'Where does a query spend its time?', 'clickhouse-deep-dive'],
    ['Mathematics', 'What does your table hide?', 'fourier-transform'],
    ['Financial markets', 'Does a trading rule survive testing?', 'momentum-trading']
];

const QUESTIONS = [
    ['Who decides when an AI agent’s work is done?', 'loop-engineering'],
    ['How do you govern AI agents in production?', 'agent-governance-observability-evals'],
    ['Is the afterglow of the Big Bang normal?', 'normal-distribution-cmb'],
    ['How long will a turbine blade that has not failed last?', 'weibull-distribution'],
    ['Where does the continuity equation show up in EUR/USD?', 'forex-continuity-equation'],
    ['Can a small language model learn the price of corn?', 'small-language-model-corn-cpp']
];

// Series name and the article whose cover it shows.
const SERIES = [
    ['Transforms', 'laplace-transform'],
    ['Distributions', 'beta-distribution-exoplanets']
];

const match = (s, re) => (s.match(re) || [])[1] || '';
const normalizeTopics = (html) => html.replace(/data-topic="([^"]*)"/g, (m, t) => (LEGACY_TOPICS[t] ? `data-topic="${LEGACY_TOPICS[t]}"` : m));

// Cards in list order (newest first). Text stays as written in the HTML, entities included.
function readLibrary(html = fs.readFileSync(LIBRARY, 'utf8')) {
    return (normalizeTopics(html).match(/<li data-topic[\s\S]*?<\/li>/g) || []).map((li) => {
        const href = match(li, /href="([^"]+)"/);
        return {
            href,
            slug: href.split('/').filter(Boolean).pop(),
            topic: match(li, /data-topic="([^"]*)"/),
            series: match(li, /data-series="([^"]*)"/),
            tech: match(li, /data-tech="([^"]*)"/).split('|').filter(Boolean),
            code: /data-code="yes"/.test(li),
            minutes: match(li, /(\d+) min read/),
            title: match(li, /<h2>([\s\S]*?)<\/h2>/).trim(),
            summary: match(li, /<\/h2>\s*<p>([\s\S]*?)<\/p>/).replace(/\s+(Includes|With) \d[\s\S]*$/, '').trim(),
            thumb: match(li, /<img src="([^"]+)"/)
        };
    });
}

const meta = (a) => `<span class="lab-meta">${a.minutes ? `<span>${a.minutes} min</span>` : ''}${a.code ? '<span class="lab-code">Code / lab</span>' : ''}</span>`;
const q = (key, value) => `/blog/articles/?${key}=${encodeURIComponent(value).replace(/%20/g, '+')}`;

function labMarkup(articles) {
    const bySlug = (slug) => {
        const a = articles.find((x) => x.slug === slug);
        if (!a) throw new Error(`tools/lab.js: article "${slug}" is not in the library`);
        return a;
    };
    const inTopic = (t) => articles.filter((a) => a.topic === t).length;
    const inSeries = (s) => articles.filter((a) => a.series === s).length;

    const stats = [[articles.length, 'articles'], [articles.filter((a) => a.code).length, 'with code or lab'], [TOPICS.length, 'research fronts']]
        .map(([n, label]) => `<li><b>${n}</b><span>${label}</span></li>`).join('');

    const cover = (a) => `<img src="${a.thumb}" alt="" width="720" height="405" loading="lazy">`;
    const card = (href, slug, kicker, count, title) => `<li><a class="lab-card" href="${href}">${cover(bySlug(slug))}<span class="lab-k"><span>${kicker}</span><b>${count}</b></span><h4>${title}</h4></a></li>`;

    const fronts = FRONTS.map(([topic, question, slug]) => card(q('topic', topic), slug, topic, `${inTopic(topic)} articles`, question)).join('');

    const questions = QUESTIONS.map(([question, slug]) => {
        const a = bySlug(slug);
        return `<li><a class="lab-card" href="${a.href}">${cover(a)}<h4>${question}</h4>${meta(a)}</a></li>`;
    }).join('');

    const series = SERIES.map(([name, slug]) => card(q('series', name), slug, 'Series', `${inSeries(name)} articles`, name)).join('');

    const latest = articles.slice(0, 3).map((a) => `<li><a class="lab-card" href="${a.href}"><img src="${a.thumb}" alt="" width="720" height="405" loading="lazy"><h4>${a.title}</h4>${meta(a)}</a></li>`).join('');

    return `<ul class="lab-stats">${stats}</ul>
<div class="lab-carousel" role="group" aria-roledescription="carousel" aria-label="Research fronts">
<ul class="lab-track">${fronts}</ul>
<div class="lab-ctrl" hidden><button type="button" data-step="-1" aria-label="Previous research front">&#8249;</button><button type="button" data-pause aria-label="Pause the carousel">Pause</button><button type="button" data-step="1" aria-label="Next research front">&#8250;</button></div>
</div>
<h3 class="lab-h">Open questions</h3>
<ul class="lab-grid">${questions}</ul>
<h3 class="lab-h">Series</h3>
<ul class="lab-grid lab-two">${series}</ul>
<h3 class="lab-h">Latest from the Lab</h3>
<ul class="lab-grid">${latest}</ul>`;
}

// Homepage: fills the <!-- lab --> marker inside section#lab.
function renderHome(html) {
    return html.replace('<!-- lab -->', () => labMarkup(readLibrary()));
}

// "Keep reading": the next article of the series, then three related ones.
function pickNext(articles, slug) {
    const here = articles.find((a) => a.slug === slug);
    if (!here) return null;
    let next = null;
    if (here.series) {
        const run = articles.filter((a) => a.series === here.series).reverse(); // oldest first
        const i = run.indexOf(here);
        // The LLM series is numbered, so it stops at the last part; the others are collections and wrap.
        next = run[i + 1] || (here.series === 'LLM Systems Engineering' ? null : run[0]);
        if (next === here) next = null;
    }
    const at = articles.indexOf(here);
    const score = (a) => (a.topic === here.topic ? 3 : 0) + a.tech.filter((t) => t !== 'Docker' && here.tech.includes(t)).length
        + (a.series && a.series === here.series ? 2 : 0);
    const related = articles.filter((a) => a !== here && a !== next)
        .sort((a, b) => score(b) - score(a) || Math.abs(articles.indexOf(a) - at) - Math.abs(articles.indexOf(b) - at))
        .slice(0, 3);
    return { here, next, related };
}

function continueMarkup(found) {
    const { here, next, related } = found;
    const item = (a, label) => `<li><a href="${a.href}">${label ? `<small>${label}</small>` : ''}<span>${a.title}</span>${a.minutes ? `<small>${a.minutes} min${a.code ? ' · Code / lab' : ''}</small>` : ''}</a></li>`;
    return '<aside class="xc-next" aria-labelledby="xc-next-h" lang="en">' +
        '<h2 id="xc-next-h">Keep reading</h2>' +
        (next ? `<ul class="xc-next-series">${item(next, `Next in ${here.series}`)}</ul>` : '') +
        `<ul>${related.map((a) => item(a)).join('')}</ul>` +
        '<p><a href="/#lab">Back to the Lab</a><a href="/blog/articles/">All articles</a></p>' +
        '</aside>';
}

// Article pages: inserted at the end of <main> (after the article itself).
function injectContinue(html, filePath, articles = readLibrary()) {
    if (html.includes('<aside class="xc-next"')) return html;
    const found = pickNext(articles, path.basename(path.dirname(filePath)));
    const at = html.lastIndexOf('</main>');
    if (!found || at < 0) return html;
    return html.slice(0, at) + continueMarkup(found) + html.slice(at);
}

// Technology tags under the article title, the same ones the library card shows. Each one opens
// the library filtered by it.
function injectTags(html, filePath, articles = readLibrary()) {
    if (html.includes('<ul class="xc-tags"')) return html;
    const a = articles.find((x) => x.slug === path.basename(path.dirname(filePath)));
    const hero = a && html.match(/<header\b[^>]*\bclass="hero\b[^>]*>[\s\S]*?<\/header>/);
    if (!hero) return html;
    const tags = a.tech.map((t) => `<li><a href="${q('tech', t)}">${t}</a></li>`);
    if (a.code) tags.push('<li><a class="xc-tag-code" href="/blog/articles/?code=1">Code / lab</a></li>');
    if (!tags.length) return html;
    const at = hero.index + hero[0].lastIndexOf('</header>');
    return html.slice(0, at) + `<ul class="xc-tags" aria-label="Article tags" lang="en">${tags.join('')}</ul>` + html.slice(at);
}

module.exports = { injectTags, TOPICS, LEGACY_TOPICS, readLibrary, normalizeTopics, labMarkup, renderHome, pickNext, injectContinue };
