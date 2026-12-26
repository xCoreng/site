# Publishing articles on xcoreng.com

## Workflow
- Never commit to `main` directly: work on a branch, open a pull request, then merge.
- Deploy is automatic: a push to `main` runs `.github/workflows/pages.yml`, which runs `node build.js` and publishes `dist/` to GitHub Pages. `build.js` copies `blog/` into `dist/`.

## Where an article lives
- Path: `/blog/articles/{GUID}/{short-slug}/index.html` (new GUID per article, short semantic slug, e.g. `hft-on-fpga`).
- Images sit next to it in `img/`; reference them with relative paths (`img/cover.jpg`).
- Add a card for the article to `blog/articles/index.html`. Put it first in `ul.article-list` (newest first); `blog/library.js` monta busca, filtros e grupos a partir dela. O `<li>` leva `data-topic` (`AI agents`, `Artificial intelligence`, `Machine learning`, `Technology`, `Mathematics` ou `Financial markets`; `data-series` para `Transforms`, `Distributions` ou `LLM Systems Engineering`), `data-tech` (nomes separados por `|`, pode ser vazio) e `data-code` (`yes` ou `no`, se há código ou laboratório). A imagem do cartão é `img/thumb.jpg` (720x405, reduzida de `img/cover.jpg`) com `alt=""`. O build falha se faltar algum destes.
- Do not hand-write site navigation in the article: `build.js` injects the sticky site bar (Home / Articles / title, skip link) from `tools/site-nav.js`. See `.claude/agents/site-navigation.md`.
- Do not hand-write the reading width either: `tools/site-nav.js` also injects `blog/article-layout.css` (text column fills the container up to 1176px at 1100px and wider, section menu wraps with no scroll bar). `build.js` runs `tools/check-articles.js` and stops if a section menu has more than 11 links or links to Summary, Author, Glossary or References.
- Keep the article's own design; add only the meta tags below (site navigation is injected at build).

## End-of-article structure

Every article ends in this order, as in the HFT on FPGA article:

1. **Byline in the header**: author name, role, date, reading time and LinkedIn, with the 52px round author photo (`img/author.jpg`, 288x288 JPEG) beside it.
2. **Conclusion**: the last numbered section.
3. **About the author**: the `section.author` box, with the same `img/author.jpg` at 88px. It comes right after the conclusion, before the glossary.
4. **Glossary**: inside a `<details class="fold">` toggle, closed by default, with the term count under the title.
5. **References**: also inside a `<details class="fold">` toggle, closed by default, with the source count.

The small script at the end of the page opens a toggle when a link points inside it (citations `#ref-N`, the `#glossary` and `#references` TOC links, or a direct URL hash), and opens every toggle before printing. Keep the `h2` ids inside `<summary>` so the table of contents links keep working.

## Social preview (LinkedIn, X, etc.)
Every article ships with a large full-width link preview:

1. Create `img/og-cover.jpg` at exactly **1200 x 627** px (JPEG, under 300 KB), cropped from the cover.
2. Put these tags in `<head>`, with absolute URLs:

```html
<link rel="canonical" href="https://xcoreng.com/blog/articles/{GUID}/{slug}/">
<meta property="og:type" content="article">
<meta property="og:site_name" content="xCoreng">
<meta property="og:title" content="{Title}">
<meta property="og:description" content="{One or two sentences}">
<meta property="og:url" content="https://xcoreng.com/blog/articles/{GUID}/{slug}/">
<meta property="og:image" content="https://xcoreng.com/blog/articles/{GUID}/{slug}/img/og-cover.jpg">
<meta property="og:image:secure_url" content="https://xcoreng.com/blog/articles/{GUID}/{slug}/img/og-cover.jpg">
<meta property="og:image:type" content="image/jpeg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="627">
<meta property="og:image:alt" content="{Cover description}">
<meta property="article:published_time" content="{YYYY-MM-DD}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{Title}">
<meta name="twitter:image" content="https://xcoreng.com/blog/articles/{GUID}/{slug}/img/og-cover.jpg">
```

3. After deploying, refresh LinkedIn's cache with the Post Inspector (https://www.linkedin.com/post-inspector/) before posting.
