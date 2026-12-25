# xCoreng Design System v1.0

Definição completa do sistema visual de xcoreng.com, pronta para uso em outros projetos.
Guia vivo com todos os componentes: `examples/showcase.html` (abre direto no navegador).

## 1. Ideia central

Uma estação de operação de mercado: fundo azul-marinho profundo, traços finos, números em fonte mono e um único ciano que indica onde agir. A página deve parecer um instrumento em funcionamento, não um folheto.

Quatro princípios resolvem as dúvidas:

1. **Mostrar o mecanismo.** Um diagrama, terminal ou registro vale mais que uma ilustração decorativa.
2. **Cor é informação.** Ciano indica ação. Verde, vermelho e âmbar só aparecem com significado.
3. **Dado honesto.** Todo número simulado leva o selo SIM ou o texto "ilustrativo". Dado ao vivo mostra fonte e estado.
4. **Um destaque por página.** O terminal de vidro (ou um canvas 3D) aparece uma vez. O resto fica quieto.

## 2. Arquivos

| Arquivo | Conteúdo |
|---|---|
| `assets/xcoreng.css` | Tokens, base e componentes centrais. Cópia exata de `css/xcoreng.css` do site |
| `assets/xcoreng-components.css` | Padrões de página: barra, hero, seção, painel, terminal, diagramas, formulários |
| `assets/fonts.css` + `assets/fonts/` | Inter, Space Grotesk e JetBrains Mono locais (licença OFL incluída) |
| `assets/xcoreng.js` | Cor de token em canvas, densidade de tela, animação só quando visível, inclinação do terminal, tema |
| `assets/tokens.json` | Os mesmos tokens em JSON, para Tailwind, React Native, Figma, C# ou gráficos |
| `assets/template.html` | Página inicial para começar |
| `assets/logo.png` | Logo xCoreng (só para produtos da marca) |

Ordem de carga: `fonts.css`, `xcoreng.css`, `xcoreng-components.css`, CSS da página, `xcoreng.js` com `defer`.

## 3. Cores

Tema: `<html data-theme="dark">` (padrão da marca), `light`, ou sem atributo para seguir o sistema.

| Token | Claro | Escuro | Uso |
|---|---|---|---|
| `--bg` | #F5F7FC | #070D24 | fundo da página |
| `--bg-alt` | calculado | calculado | seção alternada |
| `--paper` | #FFFFFF | #0B1640 | cartão, painel |
| `--tint` | #EEF3FF | #0F1D55 | fundo suave, cabeçalho de painel |
| `--ink` | #0B1640 | #E4ECFF | texto principal |
| `--soft` | #3A4A7A | #A9BEE8 | texto de apoio |
| `--muted` | #5B6A94 | #8FA3CF | legenda, borda de campo |
| `--line` | #DCE3F2 | #1E2D6B | divisória |
| `--line-2` | calculado | calculado | borda de painel e cartão |
| `--acc` | #2443A8 | #4FD8FF | ação primária, link, foco |
| `--acc2` | #3B6CE0 | #8DB6F2 | hover da ação |
| `--on-acc` | #FFFFFF | #070D24 | texto sobre `--acc` |
| `--mint`, `--bid` | #0B7A53 | #3DDC97 | positivo, compra, ao vivo |
| `--warn`, `--ask` | #C0392B | #FF8A8A | erro, venda, bloqueio |
| `--amber`, `--caution` | #9A6500 | #FFC857 | atenção, simulado, decisão humana |
| `--mintbg`, `--warnbg`, `--amberbg` | ver CSS | ver CSS | fundo das notas |

Gradiente de marca `--xc-grad`: ciano #4FD8FF para azul #3B6CE0, 135 graus. Usos permitidos: linha de topo do módulo, selo numerado, borda do terminal e uma expressão em um título por página.

Regras:
- Nenhuma cor crua fora de `:root`. Para variação, use `color-mix()` com tokens.
- Verde e vermelho sempre com texto, sinal (+ ou -) ou posição. Nunca só a cor.
- Contraste medido: todo par de texto da tabela passa de 4,5:1 sobre `--bg` e `--paper`. `--line` é decorativa (cerca de 1,3:1) e não serve como borda de campo.

## 4. Tipografia

| Papel | Fonte | Tamanho | Classe |
|---|---|---|---|
| Título de abertura | Space Grotesk 700, tracking -.02em | 40 a 68 px | `.xc-display` |
| Título de página ou artigo | Space Grotesk 700 | 34 a 52 px | `.xc-h1` |
| Título de seção (landing) | Space Grotesk 600 | 30 a 44 px, até 20 caracteres por linha | `.xc-title` |
| Título de seção (artigo) | Space Grotesk 700 | 26 a 34 px | `.xc-h2` |
| Título de cartão | Space Grotesk 600 | 20 px | `h3` do componente |
| Apoio de seção | Inter 400 | 17 a 19 px | `.xc-sub` |
| Texto | Inter 400 | 17 px, linha 1,68 | `body` |
| Dado, rótulo, código | JetBrains Mono 400 a 600 | 12 a 14 px | `.xc-numr`, `.xc-key` |

