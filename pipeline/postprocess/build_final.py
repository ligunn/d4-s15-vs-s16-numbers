"""Merge the corrected Notes rows with Liam's Scope / Variant / Positive-Negative work and write the
result into a copy of his workbook by editing the XML parts directly (keeps the add-in task pane,
tables, styles, other sheets byte-for-byte)."""
import csv, re, os, shutil, zipfile, collections, copy
from lxml import etree
import openpyxl

SRC = '/tmp/uw/user.xlsx'
OUT = '/tmp/work/D4_S15_vs_S16_skill_damage.xlsx'
X = '/tmp/uw/build'                       # unzipped working copy
M = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'
ns = {'m': M}

# ------------------------------------------------------------------ data
tsv = list(csv.DictReader(open('/tmp/work/Notes_numeric_corrected.tsv', encoding='utf8'),
                          delimiter='\t', quoting=csv.QUOTE_NONE))
txt_add = list(csv.DictReader(open('/tmp/work/Notes_text_additions.tsv', encoding='utf8'),
                              delimiter='\t', quoting=csv.QUOTE_NONE))
wb = openpyxl.load_workbook(SRC)
ws = wb['Notes - numeric']
H = [c.value for c in ws[1]]
his = [dict(zip(H, [c.value for c in ws[i]])) for i in range(2, ws.max_row + 1)]


def key(d):
    return (d['Class'], d['Entity'], round(float(d['S15']), 4), round(float(d['S16']), 4))


hk = {}
for d in his:
    hk.setdefault(key(d), []).append(d)

# Rows his workbook has no label for (new rows in the corrected set)
NEW_SCOPE = {
    ('Barbarian', "Sescheron's Fury", 120.0, 80.0): 'Damage',
    ('Druid', 'Aspect of Human Ingenuity', 42.5, 67.5): 'Damage',
    ('Rogue', "Pitfighter's Gull", 17.5, 52.5): 'Damage',
    ('Rogue', "Pitfighter's Gull", 8.75, 21.85): 'Duration & Area of Effect',
    ('Spiritborn', 'Aspect of Wild Claws', 0.7, 0.8): 'Damage per Stack',
    ('Warlock', 'Vanguard Shard', 30.0, 25.0): 'Damage',
    ('Warlock', 'Hand of the Worldbreaker', 320.0, 275.0): 'Damage',
}
# His "Unspecified Bonus" rows that the set/skill text resolves
SCOPE_OVERRIDE = {
    ('Barbarian', 'War Cry', 10.0, 20.0): 'Damage',                      # Mighty Roar: War Cry damage bonus +10% -> +20%
    ('Barbarian', "Sescheron's Fury", 30.0, 40.0): 'Maximum Life',      # 3-piece: 30% Maximum Life
    ('Rogue', 'Spellbound Steel', 30.0, 40.0): 'Maximum Life',          # 3-piece: Maximum Life (reworked)
}

rows = []
for d in tsv:
    k = key(d)
    h = hk.get(k)
    if h:
        h = h[0]
        scope = h['Scope']
        variant = h['Skill Variant'] or ''
        pn = h['Positive or Negative change']
    else:
        scope = NEW_SCOPE[k]
        variant = d['Skill Variant']
        pn = d['Positive or Negative change']
    if k in SCOPE_OVERRIDE:
        scope = SCOPE_OVERRIDE[k]
    if d['Entity'] == 'Double Swing' and 'Twister Variant' in d['Patch-note line']:
        variant = 'Twister Variant'
    # variant sanity: the variant named in the note line wins
    m = re.match(r"^(.+? Variant)\b", d['Patch-note line'])
    if m and variant != m.group(1) and not variant:
        variant = m.group(1)
    assert pn in ('Positive', 'Negative'), (d['Entity'], pn)
    assert scope, (d['Entity'], k)
    link = d['Linked to skill payload'].replace(', ', ',')
    rows.append(dict(cls=d['Class'], cat=d['Category'], ent=d['Entity'], scope=scope, var=variant,
                     ptr=d['Post-PTR change'], s15=float(d['S15']), s16=float(d['S16']), unit=d['Unit'],
                     pn=pn, rng=d['Range (midpoint)'], link=link, line=d['Patch-note line'], key=k))

# rows whose sign is a judgement call (value direction does not decide it) -> his yellow highlight
JUDGEMENT = {('Necromancer', 'Blood Golem Upgrade 1', 30.0, 15.0),
             ('Sorcerer', 'Firewall', 25.0, 15.0),
             ('Warlock', 'Metamorphosis', 1200.0, 1500.0)}

# ------------------------------------------------------------------ unzip
if os.path.exists(X):
    shutil.rmtree(X)
