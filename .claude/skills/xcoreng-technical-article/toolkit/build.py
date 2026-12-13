import re, html, markdown, sys

src = open('/home/user/hft/article.md', encoding='utf-8').read()
caps = {}
for line in open('/home/user/hft/figure-captions.md', encoding='utf-8'):
    if ':' in line:
        k, v = line.split(':', 1)
        caps[k.strip()] = v.strip()

# split off references and author
body, rest = src.split('## References', 1)
refs_md, author_md = rest.split('## About the author', 1)

# figures
def fig(m):
    fid = m.group(1)
    cap = caps.get(fid, '')
    num, _, text = cap.partition('. ')
    return (f'\n<figure id="fig-{fid}"><img src="img/{fid}.jpg" alt="{html.escape(text)}" loading="lazy" width="3200" height="1800">'
            f'<figcaption><b>{html.escape(num)}.</b> {html.escape(text)}</figcaption></figure>\n')
body = re.sub(r'^\{\{FIG:(\w+)\}\}\s*$', fig, body, flags=re.M)

md = markdown.Markdown(extensions=['tables', 'fenced_code', 'toc', 'sane_lists'], extension_configs={'toc': {'permalink': False}})
h = md.convert(body)

# lead paragraph (first <p><em>…</em></p>)
h = re.sub(r'^<p><em>(.*?)</em></p>', r'<p class="lead">\1</p>', h, count=1, flags=re.S)

# callouts
kinds = {'In practice': 'prac', 'Caution': 'warn', 'For the executive': 'exec', 'Quick math': 'math'}
def callout(m):
    inner = m.group(1).strip()
    mm = re.match(r'<p><strong>(.*?):</strong>\s*(.*)</p>$', inner, re.S)
    if not mm:
        return m.group(0)
    label, txt = mm.group(1), mm.group(2)
    if txt[:1].islower(): txt = txt[0].upper() + txt[1:]
    k = kinds.get(label, 'prac')
    return f'<aside class="note {k}"><span class="nl">{label}</span><p>{txt}</p></aside>'
h = re.sub(r'<blockquote>\s*(.*?)\s*</blockquote>', callout, h, flags=re.S)

# journey blocks as 2x2 cards
def blk(m):
    head, ul = m.group(1), m.group(2)
    items = re.findall(r'<li><strong>(.*?):</strong>\s*(.*?)</li>', ul, re.S)
    cells = ''.join(f'<div class="bi"><span>{a}</span><p>{b[:1].upper() + b[1:]}</p></div>' for a, b in items)
    num = re.search(r'Block (\d)', head).group(1)
    head = head.replace('<h3 ', f'<h3 data-n="{num}" class="bh" ', 1)
    return f'{head}<div class="blk">{cells}</div>'
h = re.sub(r'(<h3 id="block-\d[^"]*">.*?</h3>)\s*<ul>(.*?)</ul>', blk, h, flags=re.S)

# tables scroll wrapper
h = h.replace('<table>', '<div class="scroll tbl"><table>').replace('</table>', '</table></div>')

# citations outside <pre>
parts = re.split(r'(<pre>.*?</pre>)', h, flags=re.S)
for i, p in enumerate(parts):
    if not p.startswith('<pre>'):
        parts[i] = re.sub(r'\[(\d{1,2})\](?!\()', r'<a class="cite" href="#ref-\1">[\1]</a>', p)
h = ''.join(parts)

# code block copy
h = h.replace('<pre><code class="language-systemverilog">', '<div class="code"><div class="codebar"><span>strategy_trigger.sv · SystemVerilog</span><button type="button" class="copy">Copy</button></div><pre><code class="language-systemverilog">')
h = h.replace('</code></pre>', '</code></pre></div>')

# glossary styling
h = re.sub(r'(<h2 id="glossary">Glossary</h2>)(.*)$', lambda m: m.group(1) + '<div class="gloss">' + m.group(2) + '</div>', h, flags=re.S)

# references
items = []
for line in refs_md.strip().splitlines():
    m = re.match(r'\[(\d+)\]\s*(.*)', line.strip())
    if not m:
        continue
    n, t = m.groups()
    t = html.escape(t)
    t = re.sub(r'\*(.+?)\*', r'<i>\1</i>', t)
    t = re.sub(r'(https?://\S+?)([.,;]?)(?=\s|$)', lambda u: f'<a href="{u.group(1)}" rel="noopener">{u.group(1)}</a>{u.group(2)}', t)
    items.append(f'<li id="ref-{n}"><span class="rn">[{n}]</span><span>{t}</span></li>')
refs_html = '<section class="refs"><h2 id="references">References</h2><ol>' + ''.join(items) + '</ol></section>'

author_html = markdown.markdown(author_md.strip())

# nav
nav = []
for m in re.finditer(r'<h2 id="([^"]+)">(.*?)</h2>', h):
    label = re.sub(r'<.*?>', '', m.group(2))
    label = re.sub(r'^\d+\.\s*', '', label).split(':')[0]
    nav.append(f'<a href="#{m.group(1)}">{label}</a>')
nav.append('<a href="#references">References</a>')
nav_html = ''.join(nav)

words = len(re.sub(r'<.*?>', ' ', h).split())
mins = round(words / 230)

tpl = open('/home/user/hft/template.html', encoding='utf-8').read()
out = (tpl.replace('{{BODY}}', h).replace('{{REFS}}', refs_html).replace('{{AUTHOR}}', author_html)
          .replace('{{NAV}}', nav_html).replace('{{MINS}}', str(mins)))
open('/home/user/hft/site/index.html', 'w', encoding='utf-8').write(out)
print('ok', words, 'words', mins, 'min', len(items), 'refs', h.count('<figure'), 'figures', h.count('class="note'), 'notes')
