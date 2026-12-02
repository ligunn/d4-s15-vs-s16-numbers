"""Per-rank skill values for one or more classes, from one d4data build.

Usage: python -I rank_tables.py <d4data_root> <roster.json> <out_dir> [Class ...] [--max-rank N]
  e.g.  python -I scripts/rank_tables.py d4data_3.3 roster.json work Druid
Writes, per class:  <out_dir>/csv/skill_ranks_<class>.csv  and  <out_dir>/csv/skill_ranks_<class>_unresolved.csv
and one workbook with a sheet per class:  <out_dir>/D4_S16_skill_ranks.xlsx

Uses the same formula evaluator as extract_datamine.py, with sLevel (the skill rank) set to 1..N instead of 1.
Every formula is evaluated with all upgrade/variant flags off ("Base"), then once per flag turned on alone.
A formula that cannot be evaluated is listed in the *_unresolved.csv file with the reason; it is never guessed.
Gear, aspects, paragon, passives and other bonuses are NOT included (same base reading as the rest of the repo).
"""
import csv
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I drops the script dir from sys.path
import extract_datamine as X  # noqa: E402

ROOT, ROSTER, OUT = sys.argv[1:4]
rest = sys.argv[4:]
MAX_RANK = 40
if "--max-rank" in rest:
    i = rest.index("--max-rank")
    MAX_RANK = int(rest[i + 1])
    del rest[i:i + 2]
CLASSES = rest or ["Druid"]
RANKS = list(range(1, MAX_RANK + 1))


def h(s):
    """Blizzard's lower-case string hash (x*33 + c); payload dwID and mod szName use it."""
    x = 0
    for c in s.lower():
        x = (x * 33 + ord(c)) & 0xFFFFFFFF
    return x


def strings(base):
    d = f"{ROOT}/json/enUS_Text/meta/StringList"
    want = f"Power_{base}.stl.json".lower()
    hit = next((f for f in os.listdir(d) if f.lower() == want), None)
    return {e["szLabel"]: e["szText"] for e in json.load(open(f"{d}/{hit}"))["arStrings"]} if hit else {}


def max_ranks():
    p = f"{ROOT}/json/base/meta/GameBalance/SkillTreeRewards.gam.json"
    if not os.path.exists(p):
        return {}
    out = {}
    for e in json.load(open(p))["ptData"][0]["tEntries"]:
        pw = (e.get("snoPower") or {}).get("name")
        if pw and e.get("eType") == 0:
            out[pw] = e.get("dwMaxTalentRanks")
    return out


def tooltip_labels(txt):
    """{payload:IMPACT} -> 'Damage' from lines like '{icon:bullet,1.2} Damage {icon:arrow,1.2} {c_number}{payload:IMPACT}'."""
    out = {}
    for line in re.split(r"\r?\n", txt or ""):
        for m in re.finditer(r"\{payload:(\w+)\}", line):
            lab = re.search(r"\{icon:bullet[^}]*\}(.*?)\{icon:arrow", line)
            out.setdefault(m.group(1), X.clean(lab.group(1)) if lab else "")
    return out


def pretty(key, modname_of):
    """UPGRADEA_DAMAGE -> 'Seismic Shift: Damage' (upgrade named from the skill's own strings)."""
    if not key:
        return ""
    m = re.search(r"UPGRADE_?([A-C1-4])", key, re.I)
    rest = re.sub(r"UPGRADE_?[A-C1-4]|TOOLTIP|PAYLOAD", " ", key, flags=re.I)
    rest = re.sub(r"[_\s]+", " ", rest).strip().capitalize()
    if m:
        up = modname_of("Upgrade" + m.group(1).upper())
        return f"{up}: {rest}" if rest else up
    return rest


