# Publishing articles on xcoreng.com

## Workflow
- Never commit to `main` directly: work on a branch, open a pull request, then merge.
- Deploy is automatic: a push to `main` runs `.github/workflows/pages.yml`, which runs `node build.js` and publishes `dist/` to GitHub Pages. `build.js` copies `blog/` into `dist/`.

## Where an article lives
- Path: `/blog/articles/{GUID}/{short-slug}/index.html` (new GUID per article, short semantic slug, e.g. `hft-on-fpga`).
- Images sit next to it in `img/`; reference them with relative paths (`img/cover.jpg`).
- Add a card for the article to `blog/articles/index.html`.
- Keep the article's own design. Add only the site links (Home, Articles) and the meta tags below.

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