- Número que muda ou fica em coluna usa `font-variant-numeric: tabular-nums` (`.xc-numr`).
- Mono nunca em parágrafo. Caixa alta só em rótulos curtos.
- Texto corrido com no máximo 760 px (`.xc-text`).
- Mínimo de 12 px; 11 px só no rótulo de estatística e no selo de estado.

## 5. Espaço e forma

- Base 4: `--sp-1` 4, 8, 12, 16, 24, 32, 48, 64, `--sp-9` 96.
- Larguras: `--w-site` 1180 (produto e landing, `.xc-site`), `--w-page` 1240 (artigo, `.xc-wrap`), `--w-text` 760.
- Seção de landing: 100 px em cima e embaixo, 64 px no celular. Tela de aplicação: 16 px entre painéis, 32 px no topo.
- Grade de cartões: vão de 16 px. Colunas de texto: 64 px.
- Raios: 5 código e segmento, 8 botão e campo, 12 cartão e painel, 16 terminal e blocos grandes, pílula para selo.
- Profundidade vem de borda e tom de fundo. Sombra só no terminal, na figura e no hover.
- Quebras: 1000 px (três colunas viram duas) e 760 px (viram uma).

## 6. Componentes

| Componente | Classe | Quando usar |
|---|---|---|
| Barra do site | `.xc-bar`, `.xc-nav`, `.xc-status` | Topo fixo. Escura nos dois temas. No celular o menu rola na horizontal |
| Hero com grade | `.xc-hero-grid`, `.xc-hero-in` | Só na abertura de landing |
| Comando de seção | `.xc-cmd` | Código de 3 ou 4 letras mais `<GO>`, como em um terminal de mercado. Decorativo: não substitui o título |
| Módulos | `.xc-mods`, `.xc-key` | De 3 a 6 capacidades do mesmo nível |
| Qualidades | `.xc-specs` | Fecho de seção, sem caixa |
| Painel | `.xc-panel`, `.xc-panel-h`, `.xc-panel-b` | Moldura de tabela, processo ou gráfico. Título à esquerda, contexto à direita |
| Processo | `.xc-pipe` (`--n`, `--i`) | De 4 a 7 etapas dentro de um painel |
| Níveis | `.xc-levels` (`--w`) | Quatro níveis progressivos |
| Fluxo | `.xc-flow` (`.risk`, `.ok`) | Etapas ligadas por conexão animada |
| Escala | `.xc-ladder` (`--w`, `--c`) | Comparar de 3 a 8 grandezas |
| Registro | `.xc-log` dentro de `.xc-scroll` | Eventos com hora, números à direita (`.n`) |
| Tabela | `.xc-table` | Comparação em texto editorial |
| Terminal de vidro | `.xc-term`, `.xc-term-bar`, `.xc-stats` | Vista ao vivo principal. Um por página, sempre escuro |
| Estatística | `.xc-stat` | Rótulo, valor, contexto. Nunca o número sem contexto |
| Selo de estado | `.xc-state` (`.live`, `.sim`, `.off`) | Sem variante: atrasado. Obrigatório junto a dado de mercado |
| Segmento | `.xc-seg` com `aria-pressed` | Trocar intervalo ou visão, de 2 a 5 opções |
| Botões | `.xc-btn` + `-primary`, `-ghost`, `-danger` | Uma ação primária por bloco. Altura mínima de 44 px |
| Abas de guia | `.xc-tabs` | Navegar entre páginas irmãs |
| Notas | `.xc-note` (`.warn`, `.exec`, `.math`) | Prática, cuidado, diretoria, conta rápida |
| Código | `.xc-code` | Sempre escuro |
| Recolhível | `.xc-fold` (elemento `details`) | Detalhe opcional |
| Etiqueta | `.xc-chip` | Tecnologia ou tema, sem ação |
| Pessoa | `.xc-person` | Autoria ou fundador |
| Prompt | `.xc-prompt`, `.xc-caret` | Abertura do contato |
| Campo | `.xc-field`, `.xc-check` | Rótulo acima, ajuda abaixo, erro diz como corrigir |
| Estado vazio | `.xc-empty` | Diz o que falta e o próximo passo |

