# xCor.Eng Official Site

![xCor.Eng](img/Logo.png)

## 🌐 Site Oficial da xCor.Eng
**Slogan**: Be Better Than Yesterday

Site institucional minimalista em HTML/CSS estático, publicado no **GitHub Pages** em https://xcoreng.com.

---

## 🚀 Quick Start

### Desenvolvimento
```bash
# Instalar (não há dependências, mas recomendado para npm scripts)
npm install

# Gerar certificados SSL (OBRIGATÓRIO - primeira vez)
.\generate-ssl.ps1  # Windows
# ou
npm run generate-ssl

# Iniciar servidor local de desenvolvimento (somente dev)
npm start

# Acessar
https://localhost:3443  # HTTPS (ÚNICO permitido)
http://localhost:3000   # HTTP (redireciona para HTTPS)
```

### Build e Produção
```bash
# Gerar build otimizado em dist/
npm run build
```

Produção é publicada automaticamente: todo push na branch `main` roda o build e publica `dist/` no GitHub Pages (ver [Deploy](#-deploy)).

### ⚠️ Servidor HTTPS local = apenas desenvolvimento
O `server.js` existe só para testar o site localmente em `https://localhost:3443`. Ele **não** faz parte do build nem da produção.
HTTP puro não é permitido localmente: o servidor requer certificados SSL para iniciar.
- Ver [HTTPS-SETUP.md](HTTPS-SETUP.md) para detalhes completos

---

## 📁 Estrutura do Projeto

```
site/
├── .cert/                       # Certificados SSL (não versionados)
│   ├── server.pfx              # Certificado Windows
│   ├── server.key              # Chave privada (OpenSSL)
│   └── server.cert             # Certificado público (OpenSSL)
├── .copilot/                    # Documentação para IA
│   ├── .copilot-instructions.md # Instruções principais
│   ├── AI-STARTUP.md           # Startup da IA
│   ├── GUIDELINES.md           # Guidelines detalhados
│   └── BUILD-SUMMARY.md        # Resumo do build
├── img/                         # Imagens do site
│   └── Logo.png                # Logo da empresa
├── index.html                  # Página principal
├── style.css                   # Estilos CSS
├── CNAME                       # Domínio customizado (xcoreng.com)
├── .github/workflows/pages.yml  # Build + deploy no GitHub Pages
├── server.js                   # Servidor HTTPS local (somente dev)
├── build.js                    # Script de build
├── generate-ssl.js             # Gerador de certificados (Node)
├── generate-ssl.ps1            # Gerador de certificados (PowerShell)
├── package.json                # Configurações npm
├── README.md                   # Este arquivo
└── dist/                       # Build de produção (gerado)
    ├── img/
    ├── index.html             # HTML otimizado
    ├── style.css              # CSS minificado
    ├── CNAME                  # Domínio customizado
    ├── .nojekyll              # Desativa Jekyll no GitHub Pages
    └── build-info.json        # Metadados do build
```

---

## 🛠️ Tecnologias

- **Frontend**: HTML5, CSS3
- **Dev local**: Node.js (servidor HTTPS nativo, somente desenvolvimento)
- **Build**: Script Node.js customizado
- **Deploy**: GitHub Pages via GitHub Actions

### Zero Dependencies ✨
Este projeto não usa frameworks ou bibliotecas externas, apenas Node.js nativo.

---

## 📋 Scripts Disponíveis

| Comando | Descrição |
|---------|-----------|
| `npm start` | Inicia servidor HTTPS local (somente dev) |
| `npm run dev` | Alias para npm start |
| `npm run build` | Gera pasta dist/ otimizada |
| `npm run clean` | Remove pasta dist/ |
| `npm run rebuild` | Limpa e reconstrói |

---

## 🎨 Design

### Paleta de Cores
- **Fundo**: Preto (#000000)
- **Texto**: Branco (#FFFFFF)

### Tipografia
- **Fonte**: Arial, sans-serif
- **Título**: 50px
- **Slogan**: 24px
- **E-mail**: 14px

### Layout
- Centralizado (vertical e horizontal)
- Logo à esquerda do texto
- Design minimalista e clean
- Responsivo

---

## 📦 Processo de Build

O comando `npm run build` executa:

1. ✅ Cria pasta `dist/`
2. ✅ Minifica CSS (remove espaços e comentários)
3. ✅ Otimiza HTML (remove espaços extras)
4. ✅ Copia imagens
5. ✅ Copia `CNAME` (domínio customizado)
6. ✅ Cria `.nojekyll`
7. ✅ Cria `build-info.json` com metadados

O `server.js` não é copiado para `dist/`: o site de produção é 100% estático.

### Arquivos Otimizados
- **CSS**: Minificado (~70% menor)
- **HTML**: Comprimido
- **Imagens**: Copiadas sem alteração
- **Produção**: Pronto para deploy

---

## 🚀 Deploy

O site é publicado no **GitHub Pages** pelo workflow [`.github/workflows/pages.yml`](.github/workflows/pages.yml):

1. Dispara em todo push na branch `main` (ou manualmente em **Actions → Deploy to GitHub Pages → Run workflow**).
2. Roda `node build.js` (Node 24).
3. Confere que `dist/index.html` e `dist/CNAME` existem.
4. Publica `dist/` no GitHub Pages com o domínio `xcoreng.com`.

### Configuração única no GitHub
1. Em **Settings → Pages → Build and deployment**, escolha **Source: GitHub Actions**.
2. Em **Custom domain**, digite `xcoreng.com`, salve e, depois que o DNS propagar, marque **Enforce HTTPS**. Com deploy via Actions, o GitHub usa o domínio desta tela; o arquivo `CNAME` em `dist/` fica como registro do domínio esperado e é checado pelo workflow.
3. DNS do domínio (ver [CNAME-SETUP.md](CNAME-SETUP.md)): registros `A` do apex para `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153` e `CNAME` de `www` para `xcoreng.github.io`.

O certificado HTTPS de produção é emitido pelo próprio GitHub Pages. Os certificados de `.cert/` servem apenas para o servidor local.

---

## 📚 Documentação

### Para Desenvolvedores
- **[README.md](README.md)**: Documentação principal do projeto

### Para IA (GitHub Copilot)
- **[.copilot/AI-STARTUP.md](.copilot/AI-STARTUP.md)**: Arquivo de inicialização da IA (ler primeiro)
- **[.copilot/.copilot-instructions.md](.copilot/.copilot-instructions.md)**: Instruções e padrões
- **[.copilot/GUIDELINES.md](.copilot/GUIDELINES.md)**: Guidelines completos
- **[.copilot/BUILD-SUMMARY.md](.copilot/BUILD-SUMMARY.md)**: Resumo do sistema de build

---

## 🔧 Configuração

### Portas do Servidor Local (dev)
O servidor local usa `3443` (HTTPS) e `3000` (redireciona para HTTPS). Para alterar, edite `server.js`:
```javascript
const HTTP_PORT = 3000;
const HTTPS_PORT = 3443;
```

---

## 🧪 Testes

### Checklist Manual
- [ ] Página carrega sem erros
- [ ] Logo aparece
- [ ] Textos com cores corretas
- [ ] Layout centralizado
- [ ] Responsivo em diferentes dispositivos
- [ ] Build gerado com sucesso

### Performance
```bash
# Verificar tamanhos após build
cat dist/build-info.json
```

---

## 📞 Contato

**E-mail**: abrandaol@xcoreng.com  
**GitHub**: https://github.com/xCoreng/site

---

## 📄 Licença

MIT License - veja LICENSE para mais detalhes.

---

## 🎯 Roadmap

- [x] Design minimalista
- [x] Servidor Node.js (dev)
- [x] Deploy automático no GitHub Pages
- [x] Sistema de build
- [x] Documentação completa
- [ ] Formulário de contato
- [ ] SEO otimizado
- [ ] Google Analytics
- [ ] Sitemap XML

---

**Made with ❤️ by xCor.Eng**  
*Be Better Than Yesterday*