def series(text, sf, tables, flags):
    vals, err = [], None
    for r in RANKS:
        try:
            vals.append(round(float(X.evaluate(text, X.Ctx(sf, tables, flags, ROOT, r))), 6))
        except X.Unresolved as e:
            vals.append(None)
            err = err or str(e)
        except (IndexError, ZeroDivisionError, OverflowError, TypeError) as e:
            vals.append(None)
            err = err or type(e).__name__
    return vals, err


def skill_rows(cls, base, tables, maxr):
    p = json.load(open(f"{ROOT}/json/base/meta/Power/{base}.pow.json"))
    sf = X.sf_list(p)
    st = strings(base)
    name = st.get("name") or base
    cat = ((p.get("tPrimaryTag") or {}).get("gbidSkillTag") or {}).get("name", "").replace("Skill_Primary_", "")
    flags = sorted({m for s in sf for m in re.findall(r"Mod\.(\w+)", s)})
    modname = {}
    for m in p.get("arMods") or []:
        modname[m.get("szName")] = st.get(f"Mod{m.get('dwModId')}_Name", "")
    flag_label = {f: (f"{modname.get(h(f))} ({f})" if modname.get(h(f)) else f) for f in flags}
    modname_of = lambda f: modname.get(h(f)) or f  # noqa: E731
    all_text = " ".join(st.values())
    labels = {h(k): k for k in re.findall(r"\{payload:(\w+)\}", all_text)}
    tip = tooltip_labels(st.get("rankup_desc", ""))
    head = [cls, name, cat, maxr]
    rows, bad = [], []

    blocks = []   # [line, label_key, unit, text, [(variant, values)]]; payloads with identical numbers share one block

    def emit(line, label_key, unit, text, scale):
        vals, err = series(text, sf, tables, set())
        if err and all(v is None for v in vals):
            bad.append(head[:2] + [line, text, err])
            return
        if err:
            bad.append(head[:2] + [line, text, "partly unresolved: " + err])
        if not any(vals):
            return   # zero at every rank (e.g. no resource cost)
        var = [("Base", vals)]
        for f in flags:
            fv, _ = series(text, sf, tables, {f})
            if fv != vals and any(v is not None for v in fv):
                var.append((flag_label[f], fv))
        var = [(n, [None if v is None else round(v * scale, 2) for v in vs]) for n, vs in var]
        for b in blocks:
            if b[2] == unit and b[4] == var:
                pid = re.search(r"payload (\d+)\]?$", line, re.I)
                if pid:   # 'Damage [payload 0]' + payload 10 -> 'Damage [payloads 0, 10]'
                    b[0] = re.sub(r"\[payloads? ([\d, ]+)\]$", lambda m: f"[payloads {m.group(1)}, {pid.group(1)}]", b[0])
                    if not b[0].endswith("]"):
                        b[0] += f" (= payload {pid.group(1)})"
                b[1] = b[1] or label_key
                return
        blocks.append([line, label_key, unit, text, var])

    for pl in p.get("arPayloads") or []:
        txt = ((pl.get("tDamage") or {}).get("tHitpointScalar") or {}).get("value", "0")
        if txt.strip() in ("", "0"):
            continue
        key = labels.get(pl.get("dwID"))
        nice = tip.get(key) if key in tip and tip.get(key) else pretty(key, modname_of)
        line = f"{nice} [payload {pl['dwPayloadId']}]" if nice else f"Payload {pl['dwPayloadId']}"
        emit(line, key, "% weapon dmg", txt, 100)
    costs = p.get("arResourceCosts") or []
    for line, unit, txt in (("Cooldown", "seconds", (p.get("tCooldownTime") or {}).get("value", "0")),
                            ("Charge recharge time", "seconds", (p.get("tRechargeTime") or {}).get("value", "0")),
                            ("Max charges", "charges", (p.get("tMaxCharges") or {}).get("value", "0")),
                            ("Resource cost", "resource", costs[0]["tInitialCost"]["value"] if costs else "0")):
        if (txt or "0").strip() in ("", "0"):
            continue
        emit(line, None, unit, txt, 1)
    for line, key, unit, text, var in blocks:
        in_tip = "Yes" if key and key in tip else ""
        for n, vs in var:
            scales = "Yes" if len({v for v in vs if v is not None}) > 1 else "No"
            rows.append(head + [line, n, unit, in_tip, scales, text] + vs)
    return rows, bad


