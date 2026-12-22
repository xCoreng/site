---
name: xcoreng-design-system
description: Aplica o design system da xCoreng (terminal de mercado, azul-marinho e ciano) em sites, dashboards, telas e gráficos de qualquer projeto. Use ao criar ou revisar interface com o visual xCoreng.
---

# xCoreng Design System

Leva o visual de xcoreng.com para qualquer projeto: tokens, componentes, regras e exemplos prontos.

## Antes de começar

1. Leia `references/design-system.md`. É a definição completa e decide qualquer dúvida.
2. Olhe o projeto de destino: stack, idioma, marca e se já existe um design system. Se existir outro, pergunte qual vale antes de misturar.
3. Defina o tipo de tela. Landing usa `assets/template.html`; aplicação ou dashboard usa `examples/dashboard.html`; artigo usa `.xc-wrap`, `.xc-text` e os componentes editoriais.

Se esta skill estiver sem as pastas `assets` e `references`, peça a pasta completa ao usuário. Enquanto isso, os tokens públicos estão em https://xcoreng.com/css/xcoreng.css e o resumo abaixo basta para seguir.

## Instalar no projeto

1. Copie `assets/xcoreng.css`, `xcoreng-components.css`, `xcoreng.js`, `fonts.css` e `fonts/` para a pasta de estáticos, mantendo os caminhos relativos entre eles.
2. Carregue nesta ordem: `fonts.css`, `xcoreng.css`, `xcoreng-components.css`, CSS do projeto, `xcoreng.js` com `defer`.
3. Use `<html data-theme="dark">`, salvo se o projeto pedir tema claro ou os dois.
4. Copie `logo.png` só em produto da xCoreng. Em outra marca, siga a seção 12 da referência.
5. Em Tailwind, React Native, WPF ou outra stack, siga a seção 11 e use `assets/tokens.json`.

Não edite os arquivos copiados. Ajustes do projeto ficam em um CSS próprio, carregado depois.

## Montar a tela

- Procure o componente em `examples/showcase.html` e copie o HTML. Só crie um novo quando nenhum servir, com prefixo próprio do projeto e apenas tokens.
- CSS da página cuida só de layout: grade, largura, espaço.
- Escolha um destaque por página (terminal de vidro, canvas ou diagrama).

## Resumo dos tokens

| Token | Escuro | Claro | Uso |
|---|---|---|---|
| `--bg` | #070D24 | #F5F7FC | fundo |
| `--paper` | #0B1640 | #FFFFFF | cartão, painel |
| `--ink` | #E4ECFF | #0B1640 | texto |
| `--soft` | #A9BEE8 | #3A4A7A | texto de apoio |
| `--line` | #1E2D6B | #DCE3F2 | divisória |
| `--acc` | #4FD8FF | #2443A8 | ação, link, foco |
| `--mint` | #3DDC97 | #0B7A53 | positivo, compra |
| `--warn` | #FF8A8A | #C0392B | erro, venda |
| `--amber` | #FFC857 | #9A6500 | atenção, simulado |

Títulos em Space Grotesk, texto em Inter 17 px, dados e rótulos em JetBrains Mono. Raios 8 (botão), 12 (painel), 16 (terminal). Espaço em base 4. Quebras em 1000 e 760 px.

## Regras que não mudam

- Nenhuma cor, fonte, raio ou sombra crua no CSS da página.
- Verde, vermelho e âmbar só com significado, e sempre com texto ou sinal junto.
- Dado simulado leva selo SIM ou o texto "ilustrativo". Não invente métrica, cliente ou resultado.
- Números em mono com `tabular-nums`; coluna numérica alinhada à direita.
- Sem travessão longo nem meia-risca em nenhum texto.
- Cor em canvas vem de `xc.color('--token')`, nunca de `getPropertyValue`.
- Movimento respeita `prefers-reduced-motion`.

## Conferir antes de entregar

1. Capture a tela em 1440 e 390 px, no tema escuro e no claro se houver os dois, e olhe as imagens.
2. Confirme: sem rolagem horizontal da página, sem texto cortado ou sobreposto, menu do celular utilizável.
3. Navegue com Tab: foco visível em tudo, link de pular conteúdo funcionando.
4. Procure cor crua no CSS da página: `grep -nE '#[0-9a-fA-F]{3,8}|rgba?\(' pagina.css` deve voltar vazio.
5. Confirme que fontes e CSS carregaram, sem erro no console.
