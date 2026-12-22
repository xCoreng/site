// Mantém a skill xcoreng-design-system igual ao padrão do site.
// Fonte única: css/xcoreng.css e img/Logo.png. Gera também assets/tokens.json.
// Uso: node tools/sync-design-skill.js          (atualiza a skill)
//      node tools/sync-design-skill.js --check  (só confere; sai com erro se estiver desatualizada)
'use strict';
const fs = require('fs');
const path = require('path');

const root = path.join(__dirname, '..');
const assets = path.join(root, '.claude', 'skills', 'xcoreng-design-system', 'assets');
const css = fs.readFileSync(path.join(root, 'css', 'xcoreng.css'), 'utf8');

function readTokens(source) {
    const block = source.match(/:root\s*\{([\s\S]*?)\n\}/)[1].replace(/\/\*[\s\S]*?\*\//g, '');
    const raw = Object.fromEntries([...block.matchAll(/--([\w-]+):\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]));
    const resolve = (value, theme) => {
        const themed = value.replace(/light-dark\(\s*((?:[^(),]|\([^()]*\))+),\s*((?:[^(),]|\([^()]*\))+)\)/g,
            (_, light, dark) => (theme === 'light' ? light : dark).trim());
        const out = themed.replace(/var\(--([\w-]+)\)/g, (_, name) => resolve(raw[name], theme));
        return out;
    };
    return Object.fromEntries(Object.entries(raw).map(([name, value]) => {
        const light = resolve(value, 'light');
        const dark = resolve(value, 'dark');
        return [name, light === dark ? dark : { light, dark }];
    }));
}

const outputs = {
    'xcoreng.css': Buffer.from(css),
    'logo.png': fs.readFileSync(path.join(root, 'img', 'Logo.png')),
    'tokens.json': Buffer.from(JSON.stringify(readTokens(css), null, 2) + '\n')
};

const check = process.argv.includes('--check');
const stale = Object.entries(outputs).filter(([name, data]) => {
    const file = path.join(assets, name);
    return !fs.existsSync(file) || !fs.readFileSync(file).equals(data);
}).map(([name]) => name);

if (check) {
    if (stale.length) {
        console.error(`✗ Skill desatualizada: ${stale.join(', ')}. Rode: node tools/sync-design-skill.js`);
        process.exit(1);
    }
    console.log('✓ Skill igual ao padrão do site');
} else {
    stale.forEach((name) => fs.writeFileSync(path.join(assets, name), outputs[name]));
    console.log(stale.length ? `✓ Atualizado: ${stale.join(', ')}` : '✓ Nada a atualizar');
}