COLS = ["Class", "Skill", "Category", "Max rank from skill points", "Line", "Variant", "Unit",
        "Shown in rank-up tooltip", "Scales with rank", "Formula"] + [f"R{r}" for r in RANKS]


def main():
    os.makedirs(os.path.join(OUT, "csv"), exist_ok=True)
    roster = json.load(open(ROSTER))
    tables = X.read_tables(ROOT)
    maxr = max_ranks()
    files = {f[:-len(".pow.json")] for f in os.listdir(f"{ROOT}/json/base/meta/Power")}
    result = {}
    for cls in CLASSES:
        rows, bad = [], []
        for item in (r for r in roster if r["class"] == cls):
            base = next((x for x in X.candidates(item["key"]) if x in files), None)
            if base is None:
                bad.append([cls, item["key"], "", "", "no power file in this build"])
                continue
            r, b = skill_rows(cls, base, tables, maxr.get(base))
            rows += r
            bad += b
        for suffix, cols, data in (("", COLS, rows), ("_unresolved", ["Class", "Skill", "Line", "Formula", "Reason"], bad)):
            with open(os.path.join(OUT, "csv", f"skill_ranks_{cls.lower()}{suffix}.csv"), "w", newline="", encoding="utf-8-sig") as fh:
                w = csv.writer(fh)
                w.writerow(cols)
                w.writerows(data)
        result[cls] = (rows, bad)
        print(f"{cls}: {len(rows)} rows, {len({r[1] for r in rows})} skills, {len(bad)} unresolved")
    write_xlsx(result, tables)


