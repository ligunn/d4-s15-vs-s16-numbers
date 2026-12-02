"""Single-target DPS model for each class's skills, from one d4data build and a per-class spec.

Usage: python -I dps_tables.py <d4data_root> <spec_dir> <out_dir> [Class ...] [--max-rank N]
  e.g.  python -I scripts/dps_tables.py d4data_3.3 dps_spec work Druid
Reads   <spec_dir>/<class>.json      (which payloads/buffs make up one cast, hit counts, cast-time overrides; see SPEC below)
Writes  <out_dir>/csv/dps_<class>.csv            one row per skill mode and upgrade variant, at the default inputs and rank
        <out_dir>/csv/dps_<class>_by_rank.csv    sustained DPS (DoT stacking) at ranks 1..N, default inputs
        <out_dir>/D4_S16_dps.xlsx                Inputs sheet + live formulas: change an input and every DPS recomputes

Units: damage is % of weapon damage (the tooltip number), DPS is % weapon damage per second, single target,
no crits, Vulnerable, gear, aspects, Paragon or passives (same base reading as rank_tables.py).

SPEC (per skill: key, rows[], optional sf_overrides {SF_n: expr}, zero [ids taken as 0], as_extra expr)
  row:  mode (label), type cast|aura|periodic, when (flag expr: row applies to variants where it is true),
        cast_time (default 1/PowerFinalizedAttackSpeed), period (aura/periodic), cost (default: game Resource cost),
        gen (Spirit generated per cast), mult / mult_max (row damage multipliers: always-on / best case),
        speed: pet + pet_as_mult (periodic rows driven by the pet's own attack speed input), comps[], notes[]
  comp: label, kind hit|dot, dmg (hit) or rate + dur (dot, per second and seconds), n (instances per cast on one
        target; null = not derivable), n_max (best case, default n), when, src data|tooltip|assumed, note
Expressions use the game's formula language and are evaluated with the skill's own Script Formulas.
Every value is evaluated at attack speed 1 and 2 to find how it scales with attack speed (exponent -1, 0 or 1);
the workbook multiplies by speed^exponent, so attack speed stays a live input.
"""
import csv
import json
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))   # -I drops the script dir from sys.path
import extract_datamine as X  # noqa: E402

ROOT, SPEC_DIR, OUT = sys.argv[1:4]
rest = sys.argv[4:]
MAX_RANK = 40
if "--max-rank" in rest:
    i = rest.index("--max-rank")
    MAX_RANK = int(rest[i + 1])
    del rest[i:i + 2]
CLASSES = rest or ["Druid"]
RANKS = list(range(1, MAX_RANK + 1))

# Adjustable baselines. These are the defaults written to the Inputs sheet and used for the CSVs.
INPUTS = [  # name, label, default, note
    ("WeaponBaseAPS", "Weapon base attacks per second", 1.0,
     "ASSUMED 1.0: the game data stores weapon speed only as a +/- % per weapon type (table below)."),
    ("WeaponType", "Weapon type", "StaffDruid", "Picks the weapon speed modifier from the table below (game data, ItemType)."),
    ("ASBonus", "Attack Speed bonus (%)", 0.0, "Your total +Attack Speed from gear, Paragon, passives, buffs. Multiplies weapon speed."),
    ("CDR", "Cooldown Reduction (%)", 0.0, "Applied to cooldowns and charge recharge times."),
    ("RCR", "Resource Cost Reduction (%)", 0.0, "Applied to Spirit costs (and Spirit drain of auras)."),
    ("Regen", "Spirit regeneration per second", 0.0, "From all sources outside skills. 0 = Spirit comes only from Basic skills."),
    ("Rank", "Skill rank (1-%d)" % MAX_RANK, min(15, MAX_RANK), "15 = max from skill points; 16+ needs +Ranks (see D4_S16_skill_ranks.xlsx)."),
    ("Generator", "Generator for Spirit loops", None, "Skill | Mode | Variant of the Basic skill paired with each spender."),
    ("PetAPS", "Pet attacks per second", 1.0, "ASSUMED 1.0: companions' own base attack speed is not in the data."),
    ("WeaponDamage", "Weapon damage (for absolute DPS)", 1000.0, "Illustrative only: absolute DPS = % DPS / 100 x this."),
]
WEAPONS = ["StaffDruid", "Staff", "Mace2HDruid", "Mace2H", "Axe2H", "Polearm", "Scythe2H", "Sword2H", "Quarterstaff",
           "Axe", "Mace", "Sword", "Scythe", "Dagger", "Wand", "OffHandTotem"]
CAT_ORDER = ["Basic", "Core", "Wrath", "Companion", "Defensive", "Ultimate"]
FORMS = {0: "Human", 1: "Werebear", 2: "Werewolf", -1: "Any"}


