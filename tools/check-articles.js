// xCoreng article checks, run by build.js on every build (and so on every deploy).
// Errors stop the build; warnings are printed. Rules: .claude/skills/xcoreng-technical-article/SKILL.md
'use strict';
const fs = require('fs');
const path = require('path');
const { isArticlePage } = require('./site-nav');

const BANNED_TOC = /^(summary|executive summary|key takeaways|author|about the author|glossary|references)$/i;

function checkArticle(file, html) {
    const errors = [];
    const warnings = [];
    if (!/<article\b/i.test(html)) errors.push('no <article> element (the shared reading column needs it)');
    const toc = html.match(/<nav class="toc"[^>]*>([\s\S]*?)<\/nav>/i);
    if (toc) {
        const labels = [...toc[1].matchAll(/<a\b[^>]*>([\s\S]*?)<\/a>/gi)].map((m) => m[1].replace(/<[^>]+>/g, '').trim());
        if (labels.length > 11) errors.push(`section menu has ${labels.length} links (max 11)`);
        labels.filter((l) => BANNED_TOC.test(l)).forEach((l) => errors.push(`section menu links to "${l}" (main numbered sections only)`));
    }
    if (/<h2[^>]*>\s*(executive summary|summary|key takeaways)\s*</i.test(html)) warnings.push('has an executive summary section (house rule: none)');
    return { errors, warnings };
}

function checkAll(root) {
    const walk = (dir) => fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
        const p = path.join(dir, e.name);
        return e.isDirectory() ? walk(p) : [p];
    });
    let failed = 0;
    walk(root).filter(isArticlePage).forEach((file) => {
        const { errors, warnings } = checkArticle(file, fs.readFileSync(file, 'utf8'));
        warnings.forEach((w) => console.log(`  ⚠ ${file}: ${w}`));
        errors.forEach((e) => console.log(`  ✗ ${file}: ${e}`));
        if (errors.length) failed++;
    });
    return failed;
}

module.exports = { checkArticle, checkAll };

if (require.main === module) {
    const failed = checkAll(process.argv[2] || 'blog');
    if (failed) { console.error(`${failed} article(s) break the layout rules`); process.exit(1); }
    console.log('Article checks passed');
}
