"""Merge datamine (S15 final 3.2.4 + S16 PTR 3.3.0.74145) with Blizzard's final 3.3.0 notes.

S16 FINAL value of a payload =  PTR value, overridden by a notes "from X to Y" row that
  (a) is on the same skill, (b) talks about damage in %, and (c) has X == that payload's S15 coefficient.
Blue rows in the notes are Blizzard's own marker for "changed from the PTR", so they are the expected overrides.

Outputs $D4_WORK/final.json = {skills, payload_rows, notes_numeric, notes_text, other_changes, validation}
"""
import json
import os
import re

WORK = os.environ.get("D4_WORK", "work")
from collections import defaultdict

dm = json.load(open(os.path.join(WORK, "datamine.json")))
ds = json.load(open(os.path.join(WORK, "dataset.json")))
changes = ds["changes"]


def norm(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


idx = {}
for r in dm:
    nm = r["s15"]["name"] or r["key"]
    idx[(r["class"], norm(nm))] = r
# aliases the notes use for skills whose in-game name differs slightly
ALIAS = {("Necromancer", "skeletonwarriors"): "skeletonwarrior"}


def find_skill(cls, ent):
    n = norm(ent)
    return idx.get((cls, n)) or idx.get((cls, ALIAS.get((cls, n), "")))


TOL = 0.51  # percentage points; notes round to whole percents
BAD_WORDS = re.compile(r"bonus|lucky|chance|reduction|healing|heal\b|armor|resist|barrier|per second|maximum life|"
                       r"damage taken|cooldown|cost|duration|radius|size|range|speed|stacks?|threshold|cap\b", re.I)


def pct_match(v, a):
    return a is not None and abs(a * 100 - v) < TOL


# ---------------------------------------------------------------- per-skill payload table
skills_out, payload_rows = [], []
notes_numeric, notes_text = [], []
claimed = defaultdict(list)   # (class, key) -> overlays applied

by_skill_notes = defaultdict(list)
unmatched_entities = set()
for c in changes:
    if c["category"] != "Skills":
        continue
    sk = find_skill(c["class"], c["entity"])
    if sk is None:
        unmatched_entities.add((c["class"], c["entity"]))
        continue
    by_skill_notes[(sk["class"], sk["key"])].append(c)

val = {"pairs_total": 0, "pairs_from_matches_S15": 0, "nonblue_total": 0, "nonblue_to_equals_PTR": 0,
       "blue_total": 0, "blue_applied": 0}
unexplained_ptr = []

for r in dm:
    a, b = r["s15"], r["s16"]
    k = (r["class"], r["key"])
    notes = by_skill_notes.get(k, [])
    overlays = {}   # payload id -> (final, note)
    flag_over = {}  # (payload id, flag) -> final
    cd_over = {}
    cost_over = {}
    for c in notes:
        s, t = c.get("s15"), c.get("s16")
        txt = c["metric"]
        if s and s.get("lo") is not None:
            fv = ("%g" % s["lo"])
            sents = re.split(r"(?<=[.!?])\s+", c["raw"])
            txt = next((x for x in sents if re.search(r"(?<![\d.])" + re.escape(fv) + r"\s*%", x)), txt)
        if not (s and t) or s.get("hi") is not None or t.get("hi") is not None or s["mult"] or t["mult"]:
            continue
        if s["pct"] and (re.search(r"damage|dmg", txt, re.I) or s["lo"] >= 25) and not BAD_WORDS.search(txt):
            val["pairs_total"] += 1
            hit = [pid for pid, p in a["payloads"].items() if pct_match(s["lo"], p["base"])]
            hit_flag = [(pid, f) for pid, p in a["payloads"].items() for f, v in p["by_flag"].items() if pct_match(s["lo"], v)]
            c["_matched"] = bool(hit or hit_flag)
            c["_hit"], c["_hit_flag"] = hit, hit_flag
            if hit or hit_flag:
                val["pairs_from_matches_S15"] += 1
            key_ = "blue" if c["blue"] else "nonblue"
            val[key_ + "_total"] += 1
            applied = False
            if not c["blue"]:
                ptr_vals = [b["payloads"].get(pid, {}).get("base") for pid in hit] + \
                           [b["payloads"].get(pid, {}).get("by_flag", {}).get(f, b["payloads"].get(pid, {}).get("base")) for pid, f in hit_flag]
                if any(pct_match(t["lo"], v) for v in ptr_vals):
                    val["nonblue_to_equals_PTR"] += 1
            for pid in hit:
                ptr = b["payloads"].get(pid, {}).get("base")
                base15 = a["payloads"][pid]["base"]
                # Override only post-PTR (blue) lines, and only payloads the PTR left untouched:
                # otherwise a variant-specific line can coincide with the base payload's value.
                if c["blue"] and ptr is not None and abs(ptr - base15) < 1e-9:
                    overlays[pid] = (t["lo"] / 100.0, c)
                    applied = True
            if c["blue"] and applied:
                val["blue_applied"] += 1
            c["_applied"] = applied
            for pid, f in hit_flag:
                if not hit and c["blue"]:   # variant-only match on a post-PTR line: flag-level override
                    pf = b["payloads"].get(pid, {}).get("by_flag", {}).get(f)
                    if pf is not None and abs(pf - a["payloads"][pid]["by_flag"][f]) < 1e-9:
                        flag_over[(pid, f)] = t["lo"] / 100.0
        elif re.search(r"cooldown", txt, re.I) and not s["pct"]:
            if a["cooldown"] is not None and abs(a["cooldown"] - s["lo"]) < 0.06:
                cd_over[c["raw"]] = t["lo"]
        elif re.search(r"\bcost\b", txt, re.I) and not s["pct"] and a["cost"] is not None and abs(a["cost"] - s["lo"]) < 0.06:
            cost_over[c["raw"]] = t["lo"]
    # ---- payload rows
    for pid in sorted(set(a["payloads"]) | set(b["payloads"]), key=lambda x: int(x)):
        pa, pb = a["payloads"].get(pid), b["payloads"].get(pid)
        v15 = pa["base"] if pa else None
        vptr = pb["base"] if pb else None
        if pid in overlays:
            vfin, src = overlays[pid][0], "PTR data + final notes override"
            if vptr is not None and abs(vptr - vfin) < 1e-6:
                src = "PTR data (confirmed by notes)"
        else:
            vfin = vptr
            if pa is None:
                src = "new in PTR"
            elif pb is None:
                src = "removed in PTR"
                vfin = None
            elif v15 != vptr:
                src = "PTR data (changed)"
            else:
                src = "unchanged"
        flags = {}
        for f in set((pa or {}).get("by_flag", {})) | set((pb or {}).get("by_flag", {})) | {ff for (pp, ff) in flag_over if pp == pid}:
            f15 = (pa or {}).get("by_flag", {}).get(f)
            fptr = (pb or {}).get("by_flag", {}).get(f)
            ffin = flag_over.get((pid, f), fptr if f in (pb or {}).get("by_flag", {}) else None)
            if pid in overlays and f not in (pb or {}).get("by_flag", {}) and f15 is None:
                ffin = None
            flags[f] = (f15, fptr, ffin)
        payload_rows.append({"class": r["class"], "skill": a["name"] or r["key"], "key": r["key"], "payload": pid,
                             "s15": v15, "s16_ptr": vptr, "s16_final": vfin, "source": src,
                             "formula_s15": pa["formula"] if pa else None, "formula_ptr": pb["formula"] if pb else None,
                             "flags": flags})
        if pa and pb and v15 is not None and vptr is not None and v15 != vptr and pid not in overlays and \
                not any(c.get("_matched") for c in notes):
            unexplained_ptr.append((r["class"], a["name"], pid, v15, vptr))
    rel = " | ".join(((c["scope"] + ": ") if c["scope"] else "") + c["raw"].replace("Before:", "B:").replace("Now:", "N:") + (" [post-PTR]" if c["blue"] else "") for c in notes)
    skills_out.append({"class": r["class"], "key": r["key"], "name": a["name"] or r["key"], "tag": a["tag"], "related_notes": rel,
                       "resource": a["resource"], "cost_s15": a["cost"], "cost_s16": b["cost"], "cd_s15": a["cooldown"], "cd_s16": b["cooldown"],
                       "charges_s15": a["charges"], "charges_s16": b["charges"],
                       "cd_override": list(cd_over.values()), "cost_override": list(cost_over.values()),
                       "n_notes": len(notes)})

# ---------------------------------------------------------------- notes tables
for c in changes:
    base = {"class": c["class"], "category": c["category"], "entity": c["entity"], "scope": c["scope"], "blue": c["blue"],
            "metric": c["metric"], "how": c["how"], "kind": c["kind"]}
    if c["s15"] and c["s16"]:
        notes_numeric.append({**base, "s15": c["s15"]["mid"], "s16": c["s16"]["mid"], "unit": c["unit"], "is_range": c["is_range"],
                              "mult": c["s15"]["mult"] or c["s16"]["mult"], "delta": c["delta"], "ratio": c["ratio"],
                              "matched_payload": ",".join(c.get("_hit", [])) if c.get("_matched") else ""})
    else:
        notes_text.append({**base, "raw": c["raw"]})

json.dump({"skills": skills_out, "payload_rows": payload_rows, "notes_numeric": notes_numeric, "notes_text": notes_text,
           "validation": val, "unmatched_entities": sorted(unmatched_entities), "unexplained_ptr": unexplained_ptr},
          open(os.path.join(WORK, "final.json"), "w"), indent=1)
print(json.dumps(val, indent=1))
print("unmatched note entities (category Skills):", sorted(unmatched_entities))
print("PTR payload diffs with no notes row matched:", len(unexplained_ptr))
for u in unexplained_ptr[:40]:
    print("  ", u)
print("skills", len(skills_out), "payload rows", len(payload_rows), "notes numeric", len(notes_numeric), "notes text", len(notes_text))