def h(s):
    """Blizzard's lower-case string hash (x*33 + c); mod szName uses it."""
    x = 0
    for c in s.lower():
        x = (x * 33 + ord(c)) & 0xFFFFFFFF
    return x


KNOWN_FLAGS = {h(f): f for f in ["UpgradeA", "UpgradeB", "UpgradeC", "Upgrade1", "Upgrade2", "Upgrade3", "Upgrade4",
                                 "Shapeshift_Default", "Shapeshift_Bear", "Shapeshift_Wolf", "Enhancement", "DurationIncrease"]}


def strings(base):
    d = f"{ROOT}/json/enUS_Text/meta/StringList"
    want = f"Power_{base}.stl.json".lower()
    hit = next((f for f in os.listdir(d) if f.lower() == want), None)
    return {e["szLabel"]: e["szText"] for e in json.load(open(f"{d}/{hit}"))["arStrings"]} if hit else {}


def weapon_speeds():
    """Weapon_Speed_Percent_Bonus / _Reduction innate stats per weapon type (ItemType files)."""
    out = {}
    for w in WEAPONS:
        p = f"{ROOT}/json/base/meta/ItemType/{w}.itt.json"
        if not os.path.exists(p):
            continue
        mod = 0.0
        for s in json.load(open(p)).get("arInnateStatList") or []:
            n = s.get("__eAttribute_name__", "")
            if n == "Weapon_Speed_Percent_Bonus":
                mod += round(s["flBonus"], 4)
            elif n == "Weapon_Speed_Percent_Reduction":
                mod -= round(s["flBonus"], 4)
        out[w] = mod
    return out


class NotLinear(Exception):
    pass


class Skill:
    def __init__(self, spec, tables):
        self.spec = spec
        p = json.load(open(f"{ROOT}/json/base/meta/Power/{spec['key']}.pow.json"))
        self.p, self.tables = p, tables
        self.sf = X.sf_list(p)
        for k, v in (spec.get("sf_overrides") or {}).items():
            self.sf[int(k[3:])] = v
        self.zero = tuple(spec.get("zero") or ())
        st = strings(spec["key"])
        self.name = st.get("name") or spec["key"]
        self.cat = ((p.get("tPrimaryTag") or {}).get("gbidSkillTag") or {}).get("name", "").replace("Skill_Primary_", "")
        self.form = FORMS.get(p.get("eShapeshiftForm"), "")
        self.variants = [("Base", frozenset())]
        for m in p.get("arMods") or []:
            flag = KNOWN_FLAGS.get(m.get("szName")) or f"Mod{m.get('dwModId')}"   # unknown hash: synthetic flag Mod<id>
            label = st.get(f"Mod{m.get('dwModId')}_Name", "") or flag
            self.variants.append((f"{label} ({flag})", frozenset([flag])))
        costs = p.get("arResourceCosts") or []
        self.data_cost = costs[0]["tInitialCost"]["value"] if costs else "0"
        v = lambda k: (p.get(k) or {}).get("value", "0") or "0"  # noqa: E731
        self.cd_f, self.charges_f, self.recharge_f, self.as_f = v("tCooldownTime"), v("tMaxCharges"), v("tRechargeTime"), v("tAttackSpeed")

    def ev(self, expr, flags, rank=1, aps=1.0, power_as=None):
        if power_as is None:
            power_as = self.skill_as(flags, aps)
        return float(X.evaluate(str(expr), X.Ctx(self.sf, self.tables, set(flags), ROOT, rank, aps, power_as, self.zero)))

    def skill_as(self, flags, aps):
        a = float(X.evaluate(self.as_f, X.Ctx(self.sf, self.tables, set(flags), ROOT, 1, aps, 1.0, self.zero)))
        return a * float(X.evaluate(self.spec.get("as_extra", "1"), X.Ctx(self.sf, self.tables, set(flags), ROOT, 1, aps, 1.0, self.zero)))

    def scaled(self, expr, flags, rank=1):
        """(value at attack speed 1, exponent k) with value(speed) = value1 * speed**k."""
        v1, v2 = self.ev(expr, flags, rank, 1.0), self.ev(expr, flags, rank, 2.0)
        if v1 == 0:
            return 0.0, 0
        k = math.log2(v2 / v1) if v2 / v1 > 0 else None
        if k is None or abs(k - round(k)) > 1e-9 or round(k) not in (-1, 0, 1):
            raise NotLinear(f"{expr}: {v1} at speed 1, {v2} at speed 2")
        return v1, int(round(k))


def holds(skill, expr, flags):
    return True if not expr else bool(skill.ev(expr, flags))


