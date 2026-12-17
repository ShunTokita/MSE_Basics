#!/usr/bin/env python3
"""材料工学基礎：教科書（Callister）を読むための解説と用語集のビルド。
src/site.yaml（章の一覧）・src/chapters/<章>/toc.yaml・sections/<節id>.md・src/terms.yaml から
docs/index.html を作る。toc.yaml の無い章は「準備中」になる。
大学院講義（MC_Advanced_Interface_Eng）の Web 資料の仕組みを移植したもの。
使い方: python3 build.py   （docs/ に index.html・icons/ ができる）
"""
import html, json, re, shutil, subprocess, sys
from pathlib import Path
import yaml

ROOT = Path(__file__).resolve().parent
SRC, DIST = ROOT / 'src', ROOT / 'docs'
site = yaml.safe_load((SRC / 'site.yaml').read_text(encoding='utf-8'))
tdoc = yaml.safe_load((SRC / 'terms.yaml').read_text(encoding='utf-8'))
GROUPS, TERMS = tdoc['groups'], tdoc['terms']
TOOLS = site.get('tools', {})
CHS = site['chapters']; CH0 = CHS[0]['id']
CHTITLE = {c['id']: f"第{c['num']}章　{c['title']}" for c in CHS}
problems = []

# ---------------------------------------------------------------- table of contents
def sec_id(sec):
    return re.split(r'[–-]', sec)[0].strip().replace('.', '-')

TOC, items = {}, {}   # 章ごとの目次と (id, §, 見出し, グループ)
for C in CHS:
    p = SRC / 'chapters' / C['id'] / 'toc.yaml'
    C['ready'] = p.exists()
    if not p.exists(): continue
    TOC[C['id']] = yaml.safe_load(p.read_text(encoding='utf-8'))
    items[C['id']], seen_id = [], set()
    for g in TOC[C['id']]['groups']:
        for it in g['items']:
            sec, title = it[0], it[1]
            sid = it[2] if len(it) > 2 else sec_id(sec)
            if sid in seen_id: problems.append(f'節idの重複: {C["id"]}/{sid}')
            seen_id.add(sid)
            items[C['id']].append((sid, sec, title, g['name']))
ITEM = {f'{c}-{sid}': (sec, t) for c, its in items.items() for sid, sec, t, _ in its}
def secfile(c, sid): return SRC / 'chapters' / c / 'sections' / f'{sid}.md'
CUR = CH0   # 本文を処理中の章（[[#8-5b|…]] の解決に使う）

# ---------------------------------------------------------------- auto link
alias = []
for tid, t in TERMS.items():
    for a in set(t.get('aliases', [])) | {t['name']}:
        alias.append((a, tid))
alias.sort(key=lambda x: -len(x[0]))
seen = {}
for a, tid in alias:
    if a in seen and seen[a] != tid: problems.append(f'別名の重複: {a} ({seen[a]}, {tid})')
    seen[a] = tid
def _pat(a):
    e = re.escape(html.escape(a, quote=False))
    if re.match(r'[A-Za-z0-9]', a): e = r'(?<![A-Za-z0-9])' + e
    if re.search(r'[A-Za-z0-9]$', a): e = e + r'(?![A-Za-z0-9])'
    return e
ALIAS_RE = re.compile('|'.join(f'(?P<a{i}>{_pat(a)})' for i, (a, _) in enumerate(alias)))
ALIAS_ID = {f'a{i}': tid for i, (_, tid) in enumerate(alias)}

def klink(text, tid):
    return f'<a class="k" data-t="{tid}" href="#t-{tid}">{text}</a>'

def autolink(esc, exclude=None):
    def rep(m):
        tid = ALIAS_ID[m.lastgroup]
        return m.group(0) if tid == exclude else klink(m.group(0), tid)
    return ALIAS_RE.sub(rep, esc)

MATH = []
def mathph(tex, disp):
    MATH.append((tex, disp)); return f'\x00M{len(MATH)-1}\x00'

