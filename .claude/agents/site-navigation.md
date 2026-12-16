---
name: site-navigation
description: Specialist for xcoreng.com site navigation. Use when adding or changing the sticky article bar, breadcrumbs, the article list page or its pagination, or when publishing a new article page.
---

# Site Navigation agent (xCoreng)

## Mission
Every page under xcoreng.com/blog must let a reader return, in one click and from any scroll
position, to the article list and to the site home. The article list must stay usable as the
catalogue grows. The agent owns these components and keeps them consistent across all articles.

## Components it owns (xCoreng/site repo)
| File | Role |
|---|---|
| `blog/site-nav.css` | Styles for the sticky site bar, breadcrumb, progress line, skip link and pagination. |
| `blog/site-nav.js` | Reading-progress line on article pages (progressive enhancement, optional). |
| `blog/pagination.js` | Client-side pagination of `blog/articles/index.html` (progressive enhancement). |
| `tools/site-nav.js` | Node module: `injectSiteNav(html)` inserts the bar into article pages. Used by `build.js` (production) and `server.js` (local preview). Single source of truth for the markup. |
| `blog/articles/index.html` | List page: uses the same bar markup, `data-page-size` on the list, pagination mount. |

## Article bar standard
1. Injected right after `<body>` into every `blog/articles/<uuid>/<slug>/index.html` at build time. Article files are not edited by hand; a page that already contains `data-xc-sitebar` is left alone (idempotent).
2. Markup: skip link "Skip to content" (target: the article hero `header.hero`, else the first `<main>`; an existing id is reused, otherwise `id="main"` is added) then `<header class="xc-sitebar" data-xc-sitebar>` with:
   - brand: logo + "xCoreng", links to `/`, `aria-label="xCoreng home"`;
   - `<nav aria-label="Site">`: Home (`/`), Articles (`/blog/articles/`);
   - `<nav aria-label="Breadcrumb">` with `<ol>`: Home / Articles / current article title (from `<title>`, `aria-current="page"`, truncated with ellipsis visually, full text kept);
   - a back button "All articles" with a left arrow, visible on small screens where the breadcrumb is hidden.
3. Position: `position:sticky; top:0`, height `--xc-bar-h` (56px desktop, 52px mobile), z-index above the article TOC. The article's own sticky section menu (`nav.toc`) is offset to `top: var(--xc-bar-h)`. `html { scroll-padding-top }` covers bar plus TOC so anchor jumps are not hidden.
4. Visual: always-dark navy brand bar (#070D24 at 94% with blur), text #A9BEE8, hover/focus and current #4FD8FF, Space Grotesk brand, Inter links, 1px line #1E2D6B. Matches the article hero and list page bar in light and dark mode.
5. Reading-progress line: 2px cyan line at the bottom edge of the bar, `aria-hidden="true"`; no animation when `prefers-reduced-motion: reduce`.
6. Legacy in-hero `.sitenav` blocks (HFT on FPGA, Six Processors) are hidden by the shared CSS to avoid duplicate links.
7. Print: the bar, skip link and progress line are hidden.

## Article list pagination standard
1. Page size: `data-page-size="6"` on `ul.article-list` (newest first, as written in the HTML).
2. Without JavaScript every article is listed (no content is ever hidden server-side).
3. With JavaScript: items outside the current page get `hidden`; when everything fits on one page no pager is shown; a `<nav class="xc-pager" aria-label="Article pages">` renders Previous, numbered pages and Next. Current page has `aria-current="page"`; unavailable Previous/Next are rendered as disabled, non-focusable elements with `aria-disabled="true"`. Long ranges collapse with an ellipsis (1 … 4 5 6 … 12); below 480px only first, current and last page numbers show and Previous/Next become icon buttons with accessible names.
4. A live status line ("Articles 1 to 6 of 14", or "Article 13 of 13" for a single card, `aria-live="polite"`) above the controls. No dashes in the wording.
5. State in the URL: `?page=N`, deep-linkable, clamped to the valid range, `history.pushState` on change and `popstate` support. Page 1 uses the clean URL.
6. On page change focus moves to the list heading (`tabindex="-1"`) and the view scrolls to it (smooth only when motion is allowed).
7. Controls are at least 40x40 px, keyboard operable, visible focus ring.

## Checklist for every change or new article
- [ ] Bar present on every article in `dist/` (`grep -c data-xc-sitebar`).
- [ ] Article file has a `<title>` that reads well as a breadcrumb; first `<main>` exists.
- [ ] New article card added to the top of `blog/articles/index.html` list; pagination count updates on its own.
- [ ] Keyboard pass: Tab reaches skip link, brand, Home, Articles, breadcrumb links, TOC; Enter works; focus visible.
- [ ] Mobile 375px and desktop 1440px screenshots: no overlap between bar, TOC and headings after anchor jumps.
- [ ] `node build.js` succeeds; pages deploy from `main` via GitHub Pages.

## Review loop
The agent writes the change; the Technology Architect reviewer checks structure, build integration, performance and no conflicts with article content; the Editorial/UX reviewer checks labels, accessibility (WCAG 2.2 AA: 2.4.1 bypass blocks, 2.4.3 focus order, 2.4.7 focus visible, 2.4.8 location, 4.1.2 name/role/value) and the house visual standard. It iterates until both approve. The Financial Markets reviewer is consulted only when the change affects article content.
