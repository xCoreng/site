// xCoreng site navigation: single source of truth for the sticky bar shown on every article page.
// Used by build.js (production, GitHub Pages) and server.js (local preview), so article files
// under blog/articles/<uuid>/<slug>/index.html never need the bar written by hand.
'use strict';

const MARKER = 'data-xc-sitebar';
const ARTICLE_PATH = /(^|[\\/])blog[\\/]articles[\\/][^\\/]+[\\/][^\\/]+[\\/]index\.html$/;

const escapeHtml = (s) => String(s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');

// Decode the few entities that can appear in a <title> so they are not double-escaped.
const decodeEntities = (s) => String(s)
    .replace(/&quot;/g, '"')
    .replace(/&#39;|&apos;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&amp;/g, '&');

function isArticlePage(filePath) {
    return ARTICLE_PATH.test(filePath);
}

function articleTitle(html) {
    const m = html.match(/<title>([\s\S]*?)<\/title>/i);
    const raw = m ? decodeEntities(m[1]).replace(/\s+/g, ' ').trim() : 'Article';
    // Drop a trailing site suffix such as " | xCoreng" if a page ever adds one.
    return raw.replace(/\s*[|·]\s*xCoreng.*$/i, '') || 'Article';
}

function barMarkup(title) {
    const t = escapeHtml(title);
    return [
        '<a class="xc-skip" href="#main">Skip to content</a>',
        `<header class="xc-sitebar" ${MARKER}>`,
        '<div class="xc-sitebar-in">',
        '<a class="xc-brand" href="/" aria-label="xCoreng home"><img src="/img/Logo.png" alt="" width="26" height="27"><span>xCoreng</span></a>',
        '<nav class="xc-crumbs" aria-label="Breadcrumb"><ol>',
        '<li><a href="/">Home</a></li>',
        '<li><a href="/blog/articles/">Articles</a></li>',
        `<li><span aria-current="page" title="${t}">${t}</span></li>`,
        '</ol></nav>',
        '<nav class="xc-links" aria-label="Site">',
        '<a class="xc-back" href="/blog/articles/"><svg aria-hidden="true" viewBox="0 0 16 16" width="16" height="16"><path d="M10 3 5 8l5 5" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/></svg>All articles</a>',
        '<a class="xc-home" href="/">Home</a>',
        '</nav>',
        '</div>',
        '<div class="xc-progress" aria-hidden="true"><span></span></div>',
        '</header>'
    ].join('');
}

// Returns the page with the site bar, its stylesheet and script; unchanged if already present.
function injectSiteNav(html) {
    if (html.includes(MARKER)) return html;
    if (!/<body[^>]*>/i.test(html)) return html;

    const head = '<link rel="stylesheet" href="/blog/site-nav.css">' +
        '<script src="/blog/site-nav.js" defer></script>';
    let out = /<\/head>/i.test(html)
        ? html.replace(/<\/head>/i, head + '</head>')
        : html.replace(/<body[^>]*>/i, (m) => head + m);

    out = out.replace(/<body([^>]*)>/i, (m, attrs) => {
        const withClass = /\bclass="/i.test(attrs)
            ? attrs.replace(/\bclass="/i, 'class="xc-has-sitebar ')
            : attrs + ' class="xc-has-sitebar"';
        return `<body${withClass}>` + barMarkup(articleTitle(html));
    });

    // Skip link target: the first <main> gets id="main" when it has no id.
    out = out.replace(/<main(?![^>]*\bid=)([^>]*)>/i, '<main id="main" tabindex="-1"$1>');
    return out;
}

module.exports = { injectSiteNav, isArticlePage, articleTitle, MARKER };
