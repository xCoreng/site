---
name: xcoreng-technical-article
description: Write, design and publish an xCoreng Technologies technical article (tech + financial markets) with the house visual standard: 3D cover, infographics, web page, PDF and LinkedIn post.
---

# xCoreng Technical Article

End-to-end workflow for every xCoreng Technologies article, so all papers share the same voice, structure and look. Reference implementation: "HFT on FPGA: Anatomy of an Order in Nanoseconds" (Dec 2026), live at https://xcoreng.com/blog/articles/c2c9b9c6-6a78-405e-9c44-e363056ef0cd/hft-on-fpga/. Use it as the visual and editorial benchmark for every new article.

Reusable toolkit: versioned in the site repository xCoreng/site at `.claude/skills/xcoreng-technical-article/toolkit/` (next to this SKILL.md) and mirrored in project files at `/mnt/project-files/artigo-hft-fpga/toolkit/` (template.html, build.py, render.sh, agente-escritor.md, fig/lib.js, fig/icons.js, fig/head.html, fig/fonts, fig/tiles.png, and 11 example figure scripts). The site's article template and conventions are in the repo at `.copilot/ARTICLES.md`. Copy the toolkit to a fresh working folder and adapt paths; never rebuild the look from scratch.

## 0. Absolute rules
- Never write an executive summary section (or any equivalent summary section) in an article; the lead paragraph opens the article and the numbered sections follow (Alexandre, 17 Dec 2026).
- Layout comes from the site, not from the article copy (Alexandre, 18 Dec 2026, after the wide column was lost twice). `blog/article-layout.css` in xCoreng/site holds the reading width (text fills the page container, up to 1176px, at 1100px and wider) and the wrapping section menu, and `tools/site-nav.js` injects it into every article at build time, after the page's own `<style>`. Never override it inline, and never start a new article from an older article's `build/` folder without checking that its section menu has at most 11 links. `node tools/check-articles.js` (also run by `build.js`, so a failing article stops the deploy) checks the menu and warns on any executive summary. Before opening the PR, screenshot the built page at 1440px and confirm the text column is about 1176px wide.
- Never use the em dash or en dash in any text (article, captions, figures, post, replies). Use commas, parentheses or periods. Grep the final HTML/MD for both characters before publishing: the count must be 0.
- Language: everything published is in formal technical English (technology + financial markets register), with NO exceptions, even when the request or source material is in Portuguese: title, text, figures and cover, captions, page UI and metadata, PDF, code comments and strings, downloadable kit, URL slug, library card and every social post (LinkedIn, Instagram, reposts). If Portuguese is asked for, say that xCoreng articles are English only. Before publishing, search the page, PDF text, figures, kit and post texts for Portuguese (accented characters and common words such as não, para, uma); only proper names and official source titles with an English translation may remain. Talk to Alexandre in Portuguese. (Alexandre, 27 Dec 2026.)
- Never infer pronouns for Alexandre; repeat the name instead.
- Microsoft MVP period, if mentioned: 2019-2026 (seven consecutive years).
- Publishing is automatic (Alexandre, 25 Dec 2026): once the final review passes (including section 3.1), publish on the site and on LinkedIn without asking for approval (section 9.1).

## 0.1 Working method for EVERY request in this project (mandatory)
These rules apply to every prompt Alexandre gives in this project, not only new articles.

**Branch first, never main.** Every change (article, site, code, assets, this skill and the toolkit) is made on a new branch named for the request (for example `article/<slug>` or `skill/<change>`), then delivered as a pull request. Never commit or push directly to `main`. If the work lives outside git, keep a versioned copy and never overwrite the published version until approved.

**Plan before executing.** For any prompt, first write a deep, detailed plan (goal, reading of the request, scope, steps, agents involved, sources to research, risks, deliverables, acceptance criteria) as a Claude Doc, share the link, then execute it.

