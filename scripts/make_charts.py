"""Render the README charts from the workbook (light + dark PNG for each).

Usage:  python scripts/make_charts.py            (run from the repo root)
Reads:  data/D4_S15_vs_S16_skill_damage.xlsx
Writes: assets/png/<name>-light.png and assets/png/<name>-dark.png

Colour: blue = buff / increase, red = nerf / decrease (diverging pair, gray midpoint).
Both pairs were checked with a colour-vision-deficiency validator against their surface.
"""
import sys
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import matplotlib.patheffects as pe
import pandas as pd
from matplotlib import font_manager as fm
from matplotlib.colors import LinearSegmentedColormap

ROOT = Path(__file__).resolve().parent.parent
XLSX = ROOT / "data" / "D4_S15_vs_S16_skill_damage.xlsx"
OUT = ROOT / "assets" / "png"
OUT.mkdir(parents=True, exist_ok=True)

for f in Path("/usr/share/fonts/opentype/inter").glob("Inter-*.otf"):
    fm.fontManager.addfont(str(f))
FONT = "Inter" if any(f.name == "Inter" for f in fm.fontManager.ttflist) else "DejaVu Sans"

THEMES = {
    "light": dict(surface="#ffffff", ink="#191919", ink2="#666666", grid="#e7e7e7", axis="#c2c2c2",
                  up="#257de0", down="#ec4647", mid="#efefef", up_hi="#0e3d7e", down_hi="#8c1f20"),
    "dark": dict(surface="#191919", ink="#efefef", ink2="#9c9c9c", grid="#303030", axis="#474747",
                 up="#338ced", down="#eb6263", mid="#383838", up_hi="#b6d5f8", down_hi="#f7c1c1"),
}


def load():
    notes = pd.read_excel(XLSX, sheet_name="Notes - numeric")
    text = pd.read_excel(XLSX, sheet_name="Notes - text only")
    skills = pd.read_excel(XLSX, sheet_name="Skills")
    return notes, text, skills


def is_damage_scope(s):
    s = str(s)
    return "Damage" in s and s != "Damage Reduction"


STAT_GROUP = {
    "Damage": "Damage", "Damage per Stack": "Damage", "Max Damage Bonus": "Damage",
    "Damage vs Debuffed": "Damage", "Damage vs Crowd Controlled": "Damage",
    "Critical Strike Damage": "Damage", "Poison Conversion": "Damage", "Projectile Count": "Damage",
    "Summon Count": "Damage", "Potency": "Damage", "Unspecified Bonus": "Other",
    "Duration": "Timing", "Cooldown Speed": "Timing", "Cast Speed": "Timing",
    "Activation Threshold": "Timing", "Max Stacks": "Timing", "Duration & Area of Effect": "Timing",
    "Resource Cost": "Resource", "Max Resource": "Resource", "Resource Generation": "Resource",
    "Maximum Life": "Defense", "Healing": "Defense", "Damage Reduction": "Defense",
    "Resistance": "Defense", "Barrier": "Defense", "Armor": "Defense",
    "Damage & Damage Reduction": "Damage",
    "Proc Chance": "Chance", "Lucky Hit Chance": "Chance",
}
SOURCE_GROUP = {
    "Skills": "Skills", "Paragon": "Paragon", "Legendary Aspects": "Aspects",
    "Unique Items": "Unique items", "Talisman": "Talismans",
}


def style(t):
    plt.rcParams.update({
        "font.family": FONT, "font.size": 9.5, "text.color": t["ink"], "axes.labelcolor": t["ink2"],
        "xtick.color": t["ink2"], "ytick.color": t["ink2"], "axes.edgecolor": t["axis"],
        "figure.facecolor": t["surface"], "axes.facecolor": t["surface"], "savefig.facecolor": t["surface"],
    })


def header(fig, t, title, sub, y=0.985):
    fig.text(0.035, y, title, fontsize=15, fontweight="bold", color=t["ink"], va="top")
    fig.text(0.035, y - 0.047 * (7.0 / fig.get_figheight()), sub, fontsize=9.5, color=t["ink2"], va="top")


def footer(fig, t, text):
    fig.text(0.035, 0.012, textwrap.fill(text, 150), fontsize=8, color=t["ink2"], va="bottom", linespacing=1.4)