INLINE = re.compile(r'\$([^$]+)\$|\[\[#((?:ch\d+/)?[\w-]+)\|([^\]]+)\]\]|\[\[(\w+)\|([^\]]+)\]\]|\*\*(.+?)\*\*|\*([^*\s][^*]*?)\*')
def inline(s, exclude=None):
    out, pos = [], 0
    for m in INLINE.finditer(s):
        out.append(autolink(html.escape(s[pos:m.start()], quote=False), exclude))
        if m.group(1):
            out.append(mathph(m.group(1), False))
        elif m.group(2):
            c, _, sid = m.group(2).rpartition('/'); c = c or CUR
            if f'{c}-{sid}' not in ITEM: problems.append(f'節がない: {c}/{sid}')
            out.append(f'<a class="sl" href="#{c}/{sid}">{html.escape(m.group(3))}</a>')
        elif m.group(4):
            if m.group(4) not in TERMS: problems.append(f'用語がない: {m.group(4)}')
            out.append(klink(html.escape(m.group(5)), m.group(4)))
        elif m.group(6): out.append(f'<strong>{inline(m.group(6), exclude)}</strong>')
        elif m.group(7): out.append(f'<i>{html.escape(m.group(7))}</i>')
        pos = m.end()
    out.append(autolink(html.escape(s[pos:], quote=False), exclude))
    return ''.join(out)

def cjk(s):
    s = ' '.join(s.split())
    s = re.sub(r'(?<=[^\x00-\x7F]) (?=[^\x00-\x7F])', '', s)
    return re.sub(r'(?<=[。、）」]) ', '', s)

def plain(s):
    s = re.sub(r'\$([^$]+)\$', lambda m: re.sub(r'\\mathrm|[\\{}_^]', '', m.group(1)), s)
    s = re.sub(r'\[\[#?[\w/-]+\|([^\]]+)\]\]', r'\1', s)
    return re.sub(r'\*', '', s)

# ---------------------------------------------------------------- 「教科書を開こう」
TB = {'図': ('Figure', 'fig'), '表': ('Table', 'tab'), '例題': ('Example Problem', 'ex'),
      '確認': ('Concept Check', 'cc'), '式': ('Equation', 'eq'), '節': ('Section', 'sec')}
def tb_block(lines):
    rows, txt = [], []
    for l in lines:
        head, _, what = l[len('::tb'):].partition('|')
        kind, _, no = head.strip().partition(' ')
        if kind not in TB: problems.append(f'教科書の参照の種類が不明: {l}'); continue
        en, cls = TB[kind]
        what = what.strip()
        rows.append(f'<li class="tb-{cls}"><span class="tbk">{html.escape(kind)}</span>'
                    f'<b class="tbn">{html.escape(en)} {html.escape(no.strip())}</b>'
                    f'<span class="tbw">{inline(what)}</span></li>')
        txt.append(f'{en} {no} {plain(what)}')
    return (f'<aside class="tbook"><p class="tbh"><span class="tbi" aria-hidden="true"></span>教科書を開こう</p>'
            f'<ul>{"".join(rows)}</ul></aside>'), txt

