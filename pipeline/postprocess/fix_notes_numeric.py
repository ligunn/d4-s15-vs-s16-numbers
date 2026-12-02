"""Rebuild the 'Notes - numeric' tab (15-column schema) with every row audited against the 3.3.0 patch notes.

Inputs : /tmp/work/final.json (parsed notes), /tmp/work/tables.json (payload table)
Outputs: /tmp/work/Notes_numeric_corrected.tsv, /tmp/work/Notes_text_additions.tsv
Rules  :
  * A numeric row must compare the SAME quantity in S15 and S16 (same stat, same unit).
    Mechanic replacements (Resolve->Overpower, slow->stacks, crit damage->damage reduction ...)
    are moved to the text tab, never forced into a pair of numbers.
  * Range values ("15-20%") are stored as midpoints and flagged in 'Range (midpoint)'.
  * Positive/Negative is from the player's point of view (cost/cooldown/penalty down = Positive).
  * Payload links are kept only when the payload's S15 and S16-final both match the note
    (within rounding) and the payload actually changed.
"""
import json, re, sys

F = json.load(open('/tmp/work/final.json'))
T = json.load(open('/tmp/work/tables.json'))
NN = F['notes_numeric']

PAY = {(p['Class'], p['Skill'], str(p['Payload ID'])): p for p in T['payloads']}

# ---------------------------------------------------------------- rows moved to the text tab
# idx -> (scope, before/now text, blue)
MOVE = {
    8:   ("Blood Sworn Variant", "Before: Enemies that die while Bleeding from Rend spread 50% of their remaining Bleed onto a random Close enemy. Now: Enemies that die while Bleeding from Rend apply 2 stacks of Rend onto Close enemies."),
    16:  ("Resolve Upgrade: Renamed to Overpower.", "Before: Landslide grants 1 stack of Resolve when hitting the first enemy. Now: Consume up to 2 stacks of Overpower to gain an additional pillar per Overpower stack consumed."),
    17:  ("Travertine Bulwark Variant", "Before: Earthen Bulwark grants 3 stacks of Resolve. In addition, Earthen Bulwark summons Tectonic Spikes that deal Damage to enemies around you. Now: Extends the Barrier duration by 6 seconds. Earthen Bulwark Summons Tectonic Spikes that deal Damage to enemies around you. Additionally, this ability spawns Tectonic Spikes more frequently, and this frequency scales with attack speed."),
    18:  ("Slow Upgrade: Changed to Overpower", "Before: Debilitating Roar Slows enemies for 40%. Now: Debilitating Roar grants 2 stacks of Overpower."),
    22:  ("Fortify Upgrade", "Before: Grizzly Rage grants 100% Fortify when cast. Now: Grizzly Rage grants 8 stacks of Resolve when cast."),
    30:  ("Pack Leader", "Before: Lucky Hit: Critical Strikes have up to a 15% chance to reset the Cooldowns of your Companion Skills. Now: After you cast a Skill with a Cooldown, each Companion Skill has a 40% chance to reset its Cooldown."),
    31:  ("Renamed to Devastation", "Before: Your Earth Skills deal 70% increased Critical Strike Damage. Now: Your Earth and Werebear Skills deal 85% increased Damage to Elites."),
    32:  ("", "Before: While a Poisoned enemy is Nearby, you deal 35% increased damage, plus an additional 5% for each additional Poisoned enemy, up to 4. Now: While Fortified, you deal 35% increased damage, plus an additional 5% for each Nearby enemy, up to 10."),
    35:  ("", "Before: Gain 15% increased damage while you have Overpower. Now: Gain 4% increased damage per Overpower stack."),
    40:  ("", "Before: You and your companions deal 15% more Non-Physical Damage. Now: Versatile Skills and Skills Cast in their Base Form deal 30% increased damage."),
    46:  ("", "Before: You gain 20-35% bonus Critical Strike Damage against Poisoned enemies. Companion Skills gain double this bonus. Now: You gain 45-60% bonus Damage against Poisoned enemies. Poisoning an enemy makes them Vulnerable."),
    48:  ("2-Piece Set Bonus", "Before: Storm Skills no longer cost Spirit to cast. Casting a Storm Skill consumes all available Spirit to increase Storm Skill damage by 0.25% per spirit consumed, cumulatively stacking up to 80% for 4 seconds. Now: Storm Skills deal 60% increased damage and have a 20% chance to Double Cast and a 5% chance to Triple Cast."),
    49:  None, 50: None,            # same line as 48 -> folded into one text row
    84:  ("", "Before: You deal 50-60%[x] increased Critical Strike Damage to enemies affected by your Curses. Now: You gain 25-35% Damage Reduction from Cursed enemies."),
    97:  ("", "Before: Zealot Skills deal 12.5-32.5% increased damage, doubled while at 3 or more stacks of Fervor. Now: Hitting enemies with Zealot Skills increases the damage they take from you by 1.4-1.8%[x], up to 70-90%[x]."),
    98:  None,                       # folded into 97
    126: ("", "Before: After Standing Still for 3 seconds summon a serpent that Incinerates enemies for 5 seconds. Now: Dealing Burning Damage 50 times spawns a serpent that Incinerates enemies for 5 seconds. You can only have one Serpent at a time."),
    129: ("", "Before: Slain Burning enemies have a 10% chance to grant Overpower. Your Fire Damage is increased by 15-20%. Now: Your Fire Damage is increased by 15-20%. Lucky Hit: Fire Damage has up to a 15% chance to generate a stack of Overpower."),
    130: None,                       # folded into 129
    140: ("Charge Cooldown Upgrade", "Before: Razor Wings' Cooldown is increased by 40% but it now regains all Charges at once. Now: Razor Wings' Cooldown is reduced by 2 seconds and spends all Charges at once."),
    156: ("", "Before: Spending Vigor Heals you for 7-10% of your Maximum Life. Now: Each of your active Cooldowns grants 6-9% Damage Reduction."),
    188: ("", "Before: Command Laalish's Terror Realm lasts 50% longer and while within your Abyss Skill casts do not break Shadowform Stealth. Now: You gain the effects of the Unfathomable Fragment for free with 100% increased Potency."),
    # Pitfighter's Gull and Wild Claws are re-split below, so the two mis-paired source rows are dropped
    112: None, 113: None, 153: None,
}
MOVE_BLUE = {18, 35, 40, 46, 156}   # these text lines are blue (post-PTR)

