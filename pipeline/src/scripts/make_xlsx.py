import json
import os
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

WORK = os.environ.get("D4_WORK", "work")
T = json.load(open(os.path.join(WORK, "tables.json")))
V = T["validation"]
OUT = os.path.join(WORK, "D4_S15_vs_S16_skill_damage.xlsx")

F = "Arial"
HDR_FILL = PatternFill("solid", start_color="1F3864")
HDR_FONT = Font(name=F, bold=True, color="FFFFFF", size=10)
BODY = Font(name=F, size=10)
BOLD = Font(name=F, size=10, bold=True)
FILLS = {"Buff": "E2F0D9", "Nerf": "F8D7DA", "Mixed": "FFF2CC"}
wb = Workbook()


def sheet(title, cols, rows, widths, wrap_cols=(), formats=None, first=False):
    ws = wb.active if first else wb.create_sheet()
    ws.title = title
    ws.append(cols)
    for c in range(1, len(cols) + 1):
        cell = ws.cell(1, c)
        cell.font, cell.fill = HDR_FONT, HDR_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center")
    for r in rows:
        ws.append(r)
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.font = BODY
            if cell.column in wrap_cols:
                cell.alignment = Alignment(wrap_text=True, vertical="top")
            else:
                cell.alignment = Alignment(vertical="top")
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for col, fmt in (formats or {}).items():
        for r in range(2, ws.max_row + 1):
            ws[f"{col}{r}"].number_format = fmt
    ws.freeze_panes = "C2"
    ws.auto_filter.ref = ws.dimensions
    ws.row_dimensions[1].height = 42
    return ws


def num(x):
    return x if isinstance(x, (int, float)) else None


# ------------------------------------------------------------------ Skills
cols = ["Class", "Skill", "Category", "Direction", "Peak payload S15 (%)", "Peak payload S16 (%)", "Peak payload ×",
        "Lowest-ID payload S15 (%)", "Lowest-ID payload S16 (%)", "Lowest-ID payload ×", "Payloads changed", "Largest payload change",
        "Resource", "Cost S15", "Cost S16", "Cooldown S15 (s)", "Cooldown S16 (s)", "Source of S16 value",
        "Patch-note damage changes not linkable to one payload", "Related patch-note lines"]
rows = []
for i, s in enumerate(T["skills"], start=2):
    rows.append([s["Class"], s["Skill"], s["Category"], s["Direction"],
                 s["Peak payload S15 (%)"], s["Peak payload S16 (%)"], f'=IF(AND(ISNUMBER(E{i}),ISNUMBER(F{i}),E{i}<>0),F{i}/E{i},"")',
                 s["Lowest-ID payload S15 (%)"], s["Lowest-ID payload S16 (%)"], f'=IF(AND(ISNUMBER(H{i}),ISNUMBER(I{i}),H{i}<>0),I{i}/H{i},"")',
                 s["Payloads changed"], s["Largest payload change"], s["Resource"], s["Cost S15"], s["Cost S16"],
                 s["Cooldown S15 (s)"], s["Cooldown S16 (s)"], s["Source of S16 value"],
                 s["Notes-quoted damage changes not linkable to one payload"], s["Related patch-note lines"]])
ws = sheet("Skills", cols, rows, [13, 22, 13, 12, 12, 12, 9, 12, 12, 9, 10, 30, 10, 8, 8, 10, 10, 30, 36, 90],
           wrap_cols=(12, 18, 19, 20), formats={"E": "0.0", "F": "0.0", "G": "0.00", "H": "0.0", "I": "0.0", "J": "0.00"}, first=True)
for r in range(2, ws.max_row + 1):
    d = ws[f"D{r}"].value
    if d in FILLS:
        ws[f"D{r}"].fill = PatternFill("solid", start_color=FILLS[d])
n_sk = ws.max_row