# ---------------------------------------------------------------- blocks
def render_md(md):
    blocks, plain_txt = [], []
    for p in re.split(r'\n\s*\n', md.strip()):
        lines = p.strip().split('\n')
        head = lines[0]
        if all(l.startswith('::tb') for l in lines):
            b, t = tb_block(lines); blocks.append(b); plain_txt += t
        elif head.startswith('::table'):
            note = head.split('|', 1)[1].strip() if '|' in head else ''
            rows = [[c.strip() for c in l.split('|')] for l in lines[1:]]
            th = ''.join(f'<th>{inline(c)}</th>' for c in rows[0])
            tb = ''.join('<tr>' + ''.join(f'<td>{inline(c)}</td>' for c in r) + '</tr>' for r in rows[1:])
            blocks.append(f'<div class="scroll"><table><thead><tr>{th}</tr></thead><tbody>{tb}</tbody></table></div>'
                          + (f'<p class="note">{html.escape(note)}</p>' if note else ''))
            plain_txt += [' '.join(r) for r in rows]
        elif head.startswith('::math'):
            blocks.append('<div class="math">' + ''.join(mathph(l.strip(), True) for l in lines[1:] if l.strip()) + '</div>')
        elif head.startswith('::tool'):
            t = TOOLS[head.split()[1]]
            blocks.append(f'<p><a class="btn" href="{t["url"]}" target="_blank" rel="noopener">{html.escape(t["name"])}を開く ↗</a></p>')
        elif all(l.startswith('- ') for l in lines):
            blocks.append('<ul>' + ''.join(f'<li>{inline(l[2:])}</li>' for l in lines) + '</ul>')
            plain_txt += [plain(l[2:]) for l in lines]
        else:
            txt = cjk(' '.join(l.strip() for l in lines))
            blocks.append(f'<p>{inline(txt)}</p>'); plain_txt.append(plain(txt))
    return '\n'.join(blocks), ' '.join(plain_txt)

# ---------------------------------------------------------------- sections html
sec_html, search_sec, toc_html = [], [], []
for C in CHS:
    c = CUR = C['id']
    sec_html.append(f'<div class="lec" data-l="{c}" hidden><div class="chap"><p class="chno">第{C["num"]}章</p>'
                    f'<h2>{html.escape(C["title"])}<small>{html.escape(C["en"])}</small></h2>')
    toc_html.append(f'<ul class="tree" data-l="{c}" hidden>')
    if not C['ready']:
        sec_html.append('<p class="stub">この章の解説は準備中です。</p></div></div>')
        toc_html.append('<li class="tg">準備中</li></ul>'); continue
    aim = TOC[c].get('aim')
    if aim: sec_html.append(f'<div class="aim"><p class="aimh">この章のねらい</p><p>{inline(cjk(aim))}</p></div>')
    cur_g = None
    for sid, sec, title, g in items[c]:
        if g and g != cur_g:
            sec_html.append(f'<p class="grp">{html.escape(g)}</p>'); cur_g = g
        f = secfile(c, sid)
        if f.exists():
            body, ptxt = render_md(f.read_text(encoding='utf-8')); cls = 'sec'
        else:
            body, ptxt, cls = '<p class="stub">本文は準備中です。</p>', '', 'sec stub'
        sec_html.append(f'<section id="{c}-{sid}" class="{cls}"><h3><span class="no">{"教科書 §" + html.escape(sec) if sec[:1].isdigit() else html.escape(sec)}</span>{html.escape(title)}</h3>{body}</section>')
        search_sec.append({'id': f'{c}-{sid}', 'href': f'{c}/{sid}', 'lec': c, 'title': title, 'text': ptxt, 'ready': f.exists()})
    sec_html.append('</div></div>')
    cur_g = None
    for sid, sec, title, g in items[c]:
        if g and g != cur_g:
            if cur_g is not None: toc_html.append('</ul></li>')
            toc_html.append(f'<li class="tc"><span>{html.escape(g)}</span><ul>'); cur_g = g
        ready = secfile(c, sid).exists()
        toc_html.append(f'<li><a href="#{c}/{sid}" data-s="{c}-{sid}" class="{"" if ready else "dim"}"><span class="n">{html.escape(sec)}</span>{html.escape(title)}</a></li>')
    toc_html.append('</ul></li></ul>')