**Agent team and review loop.**
- Writer: produces the content (persona in section 2).
- Editorial Reviewer: senior editor; checks structure, clarity, formal register, consistency, citations, the no-dash rule and the house style; returns concrete change requests to the Writer.
- Technology Architect Reviewer: checks technical accuracy, architecture, numbers, diagrams and code; returns recommendations and change requests to the Writer.
- Financial Markets Reviewer: checks market microstructure, trading practice, regulation and economic reasoning; returns change requests to the Writer.
- Domain Reviewer (mandatory when the subject reaches outside technology and finance: health and medicine, law, personal data, physical safety, science): a specialist persona in that field that checks every domain statement, threshold, rule and recommendation against current guidelines and regulation, including Brazil's. It runs the adversarial review of section 3.1. The Financial Markets Reviewer does not cover this role.
- Research Agent: used whenever the request involves research. It asks the three reviewers what evidence they need, then brings deep, valid, up-to-date information with relevant references.

Loop: Writer drafts, each reviewer returns APPROVED or a numbered list of required changes, Writer revises and resubmits. The Writer stops only when all reviewers approve (three, plus the Domain Reviewer when required). Keep a short review log (round, reviewer, requests, resolution) in the plan doc or project files.

**Research standard.** Prefer primary and authoritative sources: regulators, exchanges, vendors, peer-reviewed papers, central banks and BIS, plus classic authors and books of financial markets and microstructure (for example Harris, O'Hara, Hasbrouck, Lehalle and Laruelle, Aldridge, Narang, Budish) and current market papers. Always take a global view: United States, Europe, United Kingdom, Asia, Oceania and the Americas including Brazil. Check dates and cite every claim.

## 0.2 Scheduled articles need write access to the site repository (mandatory, Alexandre 29 Dec 2026)
Every scheduled article task must have write access to `xCoreng/site`, the repository that publishes the site. Check it twice.

- **When scheduling.** Give the task the access: save `xCoreng/site` to the project, or attach it with push access to the session the task fires into. Confirm it is real (`gh api repos/xCoreng/site --jq .permissions.push` returns `true`). Write the next rule into the task prompt, or into the brief the prompt reads. Do not report the article as scheduled until both are done. A task that would start a session without the repository is not acceptable: recreate it inside the project.
- **When it fires, before anything else.** In the session or thread that writes the article, call `add_repo` for `xCoreng/site` with access `push`, even if a repository seems attached, and confirm push permission. A project setting reaches only sessions started after it was saved. If the article is handed to another thread, put this instruction in its task.
- **If access fails**, tell Alexandre at once with the error, not at publishing time, and keep preparing the article meanwhile.

## 1. Plan first
Write a deep plan as a Claude Doc (objective, audience layers, outline, figure list, sources to check, corrections to the source material, deliverables, agent review rounds). Share the link, then proceed.

## 2. Writer persona
Use the persona in `toolkit/agente-escritor.md` (senior author with 20+ years across the article's engineering domain, trading systems and market microstructure/regulation). Adapt the identity block to the topic. Writing rules:
- Layered reading: each section opens with an accessible anchor paragraph (what it is, why it matters), then goes deep.
- Economic "why" before technical "how".
- Every number carries a citation [n] or is labeled "order of magnitude" or "estimate".
- No hype: avoid "zero latency", "absolute determinism", "instant". Prefer measurable phrasing.
- Correct oversimplifications in the source politely ("In practice, ...").
- Short paragraphs, complete sentences, no gratuitous jargon. Honest cost/benefit conclusion (when the technology is NOT worth it).
- Include the Brazilian angle when relevant (B3, CVM, BCB) next to US/EU (SEC, FINRA, MiFID II) and Asia.

## 3. Research
Web-search to verify and enrich every technical and regulatory claim, following the research standard in 0.1. Keep notes with numbered sources [1]..[N] (title, publisher, date, URL). Target 20 to 30 sources. Flag and fix errors in the material Alexandre provides.

## 3.1 Claims, evidence and safety gate (added 29 Dec 2026)
Added after the "Harnessing a Local LLM in .NET" blood-test article was published with claims its code did not keep, and needed a correction and new code. Apply to every article with a lab, code or measurements, and in full to any high-stakes domain (health, money, law, safety). Reviewers reject the draft if any item fails.

**Claims.**
- The title and lead claim no more than the evidence shows. Do not use "proof", "guarantee", "safe" or "never" unless a test demonstrates it for all inputs; prefer "measurements", "checks for", "in this run".
- List every sentence that states what the code does ("escalates", "rejects", "counts", "notifies") and check each against the code with a test or a probe. State the limit in the same sentence ("a critical value that the harness has read").
- Say what each metric measures and what it does not. A check on text properties is not correctness. Ground truth from the same generator as the training or test data says nothing about real performance. State cases, seeds, models, machines and whether intervals were computed.
- Article numbers and figures come from the commit that is published. If the code changes, rerun the evaluation and update them.

**Domain rules.**
- Every threshold, interval and rule in code or text has a cited source or is labelled a teaching value. Check instructions given to the model (skills, prompts) against the guideline too.
- State the assumptions and missing context (in health: fasting, medicines, pregnancy, age, sample quality, earlier results).

**Adversarial review (run the code, do not only read it).**
- Unreadable or unusual input: `>`, `<`, flags, other unit spellings, decimal commas, missing and repeated lines.
- Dangerous cases the rules may miss: extreme values, combinations, abnormal derived values with normal raw values.
- Text filters: rewordings, hedged forms and Portuguese paraphrases.
- Failure must be closed: what cannot be read or checked is escalated; escalation reaches a person; the approver sees the source, the flags and the open problems.
- Every defect found is fixed with a test, or listed in a "Known gaps" section in the first publication, never only after it.

**Field standards.** Compare with the field's evaluation and reporting work (for health AI, for example MedAgentBench, AgentClinic, HealthBench, TRIPOD-LLM, DECIDE-AI) and its regulation. Say plainly that AI reviewers are not licensed professionals and whether any human specialist validated the content.

## 4. Article structure (in this order)
1. Title + subtitle ("X: Y" form).
2. Header byline with Alexandre's photo (see section 8), date, reading time.
3. Lead paragraph (rendered large). No executive summary: never add an "Executive summary" section (or any equivalent summary section such as "Summary" or "Key takeaways"), and no table of contents entry for one. The lead paragraph is the only introduction; the first numbered section follows it directly.
4. Sections as H2; a "journey" or core section split into numbered blocks (H3), each with 4 bold items (What it does / Key detail / Latency or cost / Pitfall) rendered as a 2x2 card grid.
5. Callouts as blockquotes starting with `**In practice:**`, `**Caution:**`, `**For the executive:**`, `**Quick math:**`.
6. Figures inserted with markers `{{FIG:id}}`; captions in `figure-captions.md` as `id: Figure N. caption`.
7. Tables for comparisons (horizontal scroll wrappers); at most one reviewed code example with a Copy button.
8. Conclusion.
9. "About the author" section with photo (section 8), at the end of the article body and BEFORE the glossary.
10. Glossary (collapsible, closed by default).
11. References (collapsible, closed by default; numbered and linked; citations [n] in the text link to #ref-n).
Length: about 7,000 to 9,000 words, 30 to 40 min reading time.

## 5. Visual identity (UX/UI rules)
Brand texture: glossy navy/indigo/light-blue 3D tiles (`fig/tiles.png`), used as a masked background texture with a typed wordmark "xCoreng" ("Coreng" accent in cyan) plus "TECHNOLOGIES" in spaced mono caps. No official vector logo yet; ask if one is needed.

Palette:
- ink0 #050A1C, ink1 #070D24, navy #0B1640, indigo #1B2A6B, royal #4A6CF0, blue #3B6CE0, sky #8DB6F2, ice #D6E6FF
- accent cyan #4FD8FF; semantic: coral #FF6B6B (risk/danger), mint #3DDC97 (ok/gain), amber #FFC857 (warning/attention); text white #F4F8FF, muted #8FA3CF, lines #2A3B7A

Typography: Space Grotesk (titles, display, 500 to 700), Inter (body, 400 to 700), JetBrains Mono (numbers, code, labels, kickers in spaced caps).

Figures (infographics):
- Canvas 1600x900 CSS px, rendered at 2x (3200x1800) with headless Chrome via `render.sh id`. Exported to JPG quality 88 for the web page, PNG kept for social.
- Dark radial background (navy to ink0), tile texture faded with an SVG mask (never a hard edge), kicker "FIGURE N" in mono caps, title in Space Grotesk, subtitle in muted, footer with wordmark and source line.
- Build with `lib.js`: `initFigure({num,kicker,title,subtitle,source})`, `card`, `chip`, `arrow`, `zone`, `numBadge`, `pulse`, `wordmark`, `footer`, and `icon(kind,x,y,color,scale)` from icons.js.
- One idea per figure. Typical set of 10: context/scale chart, end-to-end journey, latency or cost budget, architecture, C4 levels 1-2, C4 level 3, a deep-dive mechanism, risk/compliance, Brazil (B3) view, decision tree.
- QA every figure by viewing the PNG: no overlapping labels, zone labels sized to text (label.length*9.6+30), no empty text nodes, numbers consistent with the article. Run `node --check` on each script after edits.

Cover (`img/cover.jpg`, 3200x1800): 3D isometric scene (glossy tiled prisms with top gloss, glowing core, cyan data beams), left vignette for the title block (kicker, title, subtitle, one-line summary), HUD chips with 3 to 4 key stats from the article, wordmark top left, author name and role at the bottom left. Keep the title block and stats inside the central 1.91:1 band so the 1200x627 crop for LinkedIn loses nothing. Must look technical and impressive.

**Cover review (mandatory, Alexandre 30 Dec 2026).** Alexandre's words: "a capa tem que seguir o padrão dos outros artigos, essa não ficou legal não" (the cover must follow the standard of the other articles).

- A Cover Reviewer agent, separate from whoever drew the cover, opens the new cover next to at least four recently published xcoreng.com covers, side by side, and gives a score from 0 to 10 with reasons.
- It checks: the same house standard (3D isometric scene, navy and cyan palette, typography, wordmark top left, title block on the left drawn on the image, author bottom left, HUD stats), finish and depth at the level of the published covers, legibility at thumbnail size, the 1.91:1 crop, and a motif of its own.
- **A score below 9 means redo.** The designer fixes the findings and the reviewer scores the new image, until 9 or higher. A cover that departs from the house standard never scores 9.
- Record every round and score in the article's `reviews/` folder. No PR, publication or social post before a score of 9 or higher.

Share image (`img/og-cover.jpg`): the cover center-cropped to 1.91:1 at exactly 1200x627 (under 5 MB), plus a 2400x1254 copy for the LinkedIn post.

Web page (`template.html` + `build.py`, or the site template in `.copilot/ARTICLES.md`):
- Light/dark theme with CSS `light-dark()` tokens; dark hero with cover image, H1, subtitle, byline with Alexandre's 52px round photo (`img/author.jpg`), "Alexandre Brandão Lustosa, Founder and CEO/CTO, xCoreng Technologies · Month Year · LinkedIn", reading time.
- Sticky table of contents at 900px and wider, with at most 8 to 11 short links (one or two words each) to the main numbered sections only; no Summary, Author, Glossary or References links, and never a horizontal scroll bar on desktop (the menu wraps if needed); body 17px/1.68 Inter with a 760px text column below 1100px; at 1100px and wider the text column fills the page container (up to 1176px, aligned with the hero and section menu) with 18px body text, and figures and code blocks take the same width (set for every article by `blog/article-layout.css`, mirrored in the "wide reading column" block of template.html for the standalone review copy); figures always wider than text.
- Block headings with numbered gradient badges (cyan to blue); callouts tinted by type (mint, coral, amber, blue); tables with navy header; code block with navy bar and cyan Copy button (min height 36px).
- Glossary and References as toggle sections, closed by default: full-width header button in the house style (Space Grotesk title, item count chip in JetBrains Mono, cyan chevron that rotates on open), smooth expand animation, `aria-expanded` and keyboard support, visible focus ring, correct in light and dark. A citation link [n] opens References automatically before scrolling to #ref-n. In print/PDF both are always expanded.
- Head meta for sharing: og:title, og:description, og:url, og:image (absolute https URL to og-cover.jpg), og:image:secure_url, og:image:width=1200, og:image:height=627, og:image:type=image/jpeg, twitter:card=summary_large_image, twitter:image.
- Print CSS for A4 PDF (hide toc and copy buttons, keep hero colors with print-color-adjust, expand toggles).
- Mobile: check at 390px width; tables scroll, no horizontal page overflow.

Site navigation and article list (owned by the Site Navigation agent, spec in `.claude/agents/site-navigation.md`):
- Every article page gets the sticky xCoreng site bar: logo to Home, breadcrumb Home / Articles / article title (`aria-current="page"`), an "All articles" button, a Home link on mobile, a skip link to the article hero and a thin reading-progress line. The bar is injected at build time by `tools/site-nav.js` (used by `build.js` and `server.js`); never hand-write it in an article and never add a hero link row. The article only needs a good `<title>` (it becomes the breadcrumb) and one `<main>`.
- The section menu (`nav.toc`) stays sticky at 900px and wider; the shared CSS offsets it below the bar and sets `scroll-padding-top` so anchor jumps land below both.
- The article list `blog/articles/index.html` is a library built by `blog/library.js` (search, filters, topic groups, quick links). Add the new card at the top of `ul.article-list` with, on its `<li>`: `data-topic` (`AI agents`, `Artificial intelligence`, `Machine learning`, `Technology`, `Mathematics` or `Financial markets`; add `data-series` for `Transforms`, `Distributions` or `LLM Systems Engineering`; the homepage Lab is generated from these cards by `tools/lab.js`), `data-tech` (names split by `|`, may be empty) and `data-code` (`yes`/`no`). The card image is `img/thumb.jpg` (720x405, resized from `img/cover.jpg`) with `alt=""`. The build fails if one is missing. Without JavaScript all cards stay listed. The "Popular" quick links are counted from the cards; their subject terms are `SUBJECTS` in `blog/library.js`.

## 6. Build and verify
- `node --check` + `render.sh` for every figure and the cover; inspect each PNG.
- Build the page and check word count, figures, refs, notes.
- Headless screenshots of the page (top, middle, blocks, author, toggles closed and open) in light and dark, desktop and 390px.
- Layout check on the built `dist/`: `node build.js` passes the article checks, the article links `/blog/article-layout.css`, and at 1440px the `<article>` is about 1176px wide with 18px body text and the section menu fits without a scroll bar.
- Site navigation check on the built `dist/`: the new article shows the sticky bar (`grep -c data-xc-sitebar` = 1), Tab order is skip link, logo, breadcrumb, All articles, section menu; an anchor jump is not hidden under the bar; the list page shows the new card as Latest and the topic counts are right.
- PDF: Chrome `--print-to-pdf` (A4); check the first pages and that glossary/references print expanded.
- Dash grep = 0 in MD, HTML and post text.
- After deploy, run the article URL through LinkedIn Post Inspector (https://www.linkedin.com/post-inspector/) and confirm the large card with the cover.

## 6.1 Final QA Reviewer (mandatory gate, Alexandre 18 Dec 2026)
Before anything is published, a separate Final QA Reviewer agent checks the whole delivery against the approved plan and this skill, using the brief in `.claude/agents/final-qa-reviewer.md`: (A) plan scope and length, (B) cover and figures, including a visible title block on the cover and correct figure sources, (C) text facts, citations and the no-dash rule, (D) page, PDF and tags, (E) LinkedIn post text, (F) repo and PR, (G) section 3.1: claims traced to tests, adversarial probes run, known gaps declared, Domain Reviewer approval when required. It returns VERDICT PASS or REDO with numbered findings. On REDO the Writer or builder fixes every finding and the QA runs again; publish only on PASS. If an article waits more than a few days before publishing, re-check time-sensitive facts (ownership, product names, release status) and run the QA again.

## 7. Deliver
- Publish on the company site following `.copilot/ARTICLES.md` in xCoreng/site (path `/blog/articles/{GUID}/{slug}/`, blog listing card, og-cover, Pages deploy): work on a branch, open a PR, then merge and deploy without asking once the final review passes (section 9.1). Canonical URL: https://xcoreng.com/blog/articles/<uuid>/<slug>/.
- Optionally also publish a review copy as a Claude artifact (private until Alexandre shares it).
- Save to project files `/mnt/project-files/<article-slug>/`: PDF, final Markdown, PNG figures, cover and `linkedin-cover-1200x627@2x.jpg`. Attach them in the reply.
- Record the article URL in project memory (xcoreng-brand-and-publishing.md).

## 8. Author
Photo: Alexandre's LinkedIn profile photo (round, with a thin cyan ring), used in the header byline and in the "About the author" card; fall back to an "AB" monogram only if no photo is available.
"About the author" card (before the glossary): photo, "Alexandre Brandão Lustosa", "Founder and CEO/CTO, xCoreng Technologies", a short formal bio tied to the article's domain, and a LinkedIn button linking to https://www.linkedin.com/in/abrandaol. Dark navy card with tile texture, consistent with the hero.

## 9. LinkedIn post
- Company page admin: https://www.linkedin.com/company/112043924/admin/dashboard/ (page name xCor.Eng). Use Claude in Chrome on Alexandre's signed-in browser.
- Format (approved by Alexandre, Dec 2026): ALWAYS an IMAGE post, never a link post. The image is `linkedin-cover-1200x627@2x.jpg` (the cover cropped to 1.91:1), so it shows full width and large in the feed. Link posts from the company page render only a small thumbnail, even with correct og tags.
- Text structure: title line; one line on what xCoreng is publishing; a hook paragraph; 5 to 6 bullets (•) with concrete numbers; one line on what the paper includes (figures, sources); "Written by Alexandre Brandão Lustosa, Founder and CEO/CTO of xCoreng Technologies."; "Read the full paper: <xcoreng.com/blog URL>" (never the Claude artifact link); 8 to 10 hashtags ending in #xCoreng.
- The publish steps are in section 9.1.
- A published post's image or preview cannot be changed: fixing it means deleting and republishing, which needs Alexandre's approval.
- After publishing, record every post URL in project memory.

## 9.1 Automatic publication (Alexandre, 25 Dec 2026)
Run every step without asking Alexandre to approve, attach, click or repost. Stop and report only if a review or check fails, or a sign-in, captcha or security prompt needs Alexandre.

1. Site: branch, PR, merge, wait for the deploy, check the live article, its images and its card, then check the preview in LinkedIn Post Inspector (large card).
2. Download the cover: trigger a download of the live `img/og-cover.jpg` (1200x627) as `xcoreng-<slug>-capa-1200x627.jpg`.
3. xCor.Eng page: type the final text, remove the link preview, set Comment control to No one, attach the cover (Claude in Chrome cannot use the Windows file dialog: screenshot the live cover in a second tab and send it with upload_image to the file input; if the viewport is not exactly 1200x627, set that page's background to #070d24 first), check, Post.
4. Repost on Alexandre's personal profile ("Share this post on your profile"), no text added, Comments Off.
5. New post written from scratch on the personal profile with the same text and cover, Comments Off.
6. Verify all three and their disabled comments, record the three links, report them in one message and resolve the thread.

Comments are never allowed on any post. Deleting a published post still needs Alexandre's approval. With more than one Chrome connected, use the one of the last publication (Chrome e780 on 25 Dec 2026); ask only if it is not available.
