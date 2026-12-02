"""Parse Blizzard 3.3.0 change rows (S15->S16) into numeric before/after records.

Inputs : $D4_WORK/changes.json (parse_notes.py)
Outputs: $D4_WORK/dataset.json  {changes}
"""
import json
import os
import re

WORK = os.environ.get("D4_WORK", "work")
from collections import defaultdict

changes_raw = json.load(open(os.path.join(WORK, "changes.json")))

# ---------------------------------------------------------------- numbers
N = r"(\d[\d,]*(?:\.\d+)?)(?:\s*-\s*(\d[\d,]*(?:\.\d+)?))?(%)?(\\?\[x\\?\]|\[\+\])?"
FROMTO = re.compile(r"from\s+" + N + r"\s*(?:\([^)]*\)\s*)?(?:[A-Za-z]+\s*)?(?:to|->|\u2192|-->)\s+" + N, re.I)
ANYNUM = re.compile(N)


def fnum(s):
    return float(s.replace(",", ""))


def mk(m, off):
    lo, hi, pct, x = m.group(off), m.group(off + 1), m.group(off + 2), m.group(off + 3)
    lo = fnum(lo)
    hi = fnum(hi) if hi else None
    mid = (lo + hi) / 2 if hi is not None else lo
    return {"lo": lo, "hi": hi, "mid": mid, "pct": bool(pct), "mult": bool(x and "x" in x)}


def pair_from_to(text):
    out = []
    for m in FROMTO.finditer(text):
        a, b = mk(m, 1), mk(m, 5)
        out.append((a, b))
    return out


def all_numbers(text):
    out = []
    for m in ANYNUM.finditer(text):
        out.append(mk(m, 1))
    return out


def unit_after(text, pos_end):
    m = re.match(r"\s*(seconds?|meters?|yards?|Spirit|Fury|Mana|Essence|Charges?|stacks?)", text[pos_end:], re.I)
    return m.group(1).lower() if m else ""


def kind_of(text):
    t = text.lower()
    if re.search(r"cooldown|cost|duration|recharge|spirit cost", t) and not re.search(r"damage", t):
        return "cooldown/cost/duration"
    if re.search(r"damage reduction|healing|heal |max(imum)? life|armor|barrier|resist|fortify|thorns|life limit", t) and not re.search(r"increased damage|bonus damage", t):
        return "defense/sustain"
    if re.search(r"damage|smash|swipe|bite|explosion|burning|poison|impact|dps|slam|punch|swarm|pillar|spike|fissure|hit", t):
        return "damage"
    if re.search(r"chance|lucky hit|crit", t):
        return "chance/crit"
    return "other"


# ---------------------------------------------------------------- change records
def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


recs = []
rows = [r for r in changes_raw if r["category"] != "Bug Fixes" and r["entity"]]
# Group Before/Now pairs inside same (class,cat,entity,path)
i = 0
while i < len(rows):
    r = rows[i]
    t = r["text"]
    scope = " > ".join(r["path"])
    base = {"class": r["class"], "category": r["category"], "entity": r["entity"], "scope": scope, "blue": r["blue"]}
    if t.startswith("Before:") and i + 1 < len(rows) and rows[i + 1]["text"].startswith("Now:") and \
            rows[i + 1]["entity"] == r["entity"] and rows[i + 1]["path"] == r["path"]:
        a_txt, b_txt = t[len("Before:"):].strip(), rows[i + 1]["text"][len("Now:"):].strip()
        an, bn = all_numbers(a_txt), all_numbers(b_txt)
        made = False
        if an and len(an) == len(bn):
            for x, y in zip(an, bn):
                if (x["lo"], x["hi"]) != (y["lo"], y["hi"]):
                    recs.append({**base, "metric": b_txt[:220], "s15": x, "s16": y, "how": "before/now", "raw": f"Before: {a_txt} || Now: {b_txt}"})
                    made = True
        if not made:
            recs.append({**base, "metric": b_txt[:220], "s15": None, "s16": None, "how": "text-only (restructured)", "raw": f"Before: {a_txt} || Now: {b_txt}"})
        i += 2
        continue
    pairs = pair_from_to(t)
    if pairs:
        for a, b in pairs:
            recs.append({**base, "metric": t[:220], "s15": a, "s16": b, "how": "from-to", "raw": t})
    elif not t.startswith(("Before:", "Now:")) and not re.fullmatch(r".*Variant|.*Upgrade", t):
        recs.append({**base, "metric": t[:220], "s15": None, "s16": None, "how": "text-only", "raw": t})
    i += 1

for r in recs:
    r["kind"] = kind_of(r["metric"])
    a, b = r["s15"], r["s16"]
    if a and b:
        r["delta"] = round(b["mid"] - a["mid"], 4)
        r["ratio"] = round(b["mid"] / a["mid"], 4) if a["mid"] else None
        r["unit"] = "%" if (a["pct"] or b["pct"]) else ""
        r["is_range"] = a["hi"] is not None or b["hi"] is not None
    else:
        r["delta"] = r["ratio"] = None
        r["unit"] = ""
        r["is_range"] = False


json.dump({"changes": recs}, open(os.path.join(WORK, "dataset.json"), "w"), indent=1)
print("change records:", len(recs), "numeric:", sum(1 for r in recs if r["s15"]), "text-only:", sum(1 for r in recs if not r["s15"]))