# ---------------------------------------------------------------- per-row overrides for kept rows
LOWER_BETTER = {12, 15, 21, 51, 118, 119, 120, 122, 160, 164, 165, 169}
UNCLEAR = {70, 177}      # direction depends on how the game reads it
UNIT = {157: 's', 15: 'Spirit', 21: 's', 47: 's', 51: 'stacks', 53: 's', 67: 'Essence', 71: 'm', 104: 's', 115: 's',
        117: 's', 118: 's', 119: 's', 120: 'Overpower', 121: 'Ice Spikes', 122: 's', 123: 's', 128: 's',
        131: 's', 160: 'cost', 164: 'Dominance', 165: 'Wrath', 173: 'stacks', 177: 'Max Life', 190: 'Lesser Demons'}
SCOPE = {
    41: 'Damage bonus', 42: 'Maximum bonus', 66: 'Now Core Skills only',
    83: 'Decrepify / Iron Maiden proc chance', 93: 'Damage Bonus Upgrade; now all Judicator Skills',
    116: '3-Piece Set Bonus: Maximum Life (reworked)',
    127: 'Burning requirement removed', 157: 'Cooldown reduction per second (drain now Vigor, not Life)',
    5: 'Area of effect', 15: 'Spirit Cost', 21: 'Cooldown', 117: 'Duration', 118: 'Cooldown',
    119: 'Damage and Size Bonus Upgrade: Cooldown', 120: 'Overpower Upgrade: Overpower needed for extra head', 121: 'Ice Spikes', 122: 'Cooldown', 123: 'Duration',
    124: 'Damage', 128: 'Duration', 131: 'Bonus duration', 70: 'Health drained from Minions', 71: 'Drain range',
    47: 'Time allowed between Tramples', 51: '2-Piece Set Bonus: Fossilize stacks to Petrify', 52: '2-Piece Set Bonus: Damage per Fossilize stack',
    53: '2-Piece Set Bonus: Petrify duration', 55: 'Healing (% of Max Life)', 62: 'Healing (% of Max Life)', 63: 'Healing Upgrade: healing (% of Max Life)',
    160: 'Cost', 164: 'Dominance cost', 165: 'Wrath cost (via Anathema of the Primes)', 169: 'Sigil Life Upgrade cost',
    173: 'Max stacks', 174: 'Damage bonus per stack', 177: 'Damage Scaling Upgrade: Threshold (now Greater Demon Skills only)', 190: 'Additional Lesser Demons',
    12: 'Cast Speed penalty', 115: 'Vengeance duration', 104: '5-Piece Set Bonus: duration',
    138: 'Wing Storm damage per Spirit Storm', 139: 'Flock of Feathers duration',
    184: 'Valloch Wrath Regen', 185: 'Demonform damage bonus', 186: 'Maximum damage bonus',
    183: 'Subjugation fragment: damage bonus per Dominance', 159: 'Armor gain', 70 + 0: 'Health drained from Minions',
}
SCOPE_KEEP_ORIG = {2, 3, 4}   # none of these need a scope
# before/now line text for rows kept as before/now pairs
LINE = {
    66: "Before: You deal 15%[x] increased damage, but the amount of Reapers you can Summon is reduced by 50%. Now: Your Core Skills deal 40%[x] increased damage, but the amount of Reapers you can Summon is reduced by 50%.",
    83: "Before: Your Summons have a 7-10% chance to randomly inflict Decrepify or Iron Maiden when they deal damage. Now: Your Summons have a 5% chance to inflict Decrepify or Iron Maiden randomly when they deal damage.",
    93: "Before: Enemies hit by Heaven's Fury take 20%[x] increased damage from Heaven's Fury forever. Now: Enemies hit by Heaven's Fury take 30%[x] increased damage from your Judicator Skills forever.",
    116: "3-Piece Set Bonus increased from 30% to 40%. Before: Automatically drink a free Healing Potion every 4 seconds. Drinking a Healing Potion increases your Maximum Life by 30% for 8 seconds. After: Your Maximum Life is increased by 40% and you heal for 10% of your Maximum Life every second.",
    157: "Before: Every second, you active Cooldowns each drain 10% Maximum Life from you to reduce their durations by 2 seconds. Now: Each of your active Cooldowns grants 6-9% Damage Reduction, and each second, they drain 10% of your Maximum Vigor from you to reduce their durations by 1.5 seconds.",
    187: "Before: Command Laalish is now an Ultimate Skill and deals 100-120% increased damage. Now: Command Laalish is now an Ultimate Skill and deals 180-220% increased damage.",
}
BLUE_ON = {157}
CAT_FIX = {55: 'General'}
# payload links: None = auto-audit; '' = force blank
LINK_BLANK = {3, 4, 109, 163}      # payload value does not match (or payload is unchanged)

