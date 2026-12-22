# xCoreng Design Standard

`css/xcoreng.css` é a folha de estilo padrão de todo o xcoreng.com. Ela foi extraída do artigo
[HFT on FPGA](../blog/articles/c2c9b9c6-6a78-405e-9c44-e363056ef0cd/hft-on-fpga/), que é a referência visual da casa.

A definição completa (princípios, todos os componentes, gráficos, texto, acessibilidade, uso em outras stacks) está na skill
[xcoreng-design-system](../.claude/skills/xcoreng-design-system/references/design-system.md), que pode ser copiada para outros projetos.
Depois de mudar `css/xcoreng.css` ou o logo, rode `node tools/sync-design-skill.js`.

## Como usar

```html
<html lang="en" data-theme="dark">          <!-- ou light; sem atributo segue o sistema -->
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&family=Space+Grotesk:wght@500;600;700&display=swap">
<link rel="stylesheet" href="/css/xcoreng.css">   <!-- sempre primeiro -->
<link rel="stylesheet" href="/minha-pagina.css">  <!-- só layout; usa os tokens -->
```

Regras:
1. Página nova não declara cor, fonte, raio ou sombra crus: usa os tokens (`var(--acc)`, `var(--r-md)` ...).
2. Componentes compartilhados usam o prefixo `xc-` (`.xc-btn`, `.xc-note`, `.xc-card`, `.xc-table`, `.xc-code`, `.xc-fold`, `.xc-chip`, `.xc-metric`).
3. Canvas e SVG leem as cores pelos tokens (ver o helper `css()` em `index.html`, que resolve `light-dark()` para `rgb()`).

## Paleta

| Token | Claro | Escuro | Uso |
|---|---|---|---|
| `--bg` | #F5F7FC | #070D24 | fundo da página |
| `--paper` | #FFFFFF | #0B1640 | cartões, painéis |
| `--ink` | #0B1640 | #E4ECFF | texto |
| `--soft` | #3A4A7A | #A9BEE8 | texto secundário |
| `--muted` | #5B6A94 | #8FA3CF | legendas, rodapé |
| `--line` | #DCE3F2 | #1E2D6B | divisórias |
| `--acc` | #2443A8 | #4FD8FF | ação primária, links |
| `--acc2` | #3B6CE0 | #8DB6F2 | ação secundária, hover |
| `--tint` | #EEF3FF | #0F1D55 | fundos suaves |
| `--mint` / `--bid` | #0B7A53 | #3DDC97 | positivo, compra |
| `--warn` / `--ask` | #C0392B | #FF8A8A | alerta, venda |
| `--amber` / `--caution` | #9A6500 | #FFC857 | atenção, decisão humana |

Gradiente de marca: `--xc-grad` (#4FD8FF → #3B6CE0), para badges numerados e ícones.

## Tipografia

- Títulos: Space Grotesk 600/700 (`--font-head`), tracking levemente negativo.
- Texto: Inter 400/500/600 (`--font-body`), 17 px, altura de linha 1,68.
- Dados, rótulos e código: JetBrains Mono (`--font-mono`); rótulos em caixa alta com tracking .18em.

## Espaço, forma e movimento

- Espaçamento em base 4: `--sp-1` (4) até `--sp-9` (96).
- Raios: 5 (código inline), 8 (botões), 12 (cartões, figuras), 16 (blocos grandes), pill.
- Largura: página 1240 px, texto 760 px.
- Transições 0,15 a 0,3 s; `prefers-reduced-motion` desliga animações.
