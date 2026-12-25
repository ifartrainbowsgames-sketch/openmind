"""Turns the old Spriglet notes (.md) into the small print pages of the wiki, word for word.

    python docs/spriglet/wiki/tools/notes_to_pages.py            write all pages and check that no word got lost
    python docs/spriglet/wiki/tools/notes_to_pages.py --check    only check

Needs markdown-it-py. Only for as long as the notes exist: afterwards the pages in details/ are the originals.
"""
import html, os, re, sys
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
from markdown_it import MarkdownIt

WIKI = Path(__file__).resolve().parents[1]
ROOT = WIKI.parents[2]
D, S = 'docs/spriglet/', 'spriglet/'

NOW, KIT, SERVER, OLD = 'Rules that count today', 'Frog kit, scripts and pictures', 'Server', 'Older plans'
# page name, note, group, title in the wiki, one line about it
NOTES = [
    ('game-rules', D + 'game-rules-v2.md', NOW, 'The rulebook', 'All rules of the game. It wins over every other note'),
    ('decision-log', D + 'decision-log.md', NOW, 'Decision log, full text', 'D-001 to D-029, word for word'),
    ('economy', D + 'genetics/pre-alpha-economy.md', NOW, 'Coins and frogs over 26 weeks', 'The calculation behind the prices'),
    ('pre-alpha-spec', D + 'pre-alpha-spec.md', NOW, 'The first test, exact', 'Looks, stages, trust and parts of the frog'),
    ('world-mindmap', D + 'world-mindmap.md', NOW, 'Mind map', 'Everything in the world of Spriglet, decided and ideas'),
    ('behavior-map', D + 'behavior-map.md', NOW, 'What he does and when', 'Moods, movements and signs'),
    ('mesh-kit', S + 'art/alpha/MANIFEST.md', KIT, 'The mesh kit', 'Parts, faces, pictures, sizes, upload'),
    ('scripts-readme', S + 'lsl/alpha/README.md', KIT, 'Building with the scripts', 'Every object step by step, permissions, messages'),
    ('visual-direction', D + 'visual-direction.md', OLD, 'First style guide', 'Shapes and colors of the first model. The chibi style came later'),
    ('server-readme', S + 'cloud/README.md', SERVER, 'Running the server', 'Settings, going online, first steps. Keep on this PC'),
    ('server-protocol', S + 'cloud/PROTOCOL.md', SERVER, 'What scripts and server say', 'Every request and every answer'),
    ('runbook', S + 'docs/RUNBOOK.md', SERVER, 'Runbook of the first server', 'What to do when something breaks. Older server. Keep on this PC'),
    ('threat-model', S + 'docs/THREAT-MODEL.md', SERVER, 'What could be attacked', 'Risks and what protects against them. Older server. Keep on this PC'),
    ('build-plan', D + 'build-plan.md', OLD, 'Build plan', 'The plan with animesh. Replaced'),
    ('family-trust-plan', D + 'family-trust-plan.md', OLD, 'Trust, talking and family plan', 'The first plan. The rulebook replaces parts of it'),
    ('product-requirements', D + 'product-requirements.md', OLD, 'First product plan', 'The small first version without babies'),
    ('ai-team-charter', D + 'ai-team-charter.md', OLD, 'The AI team', 'Who did what at the start'),
    ('3d-production-spec', D + '3d-production-spec.md', OLD, 'First 3D plan', 'The model with four parts'),
    ('gate-0-spike', D + 'gate-0-spike.md', OLD, 'First test plan', 'The test of moving parts, never run'),
    ('genetics-readme', D + 'genetics/README.md', OLD, 'Genetics, version 1', 'Six traits. The new server has ten'),
    ('breeding-rules-v1', D + 'genetics/rules/BREEDING-AND-ECONOMY-RULES.md', OLD, 'Breeding rules, version 1', 'Exact rules for the six traits'),
    ('dominance-table', D + 'genetics/registry/DOMINANCE-TABLE.md', OLD, 'Which version is stronger, version 1', 'Tables for the six traits'),
    ('simulation-report', D + 'genetics/reports/SIMULATION-REPORT.md', OLD, 'Population report, version 1', 'How many frogs there would be'),
    ('qa-matrix', D + 'genetics/QA-RELEASE-MATRIX.md', OLD, 'Test list, version 1', 'What has to pass before a release'),
    ('old-server-readme', S + 'README.md', OLD, 'First server', 'The server before Cloudflare'),
    ('old-architecture', S + 'docs/ARCHITECTURE.md', OLD, 'How the first server works', 'Who decides what, with diagrams'),
    ('old-protocol', S + 'docs/PROTOCOL.md', OLD, 'Protocol, version 1', 'Requests of the first server'),
    ('old-art-readme', S + 'art/README.md', OLD, 'First 3D package', 'On hold, replaced by the mesh kit'),
    ('old-art-charter', S + 'art/EXECUTION_CHARTER.md', OLD, '3D work plan', 'Open questions of the first model'),
    ('old-handoff', S + 'art/export/gate0/HANDOFF.md', OLD, 'Handover of the first test files', 'On hold'),
    ('old-motion-tables', S + 'art/motion/motion_tables.v1.md', OLD, 'Movement tables', 'Hop, blink and breathe in numbers'),
    ('old-validation', S + 'art/reports/validation_report.md', OLD, 'Check of the first 3D package', '350 checks pass, 48 fail'),
    ('old-gate0-scripts', S + 'lsl/gate0/README.md', OLD, 'Scripts of the first test', 'Only for the test of moving parts'),
]
PARTLY = {'pre-alpha-spec', 'behavior-map'}
PRIVATE = {'server-readme', 'runbook', 'threat-model'}
BY_FILE = {(ROOT / f).resolve(): name for name, f, *_ in NOTES}
MD = MarkdownIt('commonmark', {'html': True}).enable('table')