def clean(ax, t, grid_axis="x"):
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(t["axis"])
    ax.tick_params(length=0)
    ax.grid(axis=grid_axis, color=t["grid"], linewidth=0.8)
    ax.set_axisbelow(True)


def class_table(notes, skills, text):
    dmg = notes[notes["Scope"].map(is_damage_scope) & notes["×"].notna()]
    rows = []
    for c, g in notes.groupby("Class"):
        sk = skills[skills["Class"] == c]
        rows.append(dict(
            cls=c, up=int((g["Positive or Negative change"] == "Positive").sum()),
            down=int((g["Positive or Negative change"] == "Negative").sum()),
            med=float(dmg[dmg["Class"] == c]["×"].median()), n=int((dmg["Class"] == c).sum()),
            changed=int((sk["Direction"] != "No payload change").sum()), total=len(sk),
            rework=int((text["Class"] == c).sum()),
        ))
    df = pd.DataFrame(rows).sort_values("med", ascending=False).reset_index(drop=True)
    return df, dmg


# 0 ─ hero banner (theme-independent: it carries its own dark surface) ─────────────────────────
def chart_hero(notes, skills, text, payloads):
    from matplotlib.patches import FancyBboxPatch
    bg, ink, ink2, up, down = "#14161a", "#f2f2f2", "#9aa0a8", "#338ced", "#eb6263"
    plt.rcParams.update({"font.family": FONT, "text.color": ink})
    fig = plt.figure(figsize=(9, 2.9), facecolor=bg)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 9); ax.set_ylim(0, 2.9); ax.axis("off"); ax.set_facecolor(bg)
    # accent bar: blue (buff) on the left half, red (nerf) on the right
    ax.add_patch(FancyBboxPatch((0.35, 2.52), 1.9, 0.07, boxstyle="round,pad=0,rounding_size=0.03", fc=up, ec="none"))
    ax.add_patch(FancyBboxPatch((2.3, 2.52), 0.55, 0.07, boxstyle="round,pad=0,rounding_size=0.03", fc=down, ec="none"))
    ax.text(0.35, 2.12, "Diablo IV  ·  Season 15 → 16, in numbers", fontsize=22, fontweight="bold", color=ink, va="center")
    ax.text(0.35, 1.70, "Tyrael's Gambit (patch 3.3.0): every skill's damage payload and every numeric patch-note change, side by side.",
            fontsize=10, color=ink2, va="center")
    tiles = [(len(skills), "skills compared"), (len(payloads), "damage payloads"),
             (len(notes), "numeric patch-note lines"), (len(text), "text-only reworks")]
    w, gap, x0 = 1.95, 0.14, 0.35
    for i, (val, lab) in enumerate(tiles):
        x = x0 + i * (w + gap)
        ax.add_patch(FancyBboxPatch((x, 0.28), w, 1.0, boxstyle="round,pad=0,rounding_size=0.08", fc="#1d2026", ec="#2b2f36", lw=1))
        ax.text(x + 0.2, 0.92, f"{val:,}", fontsize=24, fontweight="bold", color=ink, va="center")
        ax.text(x + 0.2, 0.52, lab, fontsize=9, color=ink2, va="center")
    fig.savefig(OUT / "hero.png", dpi=200, facecolor=bg)
    plt.close(fig)