# ---------------------------------------------------------------- rows the old parser missed or mis-paired
NEW = {
    # inserted after idx -> list of row dicts
    12: [dict(cls='Barbarian', cat='Talisman', ent="Sescheron's Fury", scope='2-Piece Set Bonus: Damage bonus', var='', blue=True,
              s15=120, s16=80, unit='%', rng=False,
              line='Damage bonus reduced from 120% to 80%.')],
    44: [dict(cls='Druid', cat='Legendary Aspects', ent='Aspect of Human Ingenuity', scope='Human damage bonus', var='', blue=False,
              s15=42.5, s16=67.5, unit='%', rng=True,
              line='Increased bonus human damage from 35-50%, to 60-75%.')],
    111: [dict(cls='Rogue', cat='Unique Items', ent="Pitfighter's Gull", scope='Smoke Grenade damage (now all Grenade Skills)', var='', blue=False,
               s15=17.5, s16=52.5, unit='%[x]', rng=True,
               line="Before: Smoke Grenade bounces and detonates a second time. Smoke Grenade's damage is increased by 15-20%[x] and Duration is increased by 7.5-10%. Now: Smoke Grenade's Duration and Size are increased by 18.7-25.0% and bounces and detonates a second time. Grenade Skills deal 45-60% increased damage."),
          dict(cls='Rogue', cat='Unique Items', ent="Pitfighter's Gull", scope='Smoke Grenade Duration (now also Size)', var='', blue=False,
               s15=8.75, s16=21.85, unit='%', rng=True,
               line="Before: Smoke Grenade bounces and detonates a second time. Smoke Grenade's damage is increased by 15-20%[x] and Duration is increased by 7.5-10%. Now: Smoke Grenade's Duration and Size are increased by 18.7-25.0% and bounces and detonates a second time. Grenade Skills deal 45-60% increased damage.")],
    152: [dict(cls='Spiritborn', cat='Legendary Aspects', ent='Aspect of Wild Claws', scope='Damage per stack', var='', blue=False,
               s15=0.7, s16=0.8, unit='%', rng=True,
               line='Damage per stack increased from 0.6-0.8% per stack to 0.7-0.9%, and maximum increased from 60-80% to 70-90%.'),
          dict(cls='Spiritborn', cat='Legendary Aspects', ent='Aspect of Wild Claws', scope='Maximum bonus', var='', blue=False,
               s15=70, s16=80, unit='%', rng=True,
               line='Damage per stack increased from 0.6-0.8% per stack to 0.7-0.9%, and maximum increased from 60-80% to 70-90%.')],
    184: [dict(cls='Warlock', cat='Soul Shards', ent='Vanguard Shard', scope='Inferno Fragment: fire aura damage (% of damage done)', var='', blue=False,
               s15=30, s16=25, unit='%', rng=False,
               line='Inferno Fragment - Fire aura damage reduced from 30% of damage done to 25%.')],
    187: [dict(cls='Warlock', cat='Unique Items', ent='Hand of the Worldbreaker', scope='', var='', blue=False,
               s15=320, s16=275, unit='%', rng=True,
               line='Damage bonus reduced from 290%-350% to 250-300%.')],
}