def write_xlsx(result, tables):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.table import Table, TableStyleInfo

    F = "Arial"
    hdr_font = Font(name=F, bold=True, color="FFFFFF", size=10)
    fills = {"pts": PatternFill("solid", start_color="1F3864"), "bonus": PatternFill("solid", start_color="7F6000"),
             "info": PatternFill("solid", start_color="404040")}
    body, bold = Font(name=F, size=10), Font(name=F, size=10, bold=True)
    band = PatternFill("solid", start_color="EEF2F8")
    build = "unknown build"
    try:
        import subprocess
        build = subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%s"], capture_output=True, text=True).stdout.strip() or build
    except OSError:
        pass

    wb = Workbook()
    ws = wb.active
    ws.title = "README"
    lines = [
        ("Diablo IV skill values by rank", True),
        (f"Data: d4data datamine, {build} (live 3.3 = Season 16).", False),
        ("How to read: one row per damage payload (or cooldown / cost) per skill. Columns R1..R%d are the value at that skill rank." % MAX_RANK, False),
        ("Damage is % of weapon damage, the same number the in-game tooltip shows, with no gear, aspects, paragon or passives.", False),
        ("'Variant' = Base (no upgrade picked) or one upgrade/variant turned on alone (Human/Werebear/Werewolf, or a named upgrade).", False),
        ("'Shown in rank-up tooltip' = Yes for the line(s) the game shows when you put a point into the skill.", False),
        ("", False),
        ("Ranks: every Druid skill takes at most 15 points (SkillTreeRewards, dwMaxTalentRanks = 15). Blue headers R1-R15.", True),
        ("ASSUMPTION: '40/15' is read as 15 = max rank from skill points and 40 = highest effective rank to plan for once", False),
        ("+Ranks from gear, Paragon and other bonuses are added. Gold headers R16-R%d are reachable only with bonus ranks." % MAX_RANK, False),
        ("The game's rank tables run to rank 150, so values beyond %d exist; rerun with --max-rank to extend." % MAX_RANK, False),
        ("", False),
        ("Rank scaling: most damage uses table 34 (SkillRankBonus): R1 = 1.00x, R5 = 1.45x, R10 = 2.00x, R15 = 2.55x, R20 = 3.10x, R40 = 5.30x.", False),
        ("Cooldowns use table 35 (CDRSkillRankBonus), which floors at 0.60x from rank 20. See the 'Rank tables' sheet.", False),
        ("Formulas that could not be evaluated are listed on '<Class> unresolved' with the reason; nothing is guessed.", False),
        ("Built by pipeline/src/scripts/rank_tables.py. Unofficial fan project; not affiliated with Blizzard.", False),
    ]
    for t, b in lines:
        ws.append([t])
        ws.cell(ws.max_row, 1).font = bold if b else body
    ws.column_dimensions["A"].width = 130

    first_rank_col = COLS.index("R1") + 1
    for cls, (rows, bad) in result.items():
        ws = wb.create_sheet(cls)
        pts = max([r[3] for r in rows if isinstance(r[3], int)] or [15])   # max rank from skill points
        ws.append(COLS)
        for c, name in enumerate(COLS, 1):
            cell = ws.cell(1, c)
            r = c - first_rank_col + 1
            cell.fill = fills["info"] if r < 1 else (fills["pts"] if r <= pts else fills["bonus"])
            cell.font = hdr_font
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        prev, shade = None, False
        for row in rows:
            ws.append(row)
            if row[1] != prev:
                shade, prev = not shade, row[1]
            rr = ws.max_row
            for c in range(1, len(COLS) + 1):
                cell = ws.cell(rr, c)
                cell.font = bold if c == 2 else body
                if shade:
                    cell.fill = band
                if c >= first_rank_col:
                    cell.number_format = "0.##"
        widths = {"Class": 9, "Skill": 20, "Category": 11, "Max rank from skill points": 10, "Line": 40, "Variant": 30,
                  "Unit": 13, "Shown in rank-up tooltip": 9, "Scales with rank": 8, "Formula": 28}
        for c, name in enumerate(COLS, 1):
            ws.column_dimensions[get_column_letter(c)].width = widths.get(name, 7.5)
        ws.row_dimensions[1].height = 45
        ws.freeze_panes = ws.cell(2, COLS.index("Line") + 2)   # keep Class..Line visible
        tab = Table(displayName=f"{cls}Ranks", ref=f"A1:{get_column_letter(len(COLS))}{max(2, ws.max_row)}")
        tab.tableStyleInfo = TableStyleInfo(name="TableStyleLight1", showRowStripes=False)
        ws.add_table(tab)

        wu = wb.create_sheet(f"{cls} unresolved")
        wu.append(["Class", "Skill", "Line", "Formula", "Reason"])
        for c in range(1, 6):
            wu.cell(1, c).font, wu.cell(1, c).fill = hdr_font, fills["info"]
        for b in bad:
            wu.append(b)
        for col, w in zip("ABCDE", (9, 20, 30, 60, 40)):
            wu.column_dimensions[col].width = w

    wt = wb.create_sheet("Rank tables")
    names = {34: "SkillRankBonus (damage)", 35: "CDRSkillRankBonus (cooldown)", 37: "DiminishingReturnsSkillRankBonus",
             38: "SkillRankBonus2.5x", 39: "DiminishingReturnsSkillRankBonusSteroid"}
    wt.append(["Rank"] + [f"T{k}: {v}" for k, v in names.items()])
    for c in range(1, len(names) + 2):
        wt.cell(1, c).font, wt.cell(1, c).fill = hdr_font, fills["info"]
        wt.cell(1, c).alignment = Alignment(wrap_text=True, vertical="center")
        wt.column_dimensions[get_column_letter(c)].width = 6 if c == 1 else 18
    wt.row_dimensions[1].height = 45
    for r in RANKS:
        wt.append([r] + [tables[k][r] for k in names])
    wb.save(os.path.join(OUT, "D4_S16_skill_ranks.xlsx"))


main()