def slug(text, used):
    s = re.sub(r'[^\w\- ]', '', text.lower()).strip().replace(' ', '-') or 'part'
    n, out = 1, s
    while out in used: out = f'{s}-{n}'; n += 1
    used.add(out)
    return out


def note_for(target, src):
    """The wiki page for a path or file name of a note, seen from src."""
    if not target.endswith('.md'): return None
    for base in (src.parent, ROOT, ROOT / 'spriglet', ROOT / 'docs/spriglet'):
        hit = BY_FILE.get((base / target).resolve())
        if hit: return hit
    ends = [n for p, n in BY_FILE.items() if p.as_posix().endswith('/' + target.lstrip('./'))]
    return ends[0] if len(ends) == 1 else None


def link(href, src):
    if re.match(r'[a-z]+:|#', href): return href
    path, _, part = href.partition('#')
    page = note_for(path, src)
    if page: return page + '.html' + ('#' + part if part else '')
    return os.path.relpath((src.parent / path).resolve(), WIKI / 'details').replace('\\', '/') + ('#' + part if part else '')


def plain(inline):
    return ''.join(t.content for t in inline.children if t.type in ('text', 'code_inline'))


def whole_tables(text):
    """A | inside `code` would end the table cell and cut the row off."""
    def row(line):
        if not line.startswith('|'): return line
        return re.sub(r'`[^`]+`', lambda m: re.sub(r'(?<!\\)\|', r'\\|', m[0]), line)
    return '\n'.join(map(row, text.split('\n')))


def convert(name, file, group, title, about):
    src = ROOT / file
    tokens, used, toc, pics = MD.parse(whole_tables(src.read_text('utf-8'))), set(), [], 0
    for i, t in enumerate(tokens):
        if t.type == 'heading_open':
            text = plain(tokens[i + 1]); t.attrSet('id', slug(text, used))
            if t.tag == 'h2': toc.append((t.attrGet('id'), text))
        if t.type == 'inline':
            deep, out = 0, []
            for c in t.children:
                if c.type == 'link_open': deep += 1; c.attrSet('href', link(c.attrGet('href'), src))
                if c.type == 'link_close': deep -= 1
                page = note_for(c.content.split('#')[0], src) if c.type == 'code_inline' and not deep else None
                if page and page != name:
                    a, z = type(c)('html_inline', '', 0), type(c)('html_inline', '', 0)
                    a.content, z.content = f'<a href="{page}.html">', '</a>'
                    out += [a, c, z]
                else: out.append(c)
            t.children = out
    body = MD.renderer.render(tokens, MD.options, {})
    body = re.sub(r'<!--.*?-->\s*', lambda m: '<p>' + html.escape(m[0].strip()[4:-3].strip()) + '</p>\n', body, flags=re.S)
    body = body.replace('<table>', '<div class="scroll"><table>').replace('</table>', '</table></div>')
    body = re.sub(r'<(t[hd]) style="text-align:right">', r'<\1 class="n">', body)

    def diagram(m):
        nonlocal pics
        pics += 1
        pic = f'{name}-{pics}.svg'
        return (f'<figure class="diagram"><img src="../pictures/{pic}" alt="Diagram, its text is below"></figure>\n'
                f'<details class="toc"><summary>The diagram as text</summary><pre><code>{m[1]}</code></pre></details>')
    body = re.sub(r'<pre><code class="language-mermaid">(.*?)</code></pre>', diagram, body, flags=re.S)
    first = re.search(r'<h1[^>]*>.*?</h1>\s*', body, re.S)
    body = body[:first.start()] + body[first.end():]
    own = re.sub(r'<[^>]+>', '', first[0]).strip()
    note = ''
    if group == OLD: note += '<p class="note"><strong>Older plan.</strong> Where it says something else, the <a href="game-rules.html">rulebook</a> is right.</p>\n'
    if name in PARTLY: note += '<p class="note">Newer rules are in the <a href="game-rules.html">rulebook</a>. Where the two differ, the rulebook is right.</p>\n'
    if name in PRIVATE: note += '<p class="note"><strong>Keep this page on this PC.</strong> It is about running and protecting the server.</p>\n'
    if len(toc) > 3:
        note += '<details class="toc"><summary>On this page</summary><ul>' + ''.join(f'<li><a href="#{a}">{html.escape(b)}</a></li>' for a, b in toc) + '</ul></details>\n'
    page = SHELL.format(slug='details/' + name, title=html.escape(title), words='', body=(
        f'<h1>{html.escape(title)}</h1>\n<p>{html.escape(about)}. Back to the <a href="index.html">small print</a>.</p>\n{note}'
        f'<p><small>Note “{own}”, {file}</small></p>\n{body.strip()}'))
    (WIKI / 'details' / (name + '.html')).write_text(page, 'utf-8', newline='\n')