# 1 ─ scoreboard ──────────────────────────────────────────────────────────────────────────────
def chart_scoreboard(t, name, notes, skills, text):
    df, _ = class_table(notes, skills, text)
    n = len(df)
    fig = plt.figure(figsize=(9, 5.6))
    header(fig, t, "Season 15 → 16 scoreboard, by class",
           "Numeric patch-note lines that went up (blue) or down (red); classes sorted by median damage line ×.")
    ax = fig.add_axes([0.20, 0.13, 0.36, 0.64])
    y = np.arange(n)[::-1]
    ax.barh(y, df["up"], color=t["up"], height=0.58, edgecolor=t["surface"], linewidth=1.5)
    ax.barh(y, -df["down"], color=t["down"], height=0.58, edgecolor=t["surface"], linewidth=1.5)
    for yi, u, d in zip(y, df["up"], df["down"]):
        ax.text(u + 0.6, yi, str(u), va="center", ha="left", fontsize=9.5, fontweight="bold", color=t["ink"])
        if d:
            ax.text(-d - 0.6, yi, str(d), va="center", ha="right", fontsize=9.5, fontweight="bold", color=t["ink"])
    ax.axvline(0, color=t["axis"], linewidth=1)
    ax.set_xlim(-17, 36)
    ax.set_yticks(y)
    ax.set_yticklabels(df["cls"], fontsize=10.5, color=t["ink"])
    ax.set_xticks([])
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    ax.set_title("Lines down  ←   → up", fontsize=9, color=t["ink2"], loc="center", pad=6)
    # right-hand columns
    cols = [("Median damage ×", 0.625, lambda r: f"{r.med:.2f}×", lambda r: f"n={r.n}"),
            ("Skills with a\npayload change", 0.775, lambda r: f"{r.changed} / {r.total}", None),
            ("Text-only\nreworks", 0.915, lambda r: f"{r.rework}", None)]
    for title, x, fmt, sub in cols:
        fig.text(x, 0.795, title, fontsize=9, color=t["ink2"], ha="center", va="bottom", linespacing=1.1)
    ys_fig = [0.13 + 0.64 * (yi + 0.5) / n for yi in y]
    for r, yf in zip(df.itertuples(), ys_fig):
        for title, x, fmt, sub in cols:
            fig.text(x, yf, fmt(r), fontsize=11, fontweight="bold", ha="center", va="center", color=t["ink"])
            if sub:
                fig.text(x, yf - 0.032, sub(r), fontsize=7.5, ha="center", va="center", color=t["ink2"])
    footer(fig, t, "Source: Blizzard 3.3.0 patch notes (176 numeric lines, 243 text-only) + d4data PTR datamine. "
                   "Median is over damage-related lines only; n is small for Sorcerer.")
    fig.savefig(OUT / f"{name}-{t['name']}.png", dpi=200)
    plt.close(fig)


# 2 ─ strip plot of damage-line multipliers ──────────────────────────────────────────────────
def chart_strip(t, name, notes, skills, text):
    df, dmg = class_table(notes, skills, text)
    n = len(df)
    fig = plt.figure(figsize=(9, 6.4))
    header(fig, t, "Every damage line, as a multiplier",
           "One dot = one patch-note line, plotted as S16 ÷ S15. Dots right of 1× are buffs, left are nerfs. Bar = median.")
    ax = fig.add_axes([0.18, 0.12, 0.79, 0.72])
    rng = np.random.default_rng(16)
    # labelled outliers: (entity, scope) -> placement of the label relative to its dot
    LABEL = {("Limitless Rage Aspect", "Damage"): "up", ("Reapers Warriors Sacrifice Bonus", "Damage"): "up",
             ("Pitfighter's Gull", "Damage"): "up", ("Firewall", "Damage"): "up",
             ("Apocalypse", "Damage"): "up", ("Dark Prison", "Damage"): "down",
             ("Command Laalish", "Damage"): "up", ("Rampage", "Damage"): "up"}
    halo = [pe.withStroke(linewidth=3, foreground=t["surface"])]
    for i, r in enumerate(df.itertuples()):
        yb = n - 1 - i
        g = dmg[dmg["Class"] == r.cls].sort_values("×")
        xs = g["×"].to_numpy()
        ys = yb + rng.uniform(-0.17, 0.17, len(xs))
        cols = [t["up"] if v >= 1 else t["down"] for v in xs]
        ax.scatter(xs, ys, s=34, c=cols, edgecolors=t["surface"], linewidths=1.0, zorder=3)
        ax.plot([r.med, r.med], [yb - 0.31, yb + 0.31], color=t["ink"], linewidth=2, zorder=4, solid_capstyle="round")
        for (_, row), x, y in zip(g.iterrows(), xs, ys):
            place = LABEL.get((str(row["Entity"]), str(row["Scope"])))
            if place and (x >= 2.5 or x <= 0.36):
                ax.annotate(str(row["Entity"]), xy=(x, y), xytext=(0, 7 if place == "up" else -8),
                            textcoords="offset points", ha="center", va="bottom" if place == "up" else "top",
                            fontsize=7.5, color=t["ink2"], path_effects=halo, zorder=5)
    ax.axvline(1, color=t["axis"], linewidth=1.2, zorder=1)
    ax.set_xscale("log", base=2)
    ax.set_xlim(0.2, 6.5)
    ax.set_xticks([0.25, 0.5, 1, 2, 4])
    ax.set_xticklabels(["0.25×", "0.5×", "1×", "2×", "4×"])
    ax.set_yticks(np.arange(n)[::-1])
    ax.set_yticklabels([f"{c}  (n={k})" for c, k in zip(df["cls"], df["n"])], fontsize=10, color=t["ink"])
    ax.set_ylim(-0.6, n - 0.35)
    clean(ax, t, "x")
    ax.minorticks_off()
    footer(fig, t, "Damage lines = patch-note lines whose scope is a damage stat (118 lines). Log scale, so ½× and 2× sit equally far from 1×. "
                   "Labelled dots are the largest outliers; the full list is in the workbook.")
    fig.savefig(OUT / f"{name}-{t['name']}.png", dpi=200)
    plt.close(fig)