Campos, botão de perigo e estado vazio são extensões: o site ainda não os usa. O HTML de cada componente está em `examples/showcase.html`; uma tela de aplicação completa está em `examples/dashboard.html`.

## 7. Gráficos e canvas

- Candle e volume: `--bid` para alta, `--ask` para baixa. Grade em `--line`, eixo em mono 11 ou 12 px, `--muted`.
- Série única em `--acc`. Séries seguintes: `--acc2`, `--mint`, `--amber`, com nome direto na linha.
- `getPropertyValue('--acc')` devolve o texto `light-dark(...)`, que o canvas não entende. Use `xc.color('--acc')`.
- Dentro do terminal, passe o elemento: `xc.color('--acc', terminal)`, porque ele é escuro nos dois temas.
- Use `xc.fit(canvas)` para nitidez e `xc.animate(canvas, desenhar)` para pausar fora da tela. Com `xc.animate`, a cor acompanha a troca de tema se for lida dentro de `desenhar`; com movimento reduzido, redesenhe no evento `xc:theme`.
- Todo canvas informativo leva `role="img"` e `aria-label` com a conclusão. O decorativo leva `aria-hidden="true"`.

## 8. Movimento

- Resposta a ação: .15 a .3 s, curva `--ease`. Hover sobe no máximo 2 px.
- Movimento contínuo só quando representa fluxo de dados (processo, conexão, ao vivo).
- `prefers-reduced-motion` desliga tudo; a página precisa continuar compreensível parada.

## 9. Texto

- Site em inglês; idioma de outro projeto segue o público dele.
- Título afirma algo verificável, em frase normal, sem caixa alta.
- Não usar travessão longo nem meia-risca. Usar vírgula, parênteses ou ponto.
- Sem exagero ("latência zero", "instantâneo"). Número leva unidade e origem.
- Botão diz o que acontece: "Salvar limites", não "Enviar".
- O nome da empresa é escrito xCoreng.

## 10. Acessibilidade

- Link de pular conteúdo, um `h1`, ordem de títulos sem saltos, `lang` correto.
- Foco visível de 2 px em `--acc`. Não remover.
- Alvo de toque de 44 px; no mínimo 32 px em segmento de tela densa.
- Tabela que rola: `.xc-scroll` com `tabindex="0"`, `role="region"` e `aria-label`.
- Conferir em 390 e 1440 px, nos dois temas quando o projeto oferecer os dois.

## 11. Levar para outra stack

**Tailwind 4** (depois de importar `xcoreng.css`):

```css
@theme inline {
  --color-bg: var(--bg);       --color-paper: var(--paper);  --color-ink: var(--ink);
  --color-soft: var(--soft);   --color-line: var(--line);    --color-accent: var(--acc);
  --color-up: var(--bid);      --color-down: var(--ask);     --color-caution: var(--amber);
  --font-title: var(--font-head); --font-data: var(--font-mono);
  --radius-md: var(--r-md);
}
```

Resultado: `bg-paper`, `text-soft`, `border-line`, `font-title`, `font-data`.

**React, Vue, Blazor:** importe os dois CSS uma vez na raiz e use as classes. Crie componente só quando houver estado ou repetição.

**Sem CSS (WPF, React Native, Flutter, gráficos no servidor):** gere as constantes a partir de `tokens.json`. Tokens com `light` e `dark` viram dois temas.

## 12. Outra marca com o mesmo sistema

1. Troque o logo, o nome e o favicon. O logo xCoreng não vai para produto de outra marca.
2. Se a marca tiver cor própria, sobrescreva em um CSS carregado depois, sem editar `xcoreng.css`:

```css
:root { --acc: light-dark(#0F6B5C, #5FE3C8); --acc2: light-dark(#14887A, #9BEFDD); --on-acc: light-dark(#FFFFFF, #06201B); }
```

3. Meça o contraste dos novos pares (4,5:1 para texto). Mantenha verde, vermelho e âmbar com o mesmo significado.

## 13. Diferenças conhecidas no site

O site foi a origem do sistema, mas ainda tem trechos anteriores a ele. Ao mexer nessas áreas, siga este documento:

- `style.css`, `hft/hft.css` e `blog/blog.css` repetem componentes com nomes próprios (`.btn`, `.card`, `.panel`).
- `blog/site-nav.css` e partes de `style.css` usam cores cruas iguais às da paleta.
- O cartão de artigo usa raio 6 em vez de 12.
- Artigos trazem uma cópia dos tokens dentro do próprio HTML.

## 14. Evoluir

`css/xcoreng.css` do repositório do site é a fonte única. Depois de mudar esse arquivo ou o logo, rode `node tools/sync-design-skill.js`. Token novo só quando dois componentes precisarem dele. Mudança que quebra uso existente sobe a versão principal.
