// xCoreng site navigation: single source of truth for the sticky bar shown on every article page.
// Used by build.js (production, GitHub Pages) and server.js (local preview), so article files
// under blog/articles/<uuid>/<slug>/index.html never need the bar written by hand.
'use strict';

const MARKER = 'data-xc-sitebar';
const ARTICLE_PATH = /(^|[\\/])blog[\\/]articles[\\/][^\\/]+[\\/][^\\/]+[\\/]index\.html$/;

// Escape for HTML text and attributes while keeping entities already present in the <title>
// (for example &amp; or &#8212;) intact.
const escapeHtml = (s) => String(s)
    .replace(/&(?![a-z][a-z0-9]*;|#\d+;|#x[0-9a-f]+;)/gi, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');

function isArticlePage(filePath) {
    return ARTICLE_PATH.test(filePath);
}

// Article pages carry the reading column (<article>); the list page does not.
function isArticleHtml(html) {
    return /<article\b/i.test(html);
}

function articleTitle(html) {
    const m = html.match(/<title>([\s\S]*?)<\/title>/i);
    const raw = m ? m[1].replace(/\s+/g, ' ').trim() : 'Article';
    // Drop a trailing site suffix such as " | xCoreng" if a page ever adds one.
    return raw.replace(/\s*[|·]\s*xCoreng.*$/i, '') || 'Article';
}

function barMarkup(title, target) {
    const t = escapeHtml(title);
    return [
        `<a class="xc-skip" href="#${target}">Skip to content</a>`,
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
    // Look for the bar itself (an element carrying the attribute), not just the text: a page
    // script may mention the marker, as the zoom fallback in newer articles does.
    if (new RegExp('<[a-z][^>]*\\s' + MARKER + '[\\s>=]', 'i').test(html)) return html;
    if (!/<body[^>]*>/i.test(html)) return html;

    // article-layout.css carries the reading width and section menu rules for every article,
    // so a page built from an older template still gets the current layout.
    // Same favicon as the rest of the site, unless the page already declares one.
    const hasIcon = /<link\b[^>]*\brel\s*=\s*["']?(?:shortcut )?icon["'\s>]/i.test(html);

    const head = (hasIcon ? '' : '<link rel="icon" type="image/png" href="/img/Logo.png">') +
        '<link rel="stylesheet" href="/blog/site-nav.css">' +
        (isArticleHtml(html) ? '<link rel="stylesheet" href="/blog/article-layout.css">' : '') +
        '<script src="/blog/site-nav.js" defer></script>';
    let out = /<\/head>/i.test(html)
        ? html.replace(/<\/head>/i, head + '</head>')
        : html.replace(/<body[^>]*>/i, (m) => head + m);

    // Skip link target: the article hero (title, byline) when present, otherwise the first <main>.
    // An existing id is reused; "main" is added only when no element already carries it.
    const targetRe = /<header\b[^>]*\bclass\s*=\s*["']?[^"'>]*\bhero\b[^>]*>/i.test(out)
        ? /<header\b[^>]*\bclass\s*=\s*["']?[^"'>]*\bhero\b[^>]*>/i
        : /<main\b[^>]*>/i;
    let target = 'main';
    const tag = (out.match(targetRe) || [])[0];
    if (tag) {
        const idm = tag.match(/\bid\s*=\s*["']?([^"'\s>]+)/i);
        if (idm) {
            target = idm[1];
        } else if (!/\bid\s*=\s*["']?main["'\s>]/i.test(out)) {
            out = out.replace(targetRe, (m) => m.replace(/^<(\w+)/, '<$1 id="main" tabindex="-1"'));
        }
    }

    out = out.replace(/<body([^>]*)>/i, (m, attrs) => {
        const cls = /\bclass\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))/i;
        const withClass = cls.test(attrs)
            ? attrs.replace(cls, (c, d, q, u) => `class="xc-has-sitebar ${d ?? q ?? u}"`)
            : attrs + ' class="xc-has-sitebar"';
        return `<body${withClass}>` + barMarkup(articleTitle(html), target);
    });
    return out;
}

module.exports = { injectSiteNav, isArticlePage, articleTitle, MARKER };