# ------------------------------------------------------------------ Class summary
ws2 = wb.create_sheet("Class summary")
ws2.append(["Class", "Skills", "Buffed", "Nerfed", "Mixed", "No payload change", "% of skills with a payload change", "Skills with cost/cooldown change"])
cost_changed = {r["Class"]: r["Skills with cost/cooldown change"] for r in T["classes"]}
for i, c in enumerate(sorted({s["Class"] for s in T["skills"]}), start=2):
    ws2.append([c, f"=COUNTIF(Skills!$A$2:$A${n_sk},A{i})", f'=COUNTIFS(Skills!$A$2:$A${n_sk},A{i},Skills!$D$2:$D${n_sk},"Buff")',
                f'=COUNTIFS(Skills!$A$2:$A${n_sk},A{i},Skills!$D$2:$D${n_sk},"Nerf")', f'=COUNTIFS(Skills!$A$2:$A${n_sk},A{i},Skills!$D$2:$D${n_sk},"Mixed")',
                f'=COUNTIFS(Skills!$A$2:$A${n_sk},A{i},Skills!$D$2:$D${n_sk},"No payload change")', f"=IF(B{i}=0,0,(C{i}+D{i}+E{i})/B{i})", cost_changed[c]])
last = ws2.max_row
ws2.append(["All classes"] + [f"=SUM({get_column_letter(k)}2:{get_column_letter(k)}{last})" for k in range(2, 7)] + [f"=IF(B{last+1}=0,0,(C{last+1}+D{last+1}+E{last+1})/B{last+1})", f"=SUM(H2:H{last})"])
for row in ws2.iter_rows():
    for cell in row:
        cell.font = BODY
for c in range(1, 9):
    ws2.cell(1, c).font, ws2.cell(1, c).fill = HDR_FONT, HDR_FILL
    ws2.cell(1, c).alignment = Alignment(wrap_text=True, vertical="center")
for c in ws2[ws2.max_row]:
    c.font = BOLD
for r in range(2, ws2.max_row + 1):
    ws2[f"G{r}"].number_format = "0%"
for i, w in enumerate([14, 8, 9, 9, 9, 18, 18, 18], 1):
    ws2.column_dimensions[get_column_letter(i)].width = w
ws2.row_dimensions[1].height = 42
ws2.freeze_panes = "B2"
ws2.append([])
ws2.append(["Direction counts every damage payload whose S15→S16 value differs (all up = Buff, all down = Nerf, both = Mixed). Cost/cooldown column is typed from the data, not a formula."])
ws2.cell(ws2.max_row, 1).font = Font(name=F, size=9, italic=True)

# ------------------------------------------------------------------ Payloads
cols = ["Class", "Skill", "Payload ID", "S15 (%)", "S16 PTR (%)", "S16 final (%)", "Δ (pp)", "×", "Source",
        "Upgrade/variant flags (S15→PTR→final, %)", "S15 formula"]
rows = []
for i, p in enumerate(T["payloads"], start=2):
    rows.append([p["Class"], p["Skill"], p["Payload ID"], p["S15 (%)"], p["S16 PTR (%)"], p["S16 final (%)"],
                 f'=IF(AND(ISNUMBER(D{i}),ISNUMBER(F{i})),F{i}-D{i},"")', f'=IF(AND(ISNUMBER(D{i}),ISNUMBER(F{i}),D{i}<>0),F{i}/D{i},"")',
                 p["Source"], p["Upgrade/variant flags (S15→PTR→final, %)"], p["S15 formula"]])
sheet("Payloads", cols, rows, [13, 22, 9, 10, 10, 10, 9, 8, 32, 50, 50], wrap_cols=(10,),
      formats={"D": "0.0", "E": "0.0", "F": "0.0", "G": "0.0", "H": "0.00"})

# ------------------------------------------------------------------ Notes numeric
cols = ["Class", "Category", "Entity", "Scope", "Post-PTR change", "S15", "S16", "Unit", "Range (midpoint)", "Δ", "×", "Linked to skill payload", "Patch-note line"]
rows = []
for i, n in enumerate(T["notes_numeric"], start=2):
    rows.append([n["Class"], n["Category"], n["Entity"], n["Scope"], n["Post-PTR change"], n["S15"], n["S16"], n["Unit"], n["Range value (midpoint)"],
                 f"=G{i}-F{i}", f'=IF(F{i}=0,"",G{i}/F{i})', n["Linked to skill payload"], n["Patch-note line"]])
sheet("Notes - numeric", cols, rows, [13, 16, 22, 28, 10, 9, 9, 7, 9, 9, 8, 10, 90], wrap_cols=(4, 13), formats={"J": "0.0", "K": "0.00"})

# ------------------------------------------------------------------ Notes text
cols = ["Class", "Category", "Entity", "Scope", "Post-PTR change", "Patch-note line"]
rows = [[n["Class"], n["Category"], n["Entity"], n["Scope"], n["Post-PTR change"], n["Patch-note line"]] for n in T["notes_text"]]
sheet("Notes - text only", cols, rows, [13, 16, 22, 28, 10, 110], wrap_cols=(4, 6))

