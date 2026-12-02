"""Parse Blizzard 3.3.0 'Balance and Class Updates' HTML into flat change rows.

Output: $D4_WORK/changes.json  (list of dicts)
Each row: class, category (h4), entity (p), path (nested li parents), text, blue (bool)
Hierarchy comes from the HTML: h3=class, h4=category, p=entity, ul/li nesting=path.
"""
import os
WORK = os.environ.get("D4_WORK", "work")
import json
import re
from bs4 import BeautifulSoup

SRC = os.path.join(WORK, "notes.html")
OUT = os.path.join(WORK, "changes.json")

soup = BeautifulSoup(open(SRC, encoding="utf8").read(), "lxml")
start = soup.find("h2", string=lambda t: t and "Balance and Class Updates" in t)

BLUE = "rgb(65,105,225)"


def is_blue(el):
    for sp in el.find_all(["span", "strong", "em"], recursive=True):
        if BLUE in (sp.get("style") or "").replace(" ", ""):
            return True
    return False


def li_own_text(li):
    """Text of an li excluding nested ul."""
    parts = []
    for c in li.children:
        if getattr(c, "name", None) == "ul":
            continue
        parts.append(c.get_text(" ", strip=True) if hasattr(c, "get_text") else str(c).strip())
    return re.sub(r"\s+", " ", " ".join(p for p in parts if p)).strip()


rows = []
cls = cat = ent = None


def walk_ul(ul, path):
    for li in ul.find_all("li", recursive=False):
        own = li_own_text(li)
        own_blue = any(
            BLUE in (sp.get("style") or "").replace(" ", "")
            for sp in li.find_all(["span", "strong", "em"], recursive=True)
            if sp.find_parent("li") is li
        )
        sub = li.find("ul", recursive=False)
        rows.append({"class": cls, "category": cat, "entity": ent, "path": list(path),
                     "text": own, "blue": own_blue, "has_children": sub is not None})
        if sub is not None:
            walk_ul(sub, path + [own])


for sib in start.next_siblings:
    n = getattr(sib, "name", None)
    if n == "h2":
        break
    if n == "h3":
        cls = sib.get_text(strip=True); cat = ent = None
    elif n == "h4":
        cat = sib.get_text(strip=True); ent = None
    elif n == "p":
        t = re.sub(r"\s+", " ", sib.get_text(" ", strip=True))
        if t:
            ent = t
    elif n == "blockquote":
        rows.append({"class": cls, "category": cat, "entity": ent, "path": [],
                     "text": "[DEV NOTE] " + re.sub(r"\s+", " ", sib.get_text(" ", strip=True)),
                     "blue": False, "has_children": False})
    elif n == "ul":
        walk_ul(sib, [])

json.dump(rows, open(OUT, "w"), indent=1)
print(len(rows), "rows")
from collections import Counter
print(Counter((r["class"], r["category"]) for r in rows).most_common(12))
