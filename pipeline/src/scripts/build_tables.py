"""Turn $D4_WORK/final.json into flat tables (tables.json) for the spreadsheet."""
import json
import math
import os
import re
from collections import defaultdict

WORK = os.environ.get("D4_WORK", "work")
F = json.load(open(os.path.join(WORK, "final.json")))

pr_by_skill = defaultdict(list)
for p in F["payload_rows"]:
    pr_by_skill[p["key"]].append(p)


def pct(v):
    return None if v is None else round(v * 100, 2)


def ratio(a, b):
    return None if a in (None, 0) or b is None else round(b / a, 4)


skills_rows, class_stat = [], defaultdict(lambda: defaultdict(int))
for sk in F["skills"]:
    rows = pr_by_skill[sk["key"]]
    res = [r for r in rows if r["s15"] is not None or r["s16_final"] is not None]
    prim = next((r for r in sorted(res, key=lambda r: int(r["payload"])) if (r["s15"] or 0) > 0), None)
    changed = [r for r in rows if r["s15"] is not None and r["s16_final"] is not None and abs(r["s16_final"] - r["s15"]) > 1e-6]
    new_or_removed = [r for r in rows if r["source"] in ("new in PTR", "removed in PTR")]
    ups = [r for r in changed if r["s16_final"] > r["s15"]]
    downs = [r for r in changed if r["s16_final"] < r["s15"]]
    direction = "No payload change" if not changed else ("Buff" if not downs else ("Nerf" if not ups else "Mixed"))
    big = max(changed, key=lambda r: abs(math.log(r["s16_final"] / r["s15"])) if r["s15"] and r["s16_final"] else 0) if changed else None
    srcs = {r["source"] for r in changed}
    peak = max((r for r in res if (r["s15"] or 0) > 0), key=lambda r: r["s15"], default=None)
    if not changed:
        source = "Unchanged in data"
        if sk["n_notes"]:
            source = "No base-% change; notes list other changes"
    elif any("override" in s for s in srcs):
        source = "PTR data + final notes override"
    elif any("confirmed" in s for s in srcs):
        source = "PTR data (confirmed by final notes)"
    else:
        source = "PTR data"
    cd_final = sk["cd_override"][-1] if sk["cd_override"] else sk["cd_s16"]
    cost_final = sk["cost_override"][-1] if sk["cost_override"] else sk["cost_s16"]
    # unlinked numeric notes (displayed totals that no single payload equals)
    unl = [n for n in F["notes_numeric"] if n["class"] == sk["class"] and n["category"] == "Skills" and n["entity"] == sk["name"]
           and n["unit"] == "%" and not n["matched_payload"] and not n["is_range"] and n["kind"] == "damage"]
    skills_rows.append({
        "Class": sk["class"], "Skill": sk["name"], "Category": sk["tag"].replace("_", " "), "Resource": sk["resource"] or "",
        "Cost S15": sk["cost_s15"], "Cost S16": cost_final, "Cooldown S15 (s)": sk["cd_s15"], "Cooldown S16 (s)": cd_final,
        "Lowest-ID payload S15 (%)": pct(prim["s15"]) if prim else None,
        "Lowest-ID payload S16 (%)": pct(prim["s16_final"]) if prim else None,
        "Lowest-ID payload ×": ratio(prim["s15"], prim["s16_final"]) if prim else None,
        "Peak payload S15 (%)": pct(peak["s15"]) if peak else None,
        "Peak payload S16 (%)": pct(peak["s16_final"]) if peak else None,
        "Peak payload ×": ratio(peak["s15"], peak["s16_final"]) if peak else None,
        "Payloads changed": f"{len(changed)} of {len(rows)}" + (f" (+{sum(1 for r in new_or_removed if r['source']=='new in PTR')} new, -{sum(1 for r in new_or_removed if r['source']=='removed in PTR')} removed)" if new_or_removed else ""),
        "Largest payload change": (f"{pct(big['s15'])}% → {pct(big['s16_final'])}% (×{ratio(big['s15'], big['s16_final'])})" if big else ""),
        "Direction": direction,
        "Source of S16 value": source,
        "Notes-quoted damage changes not linkable to one payload": "; ".join(f"{n['s15']:g}% → {n['s16']:g}% ({n['scope'] or 'base'})" for n in unl),
        "Related patch-note lines": sk["related_notes"][:900],
    })
    cs = class_stat[sk["class"]]
    cs["skills"] += 1
    cs[direction] += 1
    if changed:
        cs["changed_ratios"] = cs["changed_ratios"] if isinstance(cs["changed_ratios"], list) else []
        cs["changed_ratios"].append(ratio(big["s15"], big["s16_final"]))
    if sk["n_notes"]:
        cs["with_notes"] += 1
    if abs((cd_final or 0) - (sk["cd_s15"] or 0)) > 1e-6 or abs((cost_final or 0) - (sk["cost_s15"] or 0)) > 1e-6:
        cs["cost_or_cd_changed"] += 1