SHELL = '''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="keywords" content="{words}">
<link rel="stylesheet" href="../assets/wiki.css">
</head>
<body data-page="{slug}">
<main>
<article class="sheet">
{body}
</article>
</main>
<script src="../assets/wiki.js"></script>
</body>
</html>
'''


def overview():
    out = ['<h1>Small print</h1>', '<p class="lead">All exact rules, numbers, codes and reports. You never have to read this. Claude and the scripts do.</p>']
    for g in (NOW, KIT, SERVER, OLD):
        out.append(f'<h2 id="{re.sub("[^a-z]+", "-", g.lower())}">{g}</h2>\n<ul class="links">')
        out += [f'<li><a href="{n}.html">{html.escape(t)}</a><span>{html.escape(a)}</span></li>' for n, _, gg, t, a in NOTES if gg == g]
        out.append('</ul>')
    (WIKI / 'details/index.html').write_text(SHELL.format(slug='details/index', title='Small print', words='details exact notes', body='\n'.join(out)), 'utf-8', newline='\n')


class Text(HTMLParser):
    def __init__(self): super().__init__(); self.out = []; self.off = 0; self.lists = []
    def handle_starttag(self, tag, attrs):
        if tag in ('ol', 'ul'): self.lists.append(int(dict(attrs).get('start') or 1) if tag == 'ol' else None)
        if tag == 'li' and self.lists[-1] is not None:                  # the browser draws the number of a list
            self.out.append(f' {self.lists[-1]} '); self.lists[-1] += 1
        if tag in ('script', 'style', 'title'): self.off += 1
        self.out += [' '] + [v for k, v in attrs if k in ('href', 'id') and v and tag == 'a'] + [' '] if tag != 'code' else []
    def handle_endtag(self, tag):
        if tag in ('ol', 'ul'): self.lists.pop()
        if tag in ('script', 'style', 'title'): self.off -= 1
    def handle_data(self, d):
        if not self.off: self.out.append(d)


def words(s): return Counter(re.findall(r'[^\W_]+', s))


def check():
    """Counts every word and number of the raw note and of its page, without looking at how the page was made."""
    bad = total = 0
    for name, file, *_ in NOTES:
        raw = (ROOT / file).read_text('utf-8')
        raw = re.sub(r'\]\((?!https?:)[^)\s]*\)', ']', raw)             # addresses of links to other notes change
        raw = re.sub(r'^\s*```\w*\s*$', '', raw, flags=re.M)            # the name of a code language is not text
        raw = html.unescape(re.sub(r'<br/?>', ' ', raw))
        p = Text(); p.feed((WIKI / 'details' / (name + '.html')).read_text('utf-8'))
        page = words(re.sub(r'<br/?>', ' ', ''.join(p.out)))
        want = words(raw); lost = want - page; total += sum(want.values())
        if lost: bad += 1; print('LOST', name, dict(list(lost.items())[:12]))
    print(f'{len(NOTES)} notes, {total} words and numbers, {bad} pages with something missing')
    return bad


if __name__ == '__main__':
    found = {p.resolve() for d in ('docs/spriglet', 'spriglet') for p in (ROOT / d).rglob('*.md') if 'node_modules' not in p.parts}
    if found - set(BY_FILE): sys.exit(f'No page planned for: {[str(p) for p in found - set(BY_FILE)]}')
    if '--check' not in sys.argv:
        for n in NOTES: convert(*n)
        overview()
    sys.exit(1 if check() else 0)
