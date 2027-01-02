const fs = require('fs');
const path = require('path');

// Cores para console
const colors = {
    green: '\x1b[32m',
    blue: '\x1b[34m',
    yellow: '\x1b[33m',
    reset: '\x1b[0m'
};

console.log(`${colors.blue}🔨 Iniciando build do projeto xCor.Eng...${colors.reset}\n`);

// IMPORTANTE: Pasta .copilot (documentação da IA) NÃO é copiada para dist/
// Apenas arquivos essenciais para produção são incluídos no build

// Criar pasta dist
const distDir = './dist';
if (fs.existsSync(distDir)) {
    try {
        fs.rmSync(distDir, { recursive: true, force: true, maxRetries: 3, retryDelay: 100 });
    } catch (error) {
        console.log(`${colors.yellow}⚠${colors.reset} Aviso: Não foi possível remover dist/ completamente`);
        console.log(`${colors.yellow}  Tentando criar arquivos mesmo assim...${colors.reset}`);
    }
}
if (!fs.existsSync(distDir)) {
    fs.mkdirSync(distDir);
}
if (!fs.existsSync(path.join(distDir, 'img'))) {
    fs.mkdirSync(path.join(distDir, 'img'));
}

console.log(`${colors.green}✓${colors.reset} Pasta dist/ criada`);