# ---- payload sheet
payload_rows = []
for p in F["payload_rows"]:
    fl = "; ".join(f"{f}: {pct(a)}→{pct(b)}→{pct(c)}" for f, (a, b, c) in sorted(p["flags"].items()) if (a, b, c) != (None, None, None))
    d = None if p["s15"] is None or p["s16_final"] is None else round((p["s16_final"] - p["s15"]) * 100, 2)
    payload_rows.append({"Class": p["class"], "Skill": p["skill"], "Payload ID": int(p["payload"]), "S15 (%)": pct(p["s15"]),
                         "S16 PTR (%)": pct(p["s16_ptr"]), "S16 final (%)": pct(p["s16_final"]), "Δ (pp)": d,
                         "×": ratio(p["s15"], p["s16_final"]), "Source": p["source"],
                         "Upgrade/variant flags (S15→PTR→final, %)": fl, "S15 formula": p["formula_s15"] or ""})

# ---- class summary
cls_rows = []
for c, st in sorted(class_stat.items()):
    r = sorted(x for x in (st.get("changed_ratios") or []) if x)
    med = r[len(r) // 2] if r else None
    cls_rows.append({"Class": c, "Skills": st["skills"], "Skills with a payload change": st["skills"] - st["No payload change"],
                     "Buffed": st["Buff"], "Nerfed": st["Nerf"], "Mixed": st["Mixed"],
                     "Skills with cost/cooldown change": st["cost_or_cd_changed"],
                     "Skills mentioned in patch notes": st["with_notes"],
                     "Median ratio of each changed skill's biggest payload": med})

# ---- notes
notes_num = [{"Class": n["class"], "Category": n["category"], "Entity": n["entity"], "Scope": n["scope"], "Post-PTR change": "yes" if n["blue"] else "",
              "S15": n["s15"], "S16": n["s16"], "Unit": n["unit"] + ("[x]" if n["mult"] else ""), "Range value (midpoint)": "yes" if n["is_range"] else "",
              "Δ": n["delta"], "×": n["ratio"], "Linked to skill payload": n["matched_payload"], "Patch-note line": n["metric"][:400]} for n in F["notes_numeric"]]
notes_txt = [{"Class": n["class"], "Category": n["category"], "Entity": n["entity"], "Scope": n["scope"], "Post-PTR change": "yes" if n["blue"] else "",
              "Patch-note line": n["raw"][:600]} for n in F["notes_text"]]

json.dump({"skills": skills_rows, "payloads": payload_rows, "classes": cls_rows, "notes_numeric": notes_num, "notes_text": notes_txt,
           "validation": F["validation"]}, open(os.path.join(WORK, "tables.json"), "w"), indent=1)

print("skills", len(skills_rows), "payload rows", len(payload_rows), "notes num", len(notes_num), "notes txt", len(notes_txt))
for r in cls_rows:
    print(r)
from collections import Counter
print(Counter(r["Direction"] for r in skills_rows))
print(Counter(r["Source of S16 value"] for r in skills_rows))
print("primary unresolved:", sum(1 for r in skills_rows if r["Lowest-ID payload S15 (%)"] is None))