def build_row(skill, row, vname, flags):
    """Everything the DPS formulas need for one skill mode x variant, at speed 1, plus rank series of damage."""
    rec = {"Skill": skill.name, "Category": skill.cat, "Form": skill.form, "Mode": row["mode"], "Variant": vname,
           "Type": row.get("type", "cast"), "Speed source": "Pet" if row.get("speed") == "pet" else "Player"}
    rec["Key"] = f"{skill.name} | {row['mode']} | {vname}"
    pet = row.get("speed") == "pet"
    if pet:
        rec["AS mult"], rec["AS k"] = float(row.get("pet_as_mult", "1")), 1
    else:
        a1, a2 = skill.skill_as(flags, 1.0), skill.skill_as(flags, 2.0)
        rec["AS mult"], rec["AS k"] = a1, (1 if abs(a2 - 2 * a1) < 1e-9 else 0)
        if rec["AS k"] == 0 and abs(a2 - a1) > 1e-9:
            raise NotLinear(skill.as_f)
    typ = rec["Type"]
    if typ == "cast":
        rec["Cast time"], rec["Cast time k"] = skill.scaled(row.get("cast_time", "1/PowerFinalizedAttackSpeed"), flags)
        rec["Period"], rec["Period k"] = "", ""
    else:
        if pet:
            rec["Period"], rec["Period k"] = 1 / rec["AS mult"], -1
        else:
            rec["Period"], rec["Period k"] = skill.scaled(row["period"], flags)
        rec["Cast time"], rec["Cast time k"] = "", ""
    cd, k = skill.scaled(skill.cd_f, flags) if typ == "cast" else (0.0, 0)
    ch, _ = skill.scaled(skill.charges_f, flags) if typ == "cast" else (0.0, 0)
    rc, _ = skill.scaled(skill.recharge_f, flags) if typ == "cast" else (0.0, 0)
    cost, kc = skill.scaled(row.get("cost", skill.data_cost), flags) if typ != "periodic" else (0.0, 0)
    gen, kg = skill.scaled(row.get("gen", "0"), flags)
    if k or kc or kg:
        raise NotLinear(f"{skill.name}: cooldown/cost/generation scale with attack speed")
    rec.update({"Cooldown": cd, "Charges": ch, "Recharge": rc if ch else 0.0, "Spirit cost": cost, "Spirit gen": gen})

    mult, mult_max = row.get("mult", "1"), row.get("mult_max", row.get("mult", "1"))
    terms, hits, srcs, labels, dot_dur, ok = {}, 0.0, set(), [], [], True
    for c in row.get("comps") or []:
        if not holds(skill, c.get("when"), flags):
            continue
        dot = c["kind"] == "dot"
        per = f"({c['rate']}) * ({c['dur']})" if dot else f"({c['dmg']})"
        labels.append(f"{c['label']} [{c.get('src', '')}]" + (f": {c['note']}" if c.get("note") else ""))
        srcs.add(c.get("src", "data"))
        for bucket, n, m in (("DoT" if dot else "Direct", c.get("n"), mult),
                             ("Upper", c.get("n_max", c.get("n")), mult_max)):
            if n is None:
                if bucket != "Upper":
                    ok = False
                continue
            expr = f"{per} * ({n}) * ({m})"
            v1, kk = skill.scaled(expr, flags, 1)
            if v1 == 0:
                continue
            series = [skill.ev(expr, flags, r, 1.0) * 100 for r in RANKS]   # % weapon damage at speed 1
            # damage must scale with rank the same way at any speed for value(speed) = series * speed^k to hold
            if abs(skill.ev(expr, flags, MAX_RANK, 2.0) * 100 - series[-1] * 2 ** kk) > 1e-6 * max(1, abs(series[-1])):
                raise NotLinear(expr)
            key = (bucket, kk)
            terms[key] = [a + b for a, b in zip(terms.get(key, [0.0] * len(RANKS)), series)]
            if bucket != "Upper":
                hits += skill.ev(f"({n})", flags)
        if dot and c.get("n") is not None and skill.ev(f"({c['n']})", flags):
            dot_dur.append(skill.ev(c["dur"], flags))
    if len(dot_dur) > 1:
        raise ValueError(f"{rec['Key']}: more than one DoT per row is not supported by the refresh column")
    rec["DoT duration"] = dot_dur[0] if dot_dur else ""
    rec["Hits per cast"] = round(hits, 4) if ok else ""
    rec["terms"] = terms
    has_dmg = any(b != "Upper" for b, _ in terms) or (not ok)
    kinds = {b for b, _ in terms if b != "Upper"}
    rec["Delivery"] = ("Not derivable" if not ok else "Utility (no damage)" if not has_dmg
                       else "Direct + DoT" if kinds == {"Direct", "DoT"} else "DoT" if kinds == {"DoT"} else "Direct")
    if not ok:
        rec["Quality"] = "Not derivable (hit count missing)"
    elif not has_dmg:
        rec["Quality"] = ""
    else:
        rec["Quality"] = "Data" if srcs <= {"data"} else "Data + tooltip" if srcs <= {"data", "tooltip"} else "Includes assumptions"
    if typ == "periodic":
        rec["Gated by"] = "Passive (always on)"
    elif typ == "aura":
        rec["Gated by"] = "Spirit drain (toggle)"
    elif cd > 0:
        rec["Gated by"] = "Cooldown"
    elif ch > 0:
        rec["Gated by"] = "Charges"
    elif cost > 0:
        rec["Gated by"] = "Spirit"
    else:
        rec["Gated by"] = "None (generator)" if gen > 0 else "None"
    eff = []
    if pet:
        eff.append("pet attack rate")
    elif typ == "cast" and rec["Cast time k"] == -1:
        eff.append("cast rate")
    elif typ != "cast" and rec["Period k"] == -1:
        eff.append("tick rate")
    if any(b == "Direct" and kk for b, kk in terms) or any(b == "DoT" and kk for b, kk in terms):
        eff.append("damage per cast")
    rec["Attack speed affects"] = ", ".join(eff) or "nothing (fixed timing)"
    rec["Components"] = " | ".join(labels)
    rec["Notes"] = " ".join(row.get("notes") or [])
    return rec


