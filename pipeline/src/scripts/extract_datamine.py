"""Extract per-skill numbers from the d4data datamine for two builds and diff them.

Usage: python3 -I extract_datamine.py <s15_root> <s16_root> <roster.json> <out.json>
  roots are checked-out d4data branches (3.2 = S15 final 3.2.4, 3.3_ptr = S16 PTR 3.3.0.74145)

What is computed (all at skill rank 1, i.e. Table(34,1)=1 => coefficient == in-game base %):
  * every damage payload's scalar formula, evaluated with all upgrade flags OFF ("base")
  * the same payload evaluated once per upgrade flag (Mod.UpgradeA, Mod.Upgrade1, ...) turned ON alone
  * cooldown, resource cost, charges
Formulas that depend on something we cannot resolve (affixes, attack speed, ...) are stored as null.
"""
import json
import os
import re
import sys

S15 = S16 = ROSTER = OUT = None   # set from argv in __main__ (the module is also imported by rank_tables.py)


# ------------------------------------------------------------------ formula evaluator
class Unresolved(Exception):
    pass


TOK = re.compile(
    r'\s*(?:(?P<num>(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?)'
    r'|(?P<id>[A-Za-z_][A-Za-z_0-9\.#]*(?:\.?"[^"]*")?)'
    r'|(?P<op><=|>=|==|!=|&&|\|\||[-+*/(),?:<>!]))')


def tokenize(s):
    pos, out = 0, []
    s = s.strip()
    while pos < len(s):
        m = TOK.match(s, pos)
        if not m or m.end() == pos:
            raise Unresolved("tokenize: " + s[pos:pos + 20])
        pos = m.end()
        for k in ("num", "id", "op"):
            if m.group(k) is not None:
                out.append((k, m.group(k)))
    return out


POWER_SF = {}


def power_sf(root, name):
    key = (root, name)
    if key not in POWER_SF:
        path = f"{root}/json/base/meta/Power/{name}.pow.json"
        POWER_SF[key] = sf_list(json.load(open(path))) if os.path.exists(path) else None
    return POWER_SF[key]


class Ctx:
    def __init__(self, sf, tables, flags, root=None, rank=1, aps=1.0, power_as=1.0, zero=()):
        self.sf, self.tables, self.flags, self.root, self.rank = sf, tables, flags, root, rank
        self.aps, self.power_as, self.zero = aps, power_as, zero   # attack speed inputs; ids taken as 0 (dps_tables.py)
        self.memo = {}
        self.stack = set()

    def sf_val(self, n):
        if n in self.memo:
            return self.memo[n]
        if n in self.stack or n >= len(self.sf) or not self.sf[n]:
            raise Unresolved(f"SF_{n}")
        self.stack.add(n)
        try:
            v = evaluate(self.sf[n], self)
        finally:
            self.stack.discard(n)
        self.memo[n] = v
        return v