// Minificar CSS (remover comentários, espaços extras e quebras de linha)
const cssContent = fs.readFileSync('./style.css', 'utf8');
const minifiedCSS = cssContent
    .replace(/\/\*[\s\S]*?\*\//g, '') // Remove comentários
    .replace(/\s+/g, ' ') // Remove espaços múltiplos
    .replace(/\s*{\s*/g, '{')
    .replace(/\s*}\s*/g, '}')
    .replace(/\s*;\s*/g, ';')
    .replace(/\s*:\s*/g, ':')
    .trim();

fs.writeFileSync(path.join(distDir, 'style.css'), minifiedCSS);
console.log(`${colors.green}✓${colors.reset} style.css minificado`);

// Folha de estilo padrão xCoreng (css/xcoreng.css): copiar e minificar a pasta css/
if (fs.existsSync('./css')) {
    fs.mkdirSync(path.join(distDir, 'css'), { recursive: true });
    fs.readdirSync('./css').filter(f => f.endsWith('.css')).forEach(f => {
        const min = fs.readFileSync(path.join('./css', f), 'utf8')
            .replace(/\/\*[\s\S]*?\*\//g, '')
            .replace(/\s+/g, ' ')
            .replace(/\s*{\s*/g, '{')
            .replace(/\s*}\s*/g, '}')
            .replace(/\s*;\s*/g, ';')
            .trim();
        fs.writeFileSync(path.join(distDir, 'css', f), min);
    });
    console.log(`${colors.green}✓${colors.reset} css/ (padrão de design) copiado`);
}

// Copiar scripts da home (js/)
if (fs.existsSync('./js')) {
    fs.cpSync('./js', path.join(distDir, 'js'), { recursive: true });
    console.log(`${colors.green}✓${colors.reset} js/ copiado`);
}

// Copiar e otimizar HTML
let htmlContent = require('./tools/lab').renderHome(fs.readFileSync('./index.html', 'utf8'));
// Remove espaços extras entre tags
htmlContent = htmlContent.replace(/>\s+</g, '><').trim();
fs.writeFileSync(path.join(distDir, 'index.html'), htmlContent);
console.log(`${colors.green}✓${colors.reset} index.html otimizado`);

// Copiar imagens
if (fs.existsSync('./img')) {
    const images = fs.readdirSync('./img');
    images.forEach(img => {
        fs.copyFileSync(
            path.join('./img', img),
            path.join(distDir, 'img', img)
        );
    });
    console.log(`${colors.green}✓${colors.reset} Imagens copiadas (${images.length} arquivo(s))`);
}

// Copiar vídeos (video/)
if (fs.existsSync('./video')) {
    fs.cpSync('./video', path.join(distDir, 'video'), { recursive: true });
    console.log(`${colors.green}✓${colors.reset} video/ copiado`);
}

// Copiar seção de artigos (blog/) mantendo a estrutura de pastas
if (fs.existsSync('./blog')) {
    // Regras de layout dos artigos (menu de seções etc.): falha o build se alguma for quebrada.
    const { checkAll } = require('./tools/check-articles');
    const failedArticles = checkAll('./blog');
    if (failedArticles) {
        console.error(`✗ ${failedArticles} artigo(s) fora das regras de layout (ver acima)`);
        process.exit(1);
    }

    fs.cpSync('./blog', path.join(distDir, 'blog'), { recursive: true });
    console.log(`${colors.green}✓${colors.reset} Seção blog/ copiada`);

    // Barra de navegação fixa (Home / Articles / título) em todas as páginas de artigo.
    // Fonte única: tools/site-nav.js (também usada pelo server.js no preview local).
    const { injectSiteNav, isArticlePage } = require('./tools/site-nav');
    const { readLibrary, injectContinue, injectTags, normalizeTopics } = require('./tools/lab');
    const listPage = path.join(distDir, 'blog', 'articles', 'index.html');
    fs.writeFileSync(listPage, normalizeTopics(fs.readFileSync(listPage, 'utf8')));
    const library = readLibrary();
    const walk = (dir) => fs.readdirSync(dir, { withFileTypes: true }).flatMap((e) => {
        const p = path.join(dir, e.name);
        return e.isDirectory() ? walk(p) : [p];
    });
    let navCount = 0;
    walk(path.join(distDir, 'blog')).filter(isArticlePage).forEach((file) => {
        const html = fs.readFileSync(file, 'utf8');
        const out = injectContinue(injectTags(injectSiteNav(html), file, library), file, library);
        if (out !== html) { fs.writeFileSync(file, out); navCount++; }
    });
    console.log(`${colors.green}✓${colors.reset} Navegação do site aplicada a ${navCount} artigo(s)`);
}

// Guia de HFT (hft/): páginas estáticas com estilo próprio, copiadas como estão
if (fs.existsSync('./hft')) {
    fs.cpSync('./hft', path.join(distDir, 'hft'), { recursive: true });
    console.log(`${colors.green}✓${colors.reset} Seção hft/ copiada`);
}

// server.js NÃO é copiado: o servidor HTTPS local é apenas para desenvolvimento.
// Produção é publicada como site estático no GitHub Pages (.github/workflows/pages.yml).

// Copiar CNAME (importante para domínio customizado no GitHub Pages)
if (fs.existsSync('./CNAME')) {
    fs.copyFileSync('./CNAME', path.join(distDir, 'CNAME'));
    console.log(`${colors.green}✓${colors.reset} CNAME copiado`);
}

// .nojekyll: GitHub Pages serve os arquivos como estão, sem processamento Jekyll
fs.writeFileSync(path.join(distDir, '.nojekyll'), '');
console.log(`${colors.green}✓${colors.reset} .nojekyll criado`);

// Gerar relatório de build
const buildInfo = {
    buildDate: new Date().toISOString(),
    version: "1.0.0",
    files: {
        html: fs.statSync(path.join(distDir, 'index.html')).size,
        css: fs.statSync(path.join(distDir, 'style.css')).size
    }
};

fs.writeFileSync(
    path.join(distDir, 'build-info.json'),
    JSON.stringify(buildInfo, null, 2)
);

console.log(`\n${colors.blue}📦 Build concluído com sucesso!${colors.reset}`);
console.log(`${colors.yellow}📁 Arquivos de produção em: ./dist/${colors.reset}`);
console.log(`\n${colors.green}Deploy:${colors.reset} push na branch main publica dist/ no GitHub Pages.\n`);