VAR_RE = [re.compile(r"^([A-Z][\w'’ ]+? Variant)(?:[’']s)?\b"), re.compile(r"\b([A-Z][\w'’ ]+? Variant)(?:[’']s)? ?[-:]")]


def variant_of(scope, line):
    if scope and scope.strip().endswith('Variant'):
        return scope.strip()
    for rx in VAR_RE:
        m = rx.search(line)
        if m:
            return m.group(1)
    return ''


def unit_of(r, idx, line):
    if idx in UNIT:
        return UNIT[idx]
    u = r.get('unit') or ''
    if u.startswith('%'):
        if re.search(r'%\[x\]', line):
            return '%[x]'
        if re.search(r'%\[\+\]', line):
            return '%[+]'
        return '%'
    return u


def tokens(line):
    """numbers and ranges appearing in a line: list of (lo, hi)"""
    out = []
    for m in re.finditer(r'(\d+(?:\.\d+)?)\s*%?\s*(?:-|–)\s*(\d+(?:\.\d+)?)', line):
        out.append((float(m.group(1)), float(m.group(2))))
    for m in re.finditer(r'(?<![\d.])(\d+(?:\.\d+)?)(?!\d)(?!\.\d)', line):
        v = float(m.group(1)); out.append((v, v))
    return out


def mid_ok(v, line):
    return any(abs((lo + hi) / 2 - v) < 1e-6 for lo, hi in tokens(line))


def sign(idx, s15, s16):
    if idx in UNCLEAR:
        return 'Unclear'
    d = s16 - s15
    if d == 0:
        return 'Neutral'
    better = d > 0
    if idx in LOWER_BETTER:
        better = not better
    return 'Positive' if better else 'Negative'


def link_for(r, idx):
    if idx in LINK_BLANK or not r.get('matched_payload'):
        return ''
    keep = []
    for k in str(r['matched_payload']).split(','):
        p = PAY.get((r['class'], r['entity'], k))
        if not p or p['Source'] == 'unchanged':
            continue
        if abs((p['S15 (%)'] or 0) - r['s15']) <= 0.6 and abs((p['S16 final (%)'] or 0) - r['s16']) <= 0.6:
            keep.append(k)
    return ', '.join(keep)


rows, moved, problems = [], [], []


def emit(cls, cat, ent, scope, var, blue, s15, s16, unit, sgn, rng, link, line, idx):
    if not (mid_ok(s15, line) and mid_ok(s16, line)):
        problems.append((idx, cls, ent, s15, s16, line[:120]))
    rows.append(dict(cls=cls, cat=cat, ent=ent, scope=scope, var=var, ptr='yes' if blue else '', s15=s15, s16=s16,
                     unit=unit, sgn=sgn, rng='yes' if rng else '', link=link, line=line))