def evaluate(text, ctx):
    if text is None or text.strip() == "":
        raise Unresolved("empty")
    toks = tokenize(text)
    i = [0]

    def peek():
        return toks[i[0]] if i[0] < len(toks) else (None, None)

    def eat(v=None):
        t = toks[i[0]]
        i[0] += 1
        return t

    # Grammar (empirically calibrated to the game: ternary binds tighter than +/- but looser than * and /):
    #   top := or ['?' tern ':' tern]        (low-precedence form, e.g.  X > 0 ? a : b)
    #   add := tern (('+'|'-') tern)*       tern := mul ['?' tern ':' tern]
    # Calibration: "1 + Mod.Flag ? SF_15 : 0" must equal 1 + (Mod.Flag ? SF_15 : 0)  (Boulder = 60% in-game)
    #              "Mod.C ? (A * B) : D * B" must equal  C ? (A*B) : (D*B)
    def parse_top():
        c = parse_or()
        if peek() == ("op", "?"):
            eat()
            a = parse_tern()
            if peek() != ("op", ":"):
                raise Unresolved("ternary")
            eat()
            b = parse_tern()
            return lambda: a() if c() else b()
        return c

    def parse_tern():
        c = parse_mul()
        if peek() == ("op", "?"):
            eat()
            a = parse_tern()
            if peek() != ("op", ":"):
                raise Unresolved("ternary")
            eat()
            b = parse_tern()
            return lambda: a() if c() else b()
        return c

    def parse_or():
        l = parse_and()
        while peek() == ("op", "||"):
            eat()
            r = parse_and()
            l = (lambda l=l, r=r: 1.0 if (l() or r()) else 0.0)
        return l

    def parse_and():
        l = parse_cmp()
        while peek() == ("op", "&&"):
            eat()
            r = parse_cmp()
            l = (lambda l=l, r=r: 1.0 if (l() and r()) else 0.0)
        return l

    def parse_cmp():
        l = parse_add()
        while peek()[0] == "op" and peek()[1] in ("<", ">", "<=", ">=", "==", "!="):
            op = eat()[1]
            r = parse_add()
            f = {"<": lambda a, b: a < b, ">": lambda a, b: a > b, "<=": lambda a, b: a <= b,
                 ">=": lambda a, b: a >= b, "==": lambda a, b: a == b, "!=": lambda a, b: a != b}[op]
            l = (lambda l=l, r=r, f=f: 1.0 if f(l(), r()) else 0.0)
        return l

    def parse_add():
        l = parse_tern()
        while peek()[0] == "op" and peek()[1] in ("+", "-"):
            op = eat()[1]
            r = parse_tern()
            l = (lambda l=l, r=r: l() + r()) if op == "+" else (lambda l=l, r=r: l() - r())
        return l

    def parse_mul():
        l = parse_unary()
        while peek()[0] == "op" and peek()[1] in ("*", "/"):
            op = eat()[1]
            r = parse_unary()
            if op == "*":
                l = (lambda l=l, r=r: l() * r())
            else:
                def div(l=l, r=r):
                    d = r()
                    if d == 0:
                        raise Unresolved("div0")
                    return l() / d
                l = div
        return l

    def parse_unary():
        if peek() == ("op", "-"):
            eat()
            x = parse_unary()
            return lambda: -x()
        if peek() == ("op", "!"):
            eat()
            x = parse_unary()
            return lambda: 0.0 if x() else 1.0
        return parse_primary()

    def parse_primary():
        k, v = eat()
        if k == "num":
            return lambda v=float(v): v
        if k == "op" and v == "(":
            e = parse_top()
            if eat() != ("op", ")"):
                raise Unresolved("paren")
            return e
        if k == "id":
            if peek() == ("op", "("):
                eat()
                args = []
                if peek() != ("op", ")"):
                    while True:
                        args.append(parse_top())
                        if peek() == ("op", ","):
                            eat()
                            continue
                        break
                if eat() != ("op", ")"):
                    raise Unresolved("call")
                return make_call(v, args)
            return make_id(v)
        raise Unresolved("primary " + str(v))

    def make_call(name, args):
        n = name.lower()
        if n == "table":
            def f():
                t, r = int(args[0]()), int(args[1]())
                tab = ctx.tables[t]
                return tab[max(0, min(r, len(tab) - 1))]
            return f
        stub = {"affixisequipped": 0.0, "getcollectiblepowerequippedslotindex": -1.0, "paragonglyphaffixisactive": 0.0,
                "getbonusmaxchargesforpower": 0.0, "skillrank": 0.0}.get(n)
        if stub is not None:
            return lambda s=stub: s
        fn = {"min": min, "max": max, "floor": lambda *a: float(int(a[0] // 1)), "ceil": lambda *a: -float(int(-a[0] // 1)),
              "abs": abs, "round": lambda *a: float(round(a[0])), "pow": lambda *a: float(a[0] ** a[1])}.get(n)
        if fn is None:
            raise Unresolved("func " + name)
        return lambda: fn(*[a() for a in args])

    def make_id(name):
        m = re.fullmatch(r"SF_(\d+)", name)
        if m:
            n = int(m.group(1))
            return lambda: ctx.sf_val(n)
        if name.lower() == "slevel":
            return lambda: float(ctx.rank)   # skill rank (1 unless rank_tables.py asks for another)
        m = re.fullmatch(r'PowerTag\.(\w+)\.?"Script Formula (\d+)"', name)
        if m:
            other, n = m.group(1), int(m.group(2))
            if re.search(r"(Passive|Talent|Paragon|Legendary|Unique|Aspect|Glyph|Boon|Oath|Tempering|Enchant|Spiritborn_Hall)", other, re.I):
                return lambda: 0.0   # bonus from a passive / paragon / gear that the base reading assumes is not present

            def xref():
                sf2 = power_sf(ctx.root, other)
                if sf2 is None:
                    raise Unresolved("PowerTag." + other)
                return Ctx(sf2, ctx.tables, ctx.flags, ctx.root, ctx.rank, ctx.aps, ctx.power_as, ctx.zero).sf_val(n)
            return xref
        m = re.fullmatch(r"Mod\.(\w+)", name)
        if m:
            return lambda f=m.group(1): 1.0 if f in ctx.flags else 0.0
        if name == "PowerFinalizedAttackSpeed":
            return lambda: ctx.power_as  # tooltips are shown at neutral attack speed (Lacerate 600% only works with 1.0)
        if name == "Attacks_Per_Second_Total":
            return lambda: ctx.aps
        if name in ctx.zero:
            return lambda: 0.0
        if re.search(r"(_Bonus|Bonus_|Potency|Percent_Bonus)", name) and not name.startswith(("Affix", "SNO")):
            return lambda: 0.0          # generic "% bonus from gear/paragon" terms: no bonus in the base reading
        def bad():
            raise Unresolved(name)
        return bad

    f = parse_top()
    if i[0] != len(toks):
        raise Unresolved("trailing")
    return f()


REASONS = {}


def try_eval(text, ctx):
    try:
        v = evaluate(text, ctx)
        return round(float(v), 6)
    except Unresolved as e:
        REASONS[str(e)] = REASONS.get(str(e), 0) + 1
        return None
    except (IndexError, ZeroDivisionError, OverflowError, TypeError) as e:
        REASONS["EXC " + type(e).__name__] = REASONS.get("EXC " + type(e).__name__, 0) + 1
        return None


# ------------------------------------------------------------------ extraction
def sf_list(p):
    return [((x or {}).get("tFormula") or {}).get("value", "") if x else "" for x in (p.get("ptScriptFormulas") or [])]


def read_tables(root):
    g = json.load(open(f"{root}/json/base/meta/GameBalance/PowerFormulaTables.gam.json"))
    return [e["flValue"] for e in g["ptData"][0]["tEntries"]]


def clean(s):
    s = re.sub(r"\{[^}]*\}", "", s or "")
    return re.sub(r"\s+", " ", s).strip()


RES = {}


def extract(root, base, tables):
    path = f"{root}/json/base/meta/Power/{base}.pow.json"
    p = json.load(open(path))
    sf = sf_list(p)
    flags = sorted({m for s in sf for m in re.findall(r"Mod\.(\w+)", s)})
    ctx0 = Ctx(sf, tables, set(), root)
    rec = {"file": base, "flags": flags}
    # name / desc
    stl = f"{root}/json/enUS_Text/meta/StringList/Power_{base}.stl.json"
    if not os.path.exists(stl):   # case differences (e.g. Druid_landslide -> Power_Druid_Landslide)
        low = {f.lower(): f for f in os.listdir(os.path.dirname(stl))}
        hit = low.get(os.path.basename(stl).lower())
        if hit:
            stl = os.path.join(os.path.dirname(stl), hit)
    rec["name"], rec["desc"], rec["rank_desc"] = None, "", ""
    if os.path.exists(stl):
        for e in json.load(open(stl))["arStrings"]:
            if e["szLabel"] == "name":
                rec["name"] = e["szText"]
            elif e["szLabel"] == "desc":
                rec["desc"] = e["szText"]
            elif e["szLabel"] == "rankup_desc":
                rec["rank_desc"] = e["szText"]
    rec["resource"] = None
    m = re.search(r"\{c_label\}([A-Za-z ]+?) Cost", rec["desc"])
    if m:
        rec["resource"] = m.group(1).strip()
    m = re.search(r"\{c_label\}Cooldown", rec["desc"])
    # variant text: {if:Mod.X} ... {/if}
    rec["flag_text"] = {f: clean(t) for f, t in re.findall(r"\{if:Mod\.(\w+)\}(.*?)\{/if\}", rec["rank_desc"], flags=re.S)}
    tag = ((p.get("tPrimaryTag") or {}).get("gbidSkillTag") or {}).get("name", "")
    rec["tag"] = tag.replace("Skill_Primary_", "")
    # cost / cooldown / charges
    costs = p.get("arResourceCosts") or []
    rec["cost"] = try_eval((costs[0]["tInitialCost"]["value"] if costs else "0"), ctx0) if costs else 0.0
    rec["cost_type"] = costs[0]["eType"] if costs else None
    rec["cooldown"] = try_eval(p["tCooldownTime"]["value"], ctx0)
    rec["cooldown_by_flag"] = {f: try_eval(p["tCooldownTime"]["value"], Ctx(sf, tables, {f}, root)) for f in flags}
    rec["cost_by_flag"] = {f: try_eval(costs[0]["tInitialCost"]["value"], Ctx(sf, tables, {f}, root)) for f in flags} if costs else {}
    rec["charges"] = try_eval((p.get("tMaxCharges") or {}).get("value", "0"), ctx0)
    # payloads
    pls = {}
    for pl in p.get("arPayloads") or []:
        txt = ((pl.get("tDamage") or {}).get("tHitpointScalar") or {}).get("value", "0")
        if txt.strip() in ("", "0"):
            continue
        pid = str(pl["dwPayloadId"])
        base_v = try_eval(txt, ctx0)
        byflag = {}
        for f in flags:
            v = try_eval(txt, Ctx(sf, tables, {f}, root))
            if v != base_v:
                byflag[f] = v
        pls[pid] = {"formula": txt, "base": base_v, "by_flag": byflag, "forced_type": pl.get("eForcedDamageType"),
                    "class_scalar": pl.get("eClassBaseDamageScalar"), "has_buff": bool([b for b in (pl.get("arBuffsToApply") or []) if b])}
    rec["payloads"] = pls
    return rec


def candidates(k):
    yield k
    yield re.sub(r"_NEW$", "", k)
    yield re.sub(r"^X1_", "", k)
    yield "X1_" + re.sub(r"^X1_", "", k)
    yield re.sub(r"^(\w+?)_(PreTrail)", r"\1_", k)


def main():
    roster = json.load(open(ROSTER))
    files = {f[:-len(".pow.json")] for f in os.listdir(f"{S15}/json/base/meta/Power")}
    t15, t16 = read_tables(S15), read_tables(S16)
    out = []
    for item in roster:
        key = item["key"]
        base = next((x for x in candidates(key) if x in files), None)
        if base is None:
            out.append({"class": item["class"], "key": key, "error": "no S15 power file"})
            continue
        a = extract(S15, base, t15)
        has16 = os.path.exists(f"{S16}/json/base/meta/Power/{base}.pow.json")
        b = extract(S16, base, t16) if has16 else None
        out.append({"class": item["class"], "key": key, "file": base, "s15": a, "s16": b})
    json.dump(out, open(OUT, "w"), indent=1)
    print("skills:", len(out), "with S16 file:", sum(1 for r in out if r.get("s16")))
    print("top unresolved reasons:", sorted(REASONS.items(), key=lambda kv: -kv[1])[:25])


if __name__ == "__main__":
    S15, S16, ROSTER, OUT = sys.argv[1:5]
    main()