# ------------------------------------------------------------------ README
ws = wb.create_sheet("README")
lines = [
    ("D4 Season 15 vs Season 16: skill damage table", "t"),
    ("Built 2026-12-01 for Season 16 'Tyrael's Gambit' (patch 3.3.0, live build 74415). All 8 classes, every active skill (198).", ""),
    ("", ""),
    ("WHAT THE NUMBERS ARE", "h"),
    ("A 'payload' is one damage instance on a skill (a hit, a DoT, a secondary explosion...), stored by the game as a coefficient of weapon damage. Values here are %, at skill rank 1 (the in-game base %), with every upgrade/variant OFF.", ""),
    ("Peak payload = the largest base payload on the skill (often the total of a DoT or multi-hit). Lowest-ID payload = the first-defined payload (often the main direct hit). Neither is DPS: the game's per-skill payload IDs are opaque numbers, so the Payloads sheet lists all of them.", ""),
    ("Excluded on purpose: gear, aspects, paragon, passives, skill-rank bonuses, attack speed (treated as neutral), lucky hit and crit. Skills with no damage payload (buffs, auras, movement) have blank damage cells.", ""),
    ("", ""),
    ("WHERE THEY COME FROM", "h"),
    ("S15 = d4data datamine, branch 3.2 (build 3.2.4.74043 = S15 final). Formulas evaluated by script; table 'SkillRankBonus' unchanged between builds.", ""),
    ("S16 PTR = d4data branch 3.3_ptr (build 3.3.0.74145, 2026-10-29). The live S16 datamine is not published yet.", ""),
    ("S16 final = PTR value, then overridden by Blizzard's final 3.3.0 notes where a 'from X to Y' line names the same skill and X equals that payload's S15 value. Blizzard marks post-PTR changes in blue; those are the overrides ('Post-PTR change' column).", ""),
    ("", ""),
    ("HOW MUCH TO TRUST IT", "h"),
    (f"Formulas evaluated: 745 of 786 damage payloads (95%). The rest depend on gear/affix values and are left blank.", ""),
    (f"Patch-note damage lines whose 'from' value equals a real S15 payload: {V['pairs_from_matches_S15']} of {V['pairs_total']}. The other {V['pairs_total'] - V['pairs_from_matches_S15']} are displayed totals or bonuses that no single payload equals (listed per skill in 'Patch-note damage changes not linkable to one payload').", ""),
    (f"Non-post-PTR note lines whose 'to' value matches the PTR data: {V['nonblue_to_equals_PTR']} of {V['nonblue_total']}.", ""),
    (f"Post-PTR note lines linked to a payload and applied as overrides: {V['blue_applied']} of {V['blue_total']}.", ""),
    ("Overrides are matched by value: only post-PTR (blue) lines, only on payloads the PTR left unchanged. A variant-specific line can in principle land on a different payload that has the same coefficient; the Payloads sheet shows the source of every value so you can audit it.", ""),
    ("A few PTR payload changes have no matching note line and look like count changes with constant total (e.g. Fireball Frostball: Ice Spikes 3 to 5, per-spike damage 85% to 51%; Ball Lightning Implosion). Read them with the related patch-note lines.", ""),
    ("Where the final build moved a number after the PTR in a way the notes do not state as 'from X to Y', this sheet cannot see it. Re-pull the live branch when d4data publishes it.", ""),
    ("", ""),
    ("SHEETS", "h"),
    ("Skills: one row per skill. Class summary: counts (formulas). Payloads: every payload with S15, PTR and final values plus per-variant values. Notes - numeric / text only: every Blizzard 3.3.0 class-section line (skills, items, aspects, paragon...), numeric ones parsed to S15/S16.", ""),
]
for r, (txt, kind) in enumerate(lines, 1):
    c = ws.cell(r, 1, txt)
    c.font = Font(name=F, size=14 if kind == "t" else 10, bold=kind in ("t", "h"))
    c.alignment = Alignment(wrap_text=True, vertical="top")
ws.column_dimensions["A"].width = 150

wb.move_sheet("Class summary", offset=0)
wb.save(OUT)
print("saved", OUT, [s.title for s in wb.worksheets])
