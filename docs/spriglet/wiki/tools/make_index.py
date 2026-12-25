"""Makes the search index of the wiki and checks every page. Run it after every change:

    python docs/spriglet/wiki/tools/make_index.py

Only the Python standard library. Exit code 1 if something is wrong.
"""
import json, re, sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote

WIKI = Path(__file__).resolve().parents[1]
SKIP = {'script', 'style', 'svg'}
VOID = {'meta', 'link', 'img', 'br', 'hr', 'input'}
BLOCK = {'p', 'li', 'td', 'th', 'tr', 'h1', 'h2', 'h3', 'h4', 'figcaption', 'pre', 'summary', 'div', 'dt', 'dd', 'caption'}


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.title = self.words = self.slug = ''
        self.ids, self.links, self.pics, self.wrong, self.stack = set(), [], [], [], []
        self.parts = [['', '', []]]            # id, heading, text
        self.h1 = 0

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag not in VOID: self.stack.append(tag)
        if a.get('id'):
            if a['id'] in self.ids: self.wrong.append(f'id "{a["id"]}" twice')
            self.ids.add(a['id'])
        if tag == 'body': self.slug = a.get('data-page', '')
        if tag == 'h1': self.h1 += 1
        if tag == 'meta' and a.get('name') == 'keywords': self.words = a.get('content', '')
        if tag == 'a' and a.get('href'): self.links.append(a['href'])
        if tag == 'link': self.links.append(a['href'])
        if tag == 'script' and a.get('src'): self.links.append(a['src'])
        if tag == 'img':
            self.pics.append(a['src']); self.links.append(a['src'])
            if 'alt' not in a: self.wrong.append(f'{a["src"]} has no description')
            elif a['alt']: self.parts[-1][2].append(' ')
        if tag in ('h2', 'h3') and a.get('id'): self.parts.append([a['id'], '', []])
        if tag in BLOCK: self.parts[-1][2].append(' ')

    def handle_endtag(self, tag):
        if tag in VOID: return
        if not self.stack or self.stack[-1] != tag: self.wrong.append(f'</{tag}> does not fit, open: {self.stack[-3:]}')
        else: self.stack.pop()
        if tag in BLOCK: self.parts[-1][2].append(' ')

    def handle_data(self, d):
        if SKIP & set(self.stack): return
        if 'title' in self.stack: self.title += d; return
        if 'main' not in self.stack or 'h1' in self.stack: return
        if self.stack and any(t in self.stack for t in ('h2', 'h3')) and self.parts[-1][0]: self.parts[-1][1] += d
        else: self.parts[-1][2].append(d)


def main():
    pages, wrong, index = {}, [], []
    for f in sorted(WIKI.rglob('*.html')):
        p = Page(); p.feed(f.read_text('utf-8')); p.close()
        name = f.relative_to(WIKI).with_suffix('').as_posix()
        pages[f.resolve()] = p
        p.wrong += [] if p.slug == name else [f'data-page is "{p.slug}"']
        p.wrong += [] if p.h1 == 1 else [f'{p.h1} titles (h1)']
        small = name.startswith('details/')
        for ident, head, text in p.parts:
            text = re.sub(r'\s+', ' ', ''.join(text)).strip()
            if text or head:
                title = 'Start' if name == 'index' else p.title
                index.append([name + '.html' + ('#' + ident if ident else ''), title, head.strip(), text, p.words if not ident else '', int(small)])
    used = set()
    for f, p in pages.items():
        for href in p.links:
            if re.match(r'(https?|mailto):', href): continue
            path, _, part = href.partition('#')
            target = (f.parent / unquote(path)).resolve() if path else f
            used.add(target)
            if not target.exists(): p.wrong.append(f'{href} does not exist')
            elif part and target in pages and unquote(part) not in pages[target].ids: p.wrong.append(f'{href}: no such place on the page')
        wrong += [f'{f.relative_to(WIKI).as_posix()}: {w}' for w in p.wrong]
    menu = set(re.findall(r"\['([\w/]+)', '", (WIKI / 'assets/wiki.js').read_text('utf-8')))
    names = {f.relative_to(WIKI).with_suffix('').as_posix() for f in pages}
    wrong += [f'menu: {m} does not exist' for m in menu - names]
    wrong += [f'{n} is not in the menu' for n in names - menu if not n.startswith('details/')]
    inside = {WIKI / 'pictures/grass.webp'}
    lonely = [p.name for p in (WIKI / 'pictures').iterdir() if p.resolve() not in used and p not in inside]
    if lonely: print('Pictures that no page shows:', ', '.join(lonely))
    data = 'window.WIKI_INDEX=' + json.dumps(index, ensure_ascii=False, separators=(',', ':')).replace('</', '<\\/') + ';\n'
    (WIKI / 'assets/search-index.js').write_text(data, 'utf-8', newline='\n')
    print(f'{len(pages)} pages, {len(index)} places to find, index {len(data) // 1024} KB, {len(wrong)} problems')
    for w in wrong: print(' ', w)
    return 1 if wrong else 0


if __name__ == '__main__':
    sys.exit(main())