def class_rows(cls, tables):
    spec = json.load(open(os.path.join(SPEC_DIR, f"{cls.lower()}.json")))
    out = []
    for s in spec["skills"]:
        sk = Skill(s, tables)
        for row in s["rows"]:
            base = None
            same = []
            for vname, flags in sk.variants:
                if not holds(sk, row.get("when"), flags):
                    continue
                try:
                    rec = build_row(sk, row, vname, flags)
                except (X.Unresolved, NotLinear) as e:
                    raise SystemExit(f"{cls} {sk.name} {row['mode']} {vname}: {type(e).__name__} {e}")
                sig = {k: v for k, v in rec.items() if k not in ("Variant", "Key")}
                if base is None:
                    base = (rec, sig)
                elif sig == base[1]:
                    same.append(vname.split(" (")[0])
                    continue
                out.append(rec)
            if base and same:
                base[0]["Notes"] = (base[0]["Notes"] + " " if base[0]["Notes"] else "") + \
                    "Variants identical to this row in this model: " + ", ".join(same) + "."
    out.sort(key=lambda r: (CAT_ORDER.index(r["Category"]) if r["Category"] in CAT_ORDER else 99, r["Skill"]))
    for i, r in enumerate(out):
        r["Class"] = cls
        r["ID"] = f"{cls[:3].upper()}{i + 1:03d}"
    return spec, out


# ------------------------------------------------------------------ the DPS formulas (Python mirror of the workbook)
def compute(r, inp, wmod, gen_rec, rank):
    aps = inp["WeaponBaseAPS"] * (1 + wmod) * (1 + inp["ASBonus"] / 100)
    spd = inp["PetAPS"] if r["Speed source"] == "Pet" else aps
    o = {"Character APS": aps, "Skill attacks/s": r["AS mult"] * spd ** r["AS k"]}

    def bucket(b):
        return sum(s[rank - 1] * spd ** k for (bb, k), s in r["terms"].items() if bb == b)
    direct, dot, upper = bucket("Direct"), bucket("DoT"), bucket("Upper")
    ok = r["Quality"] != "Not derivable (hit count missing)"
    total = direct + dot
    if r["Type"] == "cast":
        ct = r["Cast time"] * spd ** r["Cast time k"]
        cd = r["Cooldown"] * (1 - inp["CDR"] / 100)
        rech = r["Recharge"] * (1 - inp["CDR"] / 100)
        cps = min(1 / ct, 1 / cd) if cd > 0 else min(1 / ct, 1 / rech) if r["Charges"] > 0 and rech > 0 else 1 / ct
        o.update({"Cast time (s)": ct, "Effective cooldown (s)": cd if cd > 0 else (rech if r["Charges"] > 0 else "")})
    else:
        ct = None
        cps = 1 / (r["Period"] * spd ** r["Period k"])
        o.update({"Cast time (s)": "", "Effective cooldown (s)": ""})
    o["Casts per second"] = cps
    cost = r["Spirit cost"] * (1 - inp["RCR"] / 100)
    o["Spirit per second"] = (r["Spirit gen"] - cost) * cps if r["Type"] != "periodic" else 0.0
    dmg = total > 0 or upper > 0
    o["Direct dmg per cast"] = direct if ok and dmg else ""
    o["DoT dmg per cast"] = dot if ok and dmg else ""
    o["Dmg per cast"] = total if ok and dmg else ""
    o["Upper-bound dmg per cast"] = upper if dmg else ""
    o["Spam DPS"] = total / ct if ok and dmg and ct else ""
    o["Sustained DPS"] = total * cps if ok and dmg else ""
    if ok and dmg and dot > 0 and r["DoT duration"]:
        o["Sustained DPS (DoT refresh)"] = direct * cps + dot / r["DoT duration"] * min(1, r["DoT duration"] * cps)
    else:
        o["Sustained DPS (DoT refresh)"] = o["Sustained DPS"]
    o["Spirit loop DPS"] = ""
    if ok and dmg and r["Type"] == "cast" and cost > 0 and r["Cooldown"] == 0 and not r["Charges"] and gen_rec:
        g = gen_rec
        n = max(0.0, (cost - inp["Regen"] * ct) / (g["Spirit gen"] + inp["Regen"] * g["_ct"]))
        o["Spirit loop DPS"] = (total + n * g["_dmg"]) / (ct + n * g["_ct"])
    o["Upper-bound DPS"] = upper * cps if dmg else ""
    o["Absolute DPS"] = o["Sustained DPS"] / 100 * inp["WeaponDamage"] if o["Sustained DPS"] != "" else ""
    return o