for idx, r in enumerate(NN):
    if idx in MOVE:
        m = MOVE[idx]
        if m is not None:
            moved.append(dict(cls=r['class'], cat=r['category'], ent=(r['entity'] if idx != 31 else 'Earthen Devastation Board and Legendary Node'),
                              scope=m[0], ptr='yes' if (idx in MOVE_BLUE or r['blue']) else '', line=m[1]))
        if idx in NEW:      # keep insertion order even when the host row is dropped
            for n in NEW[idx]:
                emit(n['cls'], n['cat'], n['ent'], n['scope'], n['var'], n['blue'], n['s15'], n['s16'], n['unit'],
                     sign(-1, n['s15'], n['s16']), n['rng'], '', n['line'], idx)
        continue
    line = LINE.get(idx, r['metric'])
    scope_src = r.get('scope') or ''
    var = variant_of(scope_src, line)
    scope = SCOPE.get(idx)
    if scope is None:
        scope = '' if (scope_src.strip().endswith('Variant')) else scope_src
        if not scope:
            m = re.search(r'(\d)-Piece Set Bonus', line)
            if m:
                scope = f'{m.group(1)}-Piece Set Bonus'
    # set-bonus rows that already carry a descriptive scope keep the piece count in front
    if idx in (12, 13, 14) and not scope.startswith(('2-', '3-', '5-')):
        scope = scope
    if idx == 13:
        scope = '3-Piece Set Bonus'
    if idx == 14:
        scope = '5-Piece Set Bonus: Damage bonus'
    if idx == 12:
        scope = '2-Piece Set Bonus: Cast Speed penalty'
    blue = bool(r['blue']) or idx in BLUE_ON
    unit = unit_of(r, idx, line)
    emit(r['class'], CAT_FIX.get(idx, r['category']), r['entity'], scope, var, blue, r['s15'], r['s16'], unit,
         sign(idx, r['s15'], r['s16']), bool(r.get('is_range')) or r.get('is_range') == 'yes', link_for(r, idx), line, idx)
    if idx in NEW:
        for n in NEW[idx]:
            emit(n['cls'], n['cat'], n['ent'], n['scope'], n['var'], n['blue'], n['s15'], n['s16'], n['unit'],
                 sign(-1, n['s15'], n['s16']), n['rng'], '', n['line'], idx)

# ---------------------------------------------------------------- write
HDR = ['Class', 'Category', 'Entity', 'Scope', 'Skill Variant', 'Post-PTR change', 'S15', 'S16', 'Unit',
       'Positive or Negative change', 'Range (midpoint)', 'Δ', '×', 'Linked to skill payload', 'Patch-note line']


def fmt(v):
    if isinstance(v, float) and v == int(v):
        return str(int(v))
    return repr(v) if isinstance(v, float) else str(v)


def clean(s):
    return str(s).replace('\t', ' ').replace('\n', ' ').replace('\r', ' ').replace('"', "'").strip()


with open('/tmp/work/Notes_numeric_corrected.tsv', 'w', encoding='utf8', newline='') as fh:
    fh.write('\t'.join(HDR) + '\n')
    for i, r in enumerate(rows, start=2):
        cells = [r['cls'], r['cat'], r['ent'], r['scope'], r['var'], r['ptr'], fmt(r['s15']), fmt(r['s16']), r['unit'],
                 r['sgn'], r['rng'], f'=H{i}-G{i}', f'=IF(G{i}=0,"",H{i}/G{i})', r['link'], r['line']]
        # formulas must keep their quotes; everything else is cleaned
        out = [c if (j in (11, 12)) else clean(c) for j, c in enumerate(cells)]
        fh.write('\t'.join(out) + '\n')

with open('/tmp/work/Notes_text_additions.tsv', 'w', encoding='utf8', newline='') as fh:
    fh.write('\t'.join(['Class', 'Category', 'Entity', 'Scope', 'Post-PTR change', 'Patch-note line']) + '\n')
    for m in moved:
        fh.write('\t'.join(clean(x) for x in [m['cls'], m['cat'], m['ent'], m['scope'], m['ptr'], m['line']]) + '\n')

print('numeric rows:', len(rows), '| moved to text:', len(moved), '| validation problems:', len(problems))
for p in problems:
    print('  PROBLEM', p)
from collections import Counter
print(Counter(r['sgn'] for r in rows))
print('linked rows:', sum(1 for r in rows if r['link']), '| post-PTR rows:', sum(1 for r in rows if r['ptr']), '| range rows:', sum(1 for r in rows if r['rng']))