with zipfile.ZipFile(SRC) as z:
    names = z.namelist()
    z.extractall(X)

# ------------------------------------------------------------------ shared strings
sst_path = f'{X}/xl/sharedStrings.xml'
sst = etree.parse(sst_path)
sroot = sst.getroot()
sis = sroot.findall('m:si', ns)
sidx = {}
for i, si in enumerate(sis):
    if si.find('m:r', ns) is None:
        sidx.setdefault(''.join(si.itertext()), i)
n_si = len(sis)


def S(text):
    global n_si
    if text in sidx:
        return sidx[text]
    si = etree.SubElement(sroot, f'{{{M}}}si')
    t = etree.SubElement(si, f'{{{M}}}t')
    t.text = text
    if text != text.strip() or '\n' in text:
        t.set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
    sidx[text] = n_si
    n_si += 1
    return sidx[text]


# ------------------------------------------------------------------ helpers
def est_lines(text, width_chars):
    words = str(text).split(' ')
    lines, cur = 1, 0
    for w in words:
        L = len(w)
        if cur == 0:
            cur = L
        elif cur + 1 + L <= width_chars:
            cur += 1 + L
        else:
            lines += 1
            cur = L
    return lines


def num(v):
    return repr(int(v)) if float(v) == int(v) else repr(float(v))


def cell(ref, s, val=None, kind=None, f=None, cached=None):
    c = etree.Element(f'{{{M}}}c')
    c.set('r', ref)
    c.set('s', str(s))
    if f is not None:
        fe = etree.SubElement(c, f'{{{M}}}f')
        fe.text = f
        if cached == '':
            c.set('t', 'str')
            etree.SubElement(c, f'{{{M}}}v').text = ''
        else:
            etree.SubElement(c, f'{{{M}}}v').text = num(cached)
        return c
    if val is None or val == '':
        return c
    if kind == 'n':
        etree.SubElement(c, f'{{{M}}}v').text = num(val)
    else:
        c.set('t', 's')
        etree.SubElement(c, f'{{{M}}}v').text = str(S(val))
    return c


# style ids per column (from his sheet): normal / negative (orange) / flagged (yellow)
COLS = 'ABCDEFGHIJKLMNO'
NORMAL = dict(zip(COLS, [2, 2, 2, 5, 5, 2, 2, 2, 2, 17, 2, 31, 29, 5, 5]))
NEG = dict(zip(COLS, [34, 34, 34, 35, 35, 34, 34, 34, 34, 36, 34, 37, 38, 35, 35]))
FLAG = dict(zip(COLS, [39, 39, 39, 40, 40, 39, 39, 39, 39, 41, 39, 42, 43, 40, 40]))
WIDTH = {'D': 28, 'E': 18.57, 'N': 11.86, 'O': 72.43}

# ------------------------------------------------------------------ sheet5: Notes table
p5 = f'{X}/xl/worksheets/sheet5.xml'
t5 = etree.parse(p5)
sd = t5.getroot().find('m:sheetData', ns)
old_rows = sd.findall('m:row', ns)
header = old_rows[0]
for r in old_rows[1:]:
    sd.remove(r)

calc = collections.defaultdict(lambda: dict(s15=[], s16=[], d=[], x=[]))
for i, r in enumerate(rows):
    rn = i + 2
    styles = FLAG if r['key'] in JUDGEMENT else (NEG if r['pn'] == 'Negative' else NORMAL)
    delta = r['s16'] - r['s15']
    ratio = '' if r['s15'] == 0 else r['s16'] / r['s15']
    row = etree.SubElement(sd, f'{{{M}}}row')
    row.set('r', str(rn))
    row.set('spans', '1:15')
    lines = 1
    vals = {'D': r['scope'], 'E': r['var'], 'N': r['link'], 'O': r['line']}
    for col, v in vals.items():
        if v:
            lines = max(lines, est_lines(v, WIDTH[col] * 1.1))
    if lines > 1:
        base = 14.25 if (styles is NEG) else 12.75
        row.set('ht', repr(lines * base))
    row.set('{http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac}dyDescent', '0.25')
    spec = [('A', r['cls'], 's'), ('B', r['cat'], 's'), ('C', r['ent'], 's'), ('D', r['scope'], 's'),
            ('E', r['var'], 's'), ('F', r['ptr'], 's'), ('G', r['s15'], 'n'), ('H', r['s16'], 'n'),
            ('I', r['unit'], 's'), ('J', r['pn'], 's'), ('K', r['rng'], 's')]
    for col, v, kd in spec:
        row.append(cell(f'{col}{rn}', styles[col], v, kd))
    row.append(cell(f'L{rn}', styles['L'], f=f'H{rn}-G{rn}', cached=delta))
    row.append(cell(f'M{rn}', styles['M'], f=f'IF(G{rn}=0,"",H{rn}/G{rn})', cached=ratio))
    row.append(cell(f'N{rn}', styles['N'], r['link'], 's'))
    row.append(cell(f'O{rn}', styles['O'], r['line'], 's'))
    c = calc[r['cls']]
    c['s15'].append(r['s15']); c['s16'].append(r['s16']); c['d'].append(delta)
    if ratio != '':
        c['x'].append(ratio)