# 3 / 4 ─ heat maps ──────────────────────────────────────────────────────────────────────────
def heat(t, name, notes, key, groups, order, title, sub, foot, classes):
    n = notes.copy()
    n["grp"] = n[key].map(groups).fillna("Other")
    up = n[n["Positive or Negative change"] == "Positive"].groupby(["grp", "Class"]).size()
    dn = n[n["Positive or Negative change"] == "Negative"].groupby(["grp", "Class"]).size()
    U = np.zeros((len(order), len(classes)), int)
    D = np.zeros_like(U)
    for i, g in enumerate(order):
        for j, c in enumerate(classes):
            U[i, j] = up.get((g, c), 0)
            D[i, j] = dn.get((g, c), 0)
    net = U - D
    vmax = max(abs(net).max(), 1)
    cmap = LinearSegmentedColormap.from_list("div", [t["down"], t["mid"], t["up"]])
    fig = plt.figure(figsize=(9, 1.5 + 0.58 * len(order)))
    header(fig, t, title, sub)
    ax = fig.add_axes([0.14, 0.14, 0.83, 0.58 * len(order) / (1.5 + 0.58 * len(order)) * 0.95])
    ax.imshow(net, cmap=cmap, vmin=-vmax, vmax=vmax, aspect="auto")
    ax.set_xticks(range(len(classes)))
    ax.set_xticklabels(classes, fontsize=9.5, color=t["ink"])
    ax.xaxis.tick_top()
    ax.set_yticks(range(len(order)))
    ax.set_yticklabels(order, fontsize=10, color=t["ink"])
    ax.tick_params(length=0)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.set_xticks(np.arange(-.5, len(classes), 1), minor=True)
    ax.set_yticks(np.arange(-.5, len(order), 1), minor=True)
    ax.grid(which="minor", color=t["surface"], linewidth=2.5)
    ax.tick_params(which="minor", length=0)
    for i in range(len(order)):
        for j in range(len(classes)):
            u, d = U[i, j], D[i, j]
            if u == 0 and d == 0:
                ax.text(j, i, "·", ha="center", va="center", fontsize=10, color=t["ink2"])
                continue
            strong = abs(net[i, j]) > 0.65 * vmax
            colr = t["ink"]
            if strong:
                colr = "#ffffff" if t["name"] == "light" else "#0b0b0b"
            ax.text(j, i, (f"{u}↑ {d}↓" if u and d else (f"{d}↓" if d else f"{u}↑")), ha="center", va="center", fontsize=9, fontweight="bold", color=colr)
    footer(fig, t, foot)
    fig.savefig(OUT / f"{name}-{t['name']}.png", dpi=200)
    plt.close(fig)


def chart_heat_stat(t, name, notes, skills, text):
    df, _ = class_table(notes, skills, text)
    classes = sorted(df["cls"])
    heat(t, name, notes, "Scope", STAT_GROUP, ["Damage", "Timing", "Resource", "Defense", "Chance", "Other"],
         "What kind of stat changed?", "Numeric lines by stat type and class: ↑ buffs, ↓ nerfs. Colour = net (buffs − nerfs); dot = none.",
         "Stat type is grouped from the workbook's Scope column (31 labels → 6 groups; mapping is in scripts/make_charts.py). Sign is the workbook's Positive/Negative column.",
         classes)