def generator_stats(rows, key, inp, wmod, rank):
    g = next((r for r in rows if r["Key"] == key), None)
    if g is None:
        return None
    o = compute(g, inp, wmod, None, rank)
    return {"Spirit gen": g["Spirit gen"], "_ct": o["Cast time (s)"], "_dmg": o["Dmg per cast"]}


OUT_COLS = ["Character APS", "Skill attacks/s", "Cast time (s)", "Effective cooldown (s)", "Casts per second",
            "Direct dmg per cast", "DoT dmg per cast", "Dmg per cast", "Spam DPS", "Sustained DPS",
            "Sustained DPS (DoT refresh)", "Spirit per second", "Spirit loop DPS", "Upper-bound dmg per cast",
            "Upper-bound DPS", "Absolute DPS"]
ID_COLS = ["ID", "Class", "Skill", "Category", "Form", "Mode", "Variant", "Type", "Delivery", "Gated by",
           "Attack speed affects", "Quality"]
MODEL_COLS = ["Speed source", "AS mult", "AS k", "Cast time", "Cast time k", "Period", "Period k", "Cooldown",
              "Charges", "Recharge", "Spirit cost", "Spirit gen", "DoT duration", "Hits per cast"]
TEXT_COLS = ["Key", "Components", "Notes"]