last5 = len(rows) + 1
root5 = t5.getroot()
root5.find('m:dimension', ns).set('ref', f'A1:O{last5}')
sv = root5.find('m:sheetViews/m:sheetView', ns)
sv.set('tabSelected', '1')
t5.write(p5, xml_declaration=True, encoding='UTF-8', standalone=True)

# table3 = Notes
p = f'{X}/xl/tables/table3.xml'
s = open(p, encoding='utf8').read()
assert 'ref="A1:O195"' in s and s.count('A1:O195') == 2
s = s.replace('A1:O195', f'A1:O{last5}')
open(p, 'w', encoding='utf8').write(s)

# ------------------------------------------------------------------ sheet7: NotesSummary cached values
p7 = f'{X}/xl/worksheets/sheet7.xml'
t7 = etree.parse(p7)
mean = lambda v: sum(v) / len(v)
for r in t7.getroot().findall('.//m:sheetData/m:row', ns):
    rn = int(r.get('r'))
    if rn == 1:
        continue
    cls = None
    for c in r:
        if c.get('r') == f'A{rn}':
            cls = ''.join(sis[int(c.find('m:v', ns).text)].itertext())
    d = calc[cls]
    want = {'B': mean(d['s15']), 'C': mean(d['s16']), 'D': mean(d['d']), 'E': mean(d['x'])}
    for c in r:
        col = re.match(r'[A-Z]+', c.get('r')).group()
        if col in want:
            c.find('m:v', ns).text = repr(want[col])
t7.write(p7, xml_declaration=True, encoding='UTF-8', standalone=True)

# ------------------------------------------------------------------ sheet8: text-only additions (sorted into place)
p8 = f'{X}/xl/worksheets/sheet8.xml'
t8 = etree.parse(p8)
sd8 = t8.getroot().find('m:sheetData', ns)
body = sd8.findall('m:row', ns)[1:]


def row_vals(r):
    out = {}
    for c in r:
        col = re.match(r'[A-Z]+', c.get('r')).group()
        v = c.find('m:v', ns)
        out[col] = ''.join(sis[int(v.text)].itertext()) if (v is not None and c.get('t') == 's') else None
    return out


existing = [row_vals(r) for r in body]
existing_lines = {e['F'] for e in existing}
dup = [a for a in txt_add if a['Patch-note line'] in existing_lines]
assert not dup, dup
order = list(body)
for a in txt_add:
    pos = None
    for i, e in enumerate(existing):
        if e['A'] == a['Class'] and e['B'] == a['Category'] and e['C'] == a['Entity']:
            pos = i
    if pos is None:
        for i, e in enumerate(existing):
            if e['A'] == a['Class'] and e['B'] == a['Category']:
                pos = i
    assert pos is not None, a
    row = etree.Element(f'{{{M}}}row')
    row.set('spans', '1:6')
    row.set('{http://schemas.microsoft.com/office/spreadsheetml/2009/9/ac}dyDescent', '0.25')
    lines = max(est_lines(a['Scope'] or ' ', 28 * 1.1), est_lines(a['Patch-note line'], 110 * 1.1))
    if lines > 1:
        row.set('ht', repr(lines * 12.75))
    new_vals = [('A', a['Class'], 2), ('B', a['Category'], 2), ('C', a['Entity'], 2), ('D', a['Scope'], 5),
                ('E', a['Post-PTR change'], 2), ('F', a['Patch-note line'], 5)]
    for col, v, st in new_vals:
        row.append(cell(f'{col}0', st, v, 's'))
    # insert after position `pos` in both lists
    order.insert(pos + 1, row)
    existing.insert(pos + 1, dict(A=a['Class'], B=a['Category'], C=a['Entity'], D=a['Scope'], E=a['Post-PTR change'], F=a['Patch-note line']))
    # keep `order` aligned with `existing`: order has body rows + inserted rows in the same sequence
for r in body:
    sd8.remove(r)