def chart_heat_source(t, name, notes, skills, text):
    df, _ = class_table(notes, skills, text)
    classes = sorted(df["cls"])
    src = {"Skills": "Skills", "Paragon": "Paragon", "Legendary Aspects": "Aspects", "Unique Items": "Unique items", "Talisman": "Talismans"}
    heat(t, name, notes, "Category", src, ["Skills", "Paragon", "Aspects", "Unique items", "Talismans", "Other"],
         "Where did the change land?", "Numeric lines by source and class: ↑ buffs, ↓ nerfs. Colour = net (buffs − nerfs); dot = none.",
         "Other = Book of the Dead, Soul Shards, Oaths, Enchantments and general lines.", classes)


# 5 ─ biggest skill-payload movers ───────────────────────────────────────────────────────────
def chart_movers(t, name, notes, skills, text):
    s = skills[skills["Direction"] != "No payload change"].copy()
    s["x"] = s["Largest payload change"].str.extract(r"\(×([0-9.]+)\)")[0].astype(float)
    s["dagger"] = s["Skill"].isin(["Fireball", "Ball Lightning"])
    s = s.sort_values("x", ascending=True).reset_index(drop=True)
    n = len(s)
    fig = plt.figure(figsize=(9, 1.0 + 0.26 * n + 0.75))
    h = fig.get_figheight()
    header(fig, t, "The 28 skills whose damage payload changed",
           "Biggest single payload on each skill, S16 ÷ S15 (log scale, anchored at 1×).")
    ax = fig.add_axes([0.30, 0.75 / h, 0.64, 1 - (0.95 + 0.75) / h])
    y = np.arange(n)
    for yi, r in zip(y, s.itertuples()):
        col = t["up"] if r.x >= 1 else t["down"]
        ax.barh(yi, np.log2(r.x), left=0, height=0.62, color=col, edgecolor=t["surface"], linewidth=1)
    ax.axvline(0, color=t["axis"], linewidth=1.2)
    ax.set_yticks(y)
    ax.set_yticklabels([f"{r.Skill}{'†' if r.dagger else ''}" for r in s.itertuples()], fontsize=9, color=t["ink"])
    ticks = [0.25, 0.5, 1, 2, 3]
    ax.set_xticks(np.log2(ticks))
    ax.set_xticklabels([f"{v:g}×" for v in ticks])
    ax.set_xlim(np.log2(0.18), np.log2(4.2))
    ax.set_ylim(-0.7, n - 0.3)
    clean(ax, t, "x")
    for yi, r in zip(y, s.itertuples()):
        v = np.log2(r.x)
        if r.x >= 1:
            ax.text(v + 0.05, yi, f"{r.x:.2f}×", va="center", ha="left", fontsize=8.5, fontweight="bold", color=t["ink"])
        else:
            ax.text(v - 0.05, yi, f"{r.x:.2f}×", va="center", ha="right", fontsize=8.5, fontweight="bold", color=t["ink"])
    # class tag to the left of the skill name
    for yi, r in zip(y, s.itertuples()):
        ax.text(-0.415, yi, r.Class, transform=ax.get_yaxis_transform(), ha="left", va="center", fontsize=8, color=t["ink2"])
    footer(fig, t, "† Fireball and Ball Lightning: per-hit value fell while the hit count rose, so total damage is not necessarily lower. "
                   "Payload = one coefficient of weapon damage at skill rank 1, not DPS.")
    fig.savefig(OUT / f"{name}-{t['name']}.png", dpi=200)
    plt.close(fig)


CHARTS = [("1-scoreboard", chart_scoreboard), ("2-damage-lines", chart_strip),
          ("3-stat-heatmap", chart_heat_stat), ("4-source-heatmap", chart_heat_source),
          ("5-skill-movers", chart_movers)]


def main():
    notes, text, skills = load()
    payloads = pd.read_excel(XLSX, sheet_name="Payloads")
    chart_hero(notes, skills, text, payloads)
    for tname, theme in THEMES.items():
        t = dict(theme, name=tname)
        style(t)
        for name, fn in CHARTS:
            fn(t, name, notes, skills, text)
    print("font:", FONT)
    for p in sorted(OUT.glob("*.png")):
        print(p.relative_to(ROOT), p.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    sys.exit(main())