def main():
    os.makedirs(os.path.join(OUT, "csv"), exist_ok=True)
    tables = X.read_tables(ROOT)
    wspeeds = weapon_speeds()
    inp = {k: d for k, _, d, _ in INPUTS}
    results = {}
    for cls in CLASSES:
        spec, rows = class_rows(cls, tables)
        inp["Generator"] = spec.get("default_generator")
        wmod = wspeeds.get(inp["WeaponType"], 0.0)
        rank = inp["Rank"]
        g = generator_stats(rows, inp["Generator"], inp, wmod, rank)
        with open(os.path.join(OUT, "csv", f"dps_{cls.lower()}.csv"), "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(ID_COLS + ["Rank"] + OUT_COLS + MODEL_COLS + TEXT_COLS)
            for r in rows:
                o = compute(r, inp, wmod, g, rank)
                w.writerow([r[c] for c in ID_COLS] + [rank] + [rnd(o[c]) for c in OUT_COLS] +
                           [rnd(r[c]) for c in MODEL_COLS] + [r[c] for c in TEXT_COLS])
        with open(os.path.join(OUT, "csv", f"dps_{cls.lower()}_by_rank.csv"), "w", newline="", encoding="utf-8-sig") as fh:
            w = csv.writer(fh)
            w.writerow(["ID", "Skill", "Mode", "Variant", "Metric"] + [f"R{x}" for x in RANKS])
            for r in rows:
                for metric in ("Sustained DPS", "Spirit loop DPS"):
                    vals = []
                    for rk in RANKS:
                        gg = generator_stats(rows, inp["Generator"], inp, wmod, rk)
                        vals.append(rnd(compute(r, inp, wmod, gg, rk)[metric]))
                    if any(v != "" for v in vals):
                        w.writerow([r["ID"], r["Skill"], r["Mode"], r["Variant"], metric] + vals)
        results[cls] = (spec, rows)
        print(f"{cls}: {len(rows)} DPS rows, {len({r['Skill'] for r in rows})} skills")
    write_xlsx(results, wspeeds, inp)


def rnd(v):
    return round(v, 4) if isinstance(v, float) else v


# ------------------------------------------------------------------ workbook
def write_xlsx(results, wspeeds, inp):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter as L
    from openpyxl.workbook.defined_name import DefinedName
    from openpyxl.worksheet.datavalidation import DataValidation

    F = "Arial"
    hdr = Font(name=F, bold=True, color="FFFFFF", size=10)
    body, bold = Font(name=F, size=10), Font(name=F, size=10, bold=True)
    fill = {k: PatternFill("solid", start_color=c) for k, c in
            (("id", "404040"), ("out", "1F3864"), ("model", "7F6000"), ("text", "595959"), ("in", "FFF2CC"))}
    wrap = Alignment(wrap_text=True, vertical="top")
    build = "unknown build"
    try:
        import subprocess
        build = subprocess.run(["git", "-C", ROOT, "log", "-1", "--format=%s"], capture_output=True, text=True).stdout.strip() or build
    except OSError:
        pass

    wb = Workbook()
    ws = wb.active
    ws.title = "README"
    for t, b in README_LINES(build):
        ws.append([t])
        ws.cell(ws.max_row, 1).font = bold if b else body
    ws.column_dimensions["A"].width = 140

    # ---- Inputs
    wi = wb.create_sheet("Inputs")
    wi.append(["Input", "Value", "Note"])
    for c in range(1, 4):
        wi.cell(1, c).font, wi.cell(1, c).fill = hdr, fill["id"]
    names = {}
    for key, label, default, note in INPUTS:
        val = inp.get(key) if key == "Generator" else default
        wi.append([label, val, note])
        r = wi.max_row
        wi.cell(r, 2).fill = fill["in"]
        wi.cell(r, 2).font = bold
        names[key] = f"In_{key}"
        wb.defined_names[f"In_{key}"] = DefinedName(f"In_{key}", attr_text=f"Inputs!$B${r}")
    first_w = wi.max_row + 3
    wi.cell(first_w - 1, 1, "Weapon speed by type (game data: ItemType innate Weapon_Speed_Percent_Bonus / _Reduction)").font = bold
    wi.append(["Weapon type", "Speed modifier", "Attacks per second at base 1.0"])
    hr = wi.max_row
    for c in range(1, 4):
        wi.cell(hr, c).font, wi.cell(hr, c).fill = hdr, fill["id"]
    for wname, mod in wspeeds.items():
        wi.append([wname, mod, None])
        r = wi.max_row
        wi.cell(r, 2).number_format = "+0%;-0%;0%"
        wi.cell(r, 3).value = f"=In_WeaponBaseAPS*(1+B{r})"
    last_w = wi.max_row
    wb.defined_names["In_WeaponTable"] = DefinedName("In_WeaponTable", attr_text=f"Inputs!$A${hr + 1}:$B${last_w}")
    wi.append([])
    wi.append(["Character attacks per second (computed)", None,
               "Equals weapon base x (1 + weapon modifier) x (1 + Attack Speed bonus). Every 'cast rate' below is this x the skill's own multiplier."])
    ra = wi.max_row
    wi.cell(ra, 1).font = bold
    wi.cell(ra, 2).value = "=In_WeaponBaseAPS*(1+VLOOKUP(In_WeaponType,In_WeaponTable,2,FALSE))*(1+In_ASBonus/100)"
    wi.cell(ra, 2).number_format = "0.000"
    wb.defined_names["In_APS"] = DefinedName("In_APS", attr_text=f"Inputs!$B${ra}")
    dv = DataValidation(type="list", formula1=f"$A${hr + 1}:$A${last_w}", allow_blank=False)   # no leading "=" in OOXML
    wi.add_data_validation(dv)
    dv.add(wi.cell([i for i, x in enumerate(INPUTS) if x[0] == "WeaponType"][0] + 2, 2))
    for col, wdt in zip("ABC", (40, 18, 110)):
        wi.column_dimensions[col].width = wdt

    for cls, (spec, rows) in results.items():
        # ---- terms sheet: per row, damage series by rank at speed 1, split by bucket and attack-speed exponent
        wt = wb.create_sheet(f"{cls} DPS terms")
        wt.append(["ID", "Bucket", "AS exponent k", "Skill", "Mode", "Variant"] + [f"R{x}" for x in RANKS])
        for c in range(1, 7 + len(RANKS)):
            wt.cell(1, c).font, wt.cell(1, c).fill = hdr, fill["id"]
        for r in rows:
            for (b, k), s in sorted(r["terms"].items()):
                wt.append([r["ID"], b, k, r["Skill"], r["Mode"], r["Variant"]] + [round(v, 6) for v in s])
        nt = max(2, wt.max_row)
        T = lambda col: f"'{cls} DPS terms'!${col}$2:${col}${nt}"  # noqa: E731
        T_R = f"'{cls} DPS terms'!$G$2:${L(6 + len(RANKS))}${nt}"
        wt.freeze_panes = "G2"
        for c, wdt in enumerate([8, 8, 8, 20, 9, 34], 1):
            wt.column_dimensions[L(c)].width = wdt

        # ---- DPS sheet
        wd = wb.create_sheet(f"{cls} DPS", 2)
        cols = ID_COLS + OUT_COLS + MODEL_COLS + TEXT_COLS
        C = {c: L(i + 1) for i, c in enumerate(cols)}
        wd.append(cols)
        for c in cols:
            cell = wd.cell(1, cols.index(c) + 1)
            cell.font, cell.alignment = hdr, Alignment(horizontal="center", vertical="center", wrap_text=True)
            cell.fill = fill["id"] if c in ID_COLS else fill["out"] if c in OUT_COLS else fill["model"] if c in MODEL_COLS else fill["text"]
        n = len(rows) + 1
        col = lambda c: f"${C[c]}$2:${C[c]}${n}"  # noqa: E731
        for i, r in enumerate(rows, 2):
            for c in ID_COLS + MODEL_COLS + TEXT_COLS:
                wd[f"{C[c]}{i}"] = r[c]
            x = lambda c: f"${C[c]}{i}"  # noqa: E731
            spd = f"IF({x('Speed source')}=\"Pet\",In_PetAPS,In_APS)"
            ok = f"{x('Quality')}<>\"Not derivable (hit count missing)\""
            bucket = lambda b: (f"SUMPRODUCT(({T('A')}={x('ID')})*({T('B')}=\"{b}\")*"  # noqa: E731
                                f"INDEX({T_R},0,In_Rank)*({spd}^{T('C')}))")
            iscast = f"{x('Type')}=\"cast\""
            f = {
                "Character APS": "=In_APS",
                "Skill attacks/s": f"={x('AS mult')}*{spd}^{x('AS k')}",
                "Cast time (s)": f"=IF({iscast},{x('Cast time')}*{spd}^{x('Cast time k')},\"\")",
                "Effective cooldown (s)": f"=IF(AND({iscast},{x('Cooldown')}>0),{x('Cooldown')}*(1-In_CDR/100),"
                                          f"IF(AND({iscast},{x('Charges')}>0),{x('Recharge')}*(1-In_CDR/100),\"\"))",
                "Casts per second": f"=IF({iscast},IF({x('Effective cooldown (s)')}=\"\",1/{x('Cast time (s)')},"
                                    f"MIN(1/{x('Cast time (s)')},1/{x('Effective cooldown (s)')})),"
                                    f"1/({x('Period')}*{spd}^{x('Period k')}))",
                "Direct dmg per cast": f"=IF(AND({ok},{x('Delivery')}<>\"Utility (no damage)\"),{bucket('Direct')},\"\")",
                "DoT dmg per cast": f"=IF(AND({ok},{x('Delivery')}<>\"Utility (no damage)\"),{bucket('DoT')},\"\")",
                "Dmg per cast": f"=IF({x('Direct dmg per cast')}=\"\",\"\",{x('Direct dmg per cast')}+{x('DoT dmg per cast')})",
                "Spam DPS": f"=IF(OR({x('Dmg per cast')}=\"\",NOT({iscast})),\"\",{x('Dmg per cast')}/{x('Cast time (s)')})",
                "Sustained DPS": f"=IF({x('Dmg per cast')}=\"\",\"\",{x('Dmg per cast')}*{x('Casts per second')})",
                "Sustained DPS (DoT refresh)": f"=IF({x('Dmg per cast')}=\"\",\"\",IF(AND({x('DoT dmg per cast')}>0,{x('DoT duration')}<>\"\"),"
                                               f"{x('Direct dmg per cast')}*{x('Casts per second')}+{x('DoT dmg per cast')}/{x('DoT duration')}"
                                               f"*MIN(1,{x('DoT duration')}*{x('Casts per second')}),{x('Sustained DPS')}))",
                "Spirit per second": f"=IF({x('Type')}=\"periodic\",0,({x('Spirit gen')}-{x('Spirit cost')}*(1-In_RCR/100))*{x('Casts per second')})",
                "Upper-bound dmg per cast": f"=IF({x('Delivery')}=\"Utility (no damage)\",\"\",{bucket('Upper')})",
                "Upper-bound DPS": f"=IF({x('Upper-bound dmg per cast')}=\"\",\"\",{x('Upper-bound dmg per cast')}*{x('Casts per second')})",
                "Absolute DPS": f"=IF({x('Sustained DPS')}=\"\",\"\",{x('Sustained DPS')}/100*In_WeaponDamage)",
            }
            gm = f"MATCH(In_Generator,{col('Key')},0)"
            gi = lambda c: f"INDEX({col(c)},{gm})"  # noqa: E731
            cost = f"{x('Spirit cost')}*(1-In_RCR/100)"
            nloop = f"MAX(0,({cost}-In_Regen*{x('Cast time (s)')})/({gi('Spirit gen')}+In_Regen*{gi('Cast time (s)')}))"
            f["Spirit loop DPS"] = (f"=IFERROR(IF(AND({x('Dmg per cast')}<>\"\",{iscast},{cost}>0,{x('Cooldown')}=0,{x('Charges')}=0),"
                                    f"({x('Dmg per cast')}+{nloop}*{gi('Dmg per cast')})/({x('Cast time (s)')}+{nloop}*{gi('Cast time (s)')}),\"\"),\"\")")
            for c, v in f.items():
                wd[f"{C[c]}{i}"] = v
            for c in cols:
                cell = wd[f"{C[c]}{i}"]
                cell.font = bold if c == "Skill" else body
                if c in OUT_COLS or c in ("AS mult", "Cast time", "Period", "Cooldown", "Recharge", "Spirit cost", "Spirit gen", "DoT duration"):
                    cell.number_format = "0.00"
        widths = {"ID": 7, "Class": 7, "Skill": 16, "Category": 10, "Form": 9, "Mode": 8, "Variant": 30, "Type": 8,
                  "Delivery": 12, "Gated by": 13, "Attack speed affects": 14, "Quality": 14, "Key": 30, "Components": 60, "Notes": 60}
        for c in cols:
            wd.column_dimensions[C[c]].width = widths.get(c, 10)
        wd.row_dimensions[1].height = 48
        wd.freeze_panes = wd[f"{C['Type']}2"]
        wd.auto_filter.ref = f"A1:{L(len(cols))}{n}"
        if cls == list(results)[0]:   # one generator list (first class); other classes can type a key
            dvg = DataValidation(type="list", formula1=f"'{cls} DPS'!${C['Key']}$2:${C['Key']}${n}")
            wi.add_data_validation(dvg)
            dvg.add(wi.cell([i for i, x in enumerate(INPUTS) if x[0] == "Generator"][0] + 2, 2))
    from openpyxl.workbook.properties import CalcProperties
    wb.calculation = CalcProperties(fullCalcOnLoad=True)   # formulas have no cached values until opened
    wb.save(os.path.join(OUT, "D4_S16_dps.xlsx"))


def README_LINES(build):
    return [
        ("Diablo IV skill DPS model (single target)", True),
        (f"Data: d4data datamine, {build} (live 3.3 = Season 16). Built by pipeline/src/scripts/dps_tables.py from pipeline/src/dps_spec/<class>.json.", False),
        ("Change any yellow cell on 'Inputs' (weapon, Attack Speed, CDR, cost reduction, Spirit regen, rank, generator) and every DPS recomputes.", False),
        ("", False),
        ("Units: damage is % of weapon damage (the tooltip number). DPS is % weapon damage per second against ONE target.", True),
        ("Not included: crits, Vulnerable, Overpower, gear, aspects, uniques, Paragon, passives, other skills' buffs. It compares skills' own numbers.", False),
        ("", False),
        ("Columns on '<Class> DPS'", True),
        ("Dmg per cast = Direct hits + DoT total per cast. DoT total = per-second rate x duration (both game data).", False),
        ("Cast time = 1 / (character attacks per second x the skill's own attack-speed multiplier), unless the spec says otherwise (channels, dashes).", False),
        ("Casts per second = 1 / cast time, capped by 1 / cooldown (or 1 / charge recharge) after CDR.", False),
        ("Spam DPS = Dmg per cast / cast time: what one cast is worth per second of casting, ignoring cooldown and Spirit.", False),
        ("Sustained DPS = Dmg per cast x casts per second. Assumes DoTs from repeated casts stack (each runs its full duration).", False),
        ("Sustained DPS (DoT refresh) = same, but a new cast only refreshes the DoT: DoT damage per second is capped at its rate.", False),
        ("Spirit loop DPS = spender alternating with the Generator input (enough generator casts to pay each spender cast).", False),
        ("Upper bound = every spawned projectile/strike hits, chance effects at expected value, conditional bonuses at max. Not a real expectation.", False),
        ("Quality: Data = every count/duration is a game formula; Data + tooltip = a count is read from tooltip text; Includes assumptions = see Components.", False),
        ("", False),
        ("Attack speed", True),
        ("Each skill's attack-speed formula (tAttackSpeed) is game data, e.g. Earth Spike = character APS x 1.5, Landslide x 1.25, Trample = constant 1.", False),
        ("Some damage values themselves contain attack speed: Lacerate's damage per cast scales with it; Lightning Storm and Stone Burst tick faster.", False),
        ("Animation breakpoints, cancel windows and travel time are not modelled.", False),
        ("Unofficial fan project; not affiliated with Blizzard.", False),
    ]


main()