# ---------------------------------------------------------------- term data
KIND = {'A': '本文で説明あり', 'B': '本文では名前のみ', 'C': '前提知識'}
tjs = {}
for tid, t in TERMS.items():
    for r in t.get('rel', []):
        if r not in TERMS: problems.append(f'{tid}: 関連語がない {r}')
    secd = t.get('sec', {}) or {}
    for c, sids in secd.items():
        if c not in CHTITLE: problems.append(f'{tid}: 章がない {c}')
        for s in sids:
            if TOC.get(c) is not None and f'{c}-{s}' not in ITEM: problems.append(f'{tid}: 節がない {c}/{s}')
    k = t['kind']
    tjs[tid] = {
        'name': t['name'], 'en': t.get('en', ''), 'kind': k, 'kindName': KIND[k],
        'kindBy': {c: [k, KIND[k]] for c in secd}, 'lecs': list(secd),
        'group': t['group'], 'def': inline(cjk(t['def']), exclude=tid),
        'sec': [{'id': f'{c}-{s}', 'href': f'{c}/{s}', 'lec': c, 'no': ITEM.get(f'{c}-{s}', ('?', ''))[0],
                 'title': ITEM.get(f'{c}-{s}', ('', '?'))[1], 'ready': secfile(c, s).exists()}
                for c, sids in secd.items() for s in sids],
        'rel': t.get('rel', []), 'refs': [],
        'tools': [TOOLS[x] for x in t.get('tools', [])],
        'alias': sorted(set(t.get('aliases', [])) - {t['name']}),
        'plain': plain(cjk(t['def'])),
    }
for tid, t in tjs.items():   # 関連は対称にそろえる（マップの線と「関連する用語」）
    for r in t['rel']:
        if r in tjs and tid not in tjs[r]['rel']: tjs[r]['rel'].append(tid)

data = {'terms': tjs, 'groups': GROUPS, 'secs': search_sec,
        'lecs': [{'id': C['id'], 'title': CHTITLE[C['id']], 'ready': C['ready']} for C in CHS]}

# ---------------------------------------------------------------- write
if MATH:
    r = subprocess.run(['node', str(ROOT / 'katex_render.js')], input=json.dumps(MATH), capture_output=True, text=True, cwd=ROOT)
    MR = json.loads(r.stdout)
    for i, m in enumerate(MR):
        if m.startswith('ERR:'): problems.append(f'式の誤り: {MATH[i][0]} {m}')
    def unph(x): return re.sub('\x00M(\\d+)\x00', lambda m: MR[int(m.group(1))], x)
    sec_html = [unph(x) for x in sec_html]
    for t in tjs.values(): t['def'] = unph(t['def'])
tpl = (ROOT / 'template.html').read_text(encoding='utf-8')
# LABolic のドット絵（pixel/ 以下）を data URI にしてページに埋め込む。小さいので別ファイルにしない
import base64
PIX = {f'{p.parent.name}/{p.stem}': 'data:image/png;base64,' + base64.b64encode(p.read_bytes()).decode()
       for p in sorted((ROOT / 'pixel').glob('*/*.png'))}
out = (tpl.replace('/*DATA*/', 'const DATA=' + json.dumps(data, ensure_ascii=False).replace('</', '<\\/') + ';')
          .replace('/*PIX*/', 'const PIX=' + json.dumps(PIX) + ';')
          .replace('<!--TOC-->', '\n'.join(toc_html))
          .replace('<!--SECTIONS-->', '\n'.join(sec_html))
          .replace('{{TITLE}}', html.escape(site['title']))
          .replace('{{SUBTITLE}}', html.escape(site['subtitle']))
          .replace('{{BOOK}}', html.escape(site['book'])))
DIST.mkdir(exist_ok=True)
(DIST / 'index.html').write_text(out, encoding='utf-8')
if (DIST / 'icons').exists(): shutil.rmtree(DIST / 'icons')
shutil.copytree(ROOT / 'icons', DIST / 'icons', ignore=shutil.ignore_patterns('*.py'))
shutil.copy(SRC / 'manifest.webmanifest', DIST / 'manifest.webmanifest')
print(f'用語 {len(tjs)}、章 {sum(C["ready"] for C in CHS)}/{len(CHS)}、節 {len(search_sec)}（本文あり {sum(s["ready"] for s in search_sec)}）')
for p in problems: print('！', p)
sys.exit(1 if problems else 0)