for i, r in enumerate(order):
    rn = i + 2
    r.set('r', str(rn))
    for c in r:
        col = re.match(r'[A-Z]+', c.get('r')).group()
        c.set('r', f'{col}{rn}')
    sd8.append(r)
last8 = len(order) + 1
root8 = t8.getroot()
root8.find('m:dimension', ns).set('ref', f'A1:F{last8}')
root8.find('m:autoFilter', ns).set('ref', f'A1:F{last8}')
t8.write(p8, xml_declaration=True, encoding='UTF-8', standalone=True)

# ------------------------------------------------------------------ shared strings: counts + write
sroot.set('uniqueCount', str(n_si))
sst.write(sst_path, xml_declaration=True, encoding='UTF-8', standalone=True)

# ------------------------------------------------------------------ remove sheet6 ("(updated)") + calcChain
for part in ('xl/worksheets/sheet6.xml', 'xl/worksheets/_rels/sheet6.xml.rels', 'xl/calcChain.xml'):
    fp = f'{X}/{part}'
    if os.path.exists(fp):
        os.remove(fp)

p = f'{X}/xl/workbook.xml'
s = open(p, encoding='utf8').read()
s = s.replace('<sheet name="Notes - numeric (updated)" sheetId="8" r:id="rId6"/>', '')
s = s.replace("'Notes - numeric'!$A$1:$O$195", f"'Notes - numeric'!$A$1:$O${last5}")
s = s.replace('localSheetId="7" hidden="1">\'Notes - text only\'!$A$1:$F$225',
              f'localSheetId="6" hidden="1">\'Notes - text only\'!$A$1:$F${last8}')
s = s.replace('activeTab="5"', 'activeTab="4"')
s = s.replace('<calcPr calcId="191029"/>', '<calcPr calcId="191029" fullCalcOnLoad="1"/>')
assert 'Notes - numeric (updated)' not in s and 'fullCalcOnLoad' in s and f'$F${last8}' in s
open(p, 'w', encoding='utf8').write(s)

p = f'{X}/xl/_rels/workbook.xml.rels'
s = open(p, encoding='utf8').read()
s = re.sub(r'<Relationship Id="rId6"[^>]*/>', '', s)
s = re.sub(r'<Relationship Id="rId12"[^>]*/>', '', s)
open(p, 'w', encoding='utf8').write(s)

p = f'{X}/[Content_Types].xml'
s = open(p, encoding='utf8').read()
s = re.sub(r'<Override PartName="/xl/worksheets/sheet6.xml"[^>]*/>', '', s)
s = re.sub(r'<Override PartName="/xl/calcChain.xml"[^>]*/>', '', s)
open(p, 'w', encoding='utf8').write(s)

p = f'{X}/docProps/app.xml'
s = open(p, encoding='utf8').read()
s = s.replace('<vt:i4>8</vt:i4>', '<vt:i4>7</vt:i4>').replace('<vt:vector size="8" baseType="lpstr">', '<vt:vector size="7" baseType="lpstr">')
s = s.replace('<vt:lpstr>Notes - numeric (updated)</vt:lpstr>', '')
open(p, 'w', encoding='utf8').write(s)

# shared string total-reference count
total = 0
for fn in os.listdir(f'{X}/xl/worksheets'):
    if fn.endswith('.xml'):
        total += len(re.findall(r't="s"', open(f'{X}/xl/worksheets/{fn}', encoding='utf8').read()))
sroot = etree.parse(sst_path)
sroot.getroot().set('count', str(total))
sroot.write(sst_path, xml_declaration=True, encoding='UTF-8', standalone=True)

# ------------------------------------------------------------------ zip (keep original member order, [Content_Types] first)
if os.path.exists(OUT):
    os.remove(OUT)
keep = [n for n in names if os.path.exists(f'{X}/{n}')]
with zipfile.ZipFile(OUT, 'w', zipfile.ZIP_DEFLATED) as z:
    for n in keep:
        z.write(f'{X}/{n}', n)
print('wrote', OUT, 'rows', len(rows), 'text rows', last8 - 1, 'strings', n_si)

# paste-ready TSV of the Notes table
with open('/tmp/work/Notes_numeric_final.tsv', 'w', encoding='utf8', newline='') as f:
    f.write('\t'.join(H) + '\n')
    for i, r in enumerate(rows):
        rn = i + 2
        f.write('\t'.join([r['cls'], r['cat'], r['ent'], r['scope'], r['var'], r['ptr'], num(r['s15']), num(r['s16']),
                           r['unit'], r['pn'], r['rng'], f'=H{rn}-G{rn}', f'=IF(G{rn}=0,"",H{rn}/G{rn})', r['link'], r['line']]) + '\n')
