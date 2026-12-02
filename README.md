<div align="center">

<img src="assets/png/hero.png" alt="Diablo IV, Season 15 to 16, in numbers: 198 skills compared, 793 damage payloads, 176 numeric patch-note lines, 243 text-only reworks" width="100%">

<br>

![Diablo IV](https://img.shields.io/badge/Diablo_IV-Season_16-b91c1c?style=for-the-badge)
![Patch](https://img.shields.io/badge/patch-3.3.0-338ced?style=for-the-badge)
![Workbook](https://img.shields.io/badge/Excel-workbook_included-217346?style=for-the-badge&logo=microsoftexcel&logoColor=white)
![License](https://img.shields.io/badge/code-MIT-lightgrey?style=for-the-badge)

**Season 16 (*Tyrael's Gambit*) just changed a lot of numbers. This repo puts them side by side with Season 15, for every class.**

[Key findings](#key-findings) · [Charts](#the-charts) · [By class](#class-by-class) · [Skill values by rank](#skill-values-by-rank) · [Get the data](#get-the-data) · [Method](#how-it-was-built) · [Caveats](#read-this-before-quoting-a-number)

</div>

---

## TL;DR

- **78% of the numeric changes are buffs** (138 up, 38 down, across 176 patch-note lines that compare a real S15 number to a real S16 number).
- **Druid** is the only class with *no* numeric nerfs (28 buffs, 0 nerfs). **Paladin** is the only class where *no* skill's damage payload changed.
- **Warlock** is the most contested: 10 of its 28 skills changed payload, yet it also takes 13 of the 38 nerfs.
- **28 of 198 skills** had a damage payload change: 22 buffs, 4 nerfs, 2 mixed. Biggest single jump: **Command Laalish 100 → 300% (3×)**. Biggest cut: **Ball Lightning 60 → 15% per hit** (its hit count also changed, so total damage is not simply a quarter).
- Everything is in an Excel workbook (with named tables), plus CSVs and the scripts that rebuilt it, so you can check any number yourself.

> [!NOTE]
> Unofficial fan analysis. Built from Blizzard's published 3.3.0 patch notes plus the community **d4data** datamine of the **PTR** build. See [Caveats](#read-this-before-quoting-a-number) before quoting a number.

## Key findings

| | Finding | Where to look |
|---|---|---|
| 1 | Season 16 is overwhelmingly buff-shaped: **138 of 176** numeric lines go up. | [Scoreboard](#1-scoreboard-by-class) |
| 2 | Typical damage line moves **+14% to +69%** at the class median (Spiritborn 1.14× to Barbarian 1.69×). | [Scoreboard](#1-scoreboard-by-class) |
| 3 | A handful of lines are extreme (up to 4.5×, down to 0.27×); several are small base values or secondary payloads, so size matters as much as ratio. | [Every damage line](#2-every-damage-line-as-a-multiplier) |
| 4 | Sorcerer's non-damage changes are mostly **cooldowns down and durations up**; Necromancer's are **healing cuts** and Book of the Dead buffs. | [Stat type](#3-what-kind-of-stat-changed) |
| 5 | Warlock's skill buffs are broad (9 of 10 changed skills went up) but its nerfs hit Apocalypse, Dark Prison, Shards and items. | [Skill movers](#5-the-28-skills-whose-damage-payload-changed) |

## The charts

> Every chart ships in a **light and a dark** version; GitHub shows the one that matches your theme. All five are generated from the workbook by [`scripts/make_charts.py`](scripts/make_charts.py).

### 1. Scoreboard, by class

*How to read it:* each bar pair counts patch-note lines that went **up** (blue, right) or **down** (red, left). The columns on the right show the median damage multiplier, how many of the class's skills had a damage-payload change, and how many changes were text-only reworks with no before/after number.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/png/1-scoreboard-dark.png">
  <img alt="Diverging bar chart of numeric patch-note lines going up or down for each class, with median damage multiplier, skills changed and text-only reworks. Druid 28 up and 0 down; Warlock 22 up and 13 down; Necromancer 30 up and 6 down." src="assets/png/1-scoreboard-light.png" width="100%">
</picture>

**Takeaway:** Barbarian, Druid and Sorcerer lead on median multiplier, but Sorcerer's median rests on only **4** damage lines and Barbarian's on 10. Necromancer has the most buff lines (30) with a modest median (1.20×): many small buffs, few big ones.

### 2. Every damage line, as a multiplier

*How to read it:* one dot is one damage-related patch-note line, plotted as **S16 ÷ S15** on a log scale (so ½× and 2× are equally far from 1×). Right of the line is a buff. The bar is that class's median.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/png/2-damage-lines-dark.png">
  <img alt="Strip plot of 118 damage lines by class as multipliers from 0.27x to 4.5x, with medians. Warlock has the widest spread; Druid has no dot left of 1x." src="assets/png/2-damage-lines-light.png" width="100%">
</picture>

**Takeaway:** the middle of every class sits between about 1.1× and 1.7×. The wide spread is Warlock (27 dots from 0.27× to 4.5×); Druid has no dot left of 1×. Big multipliers usually have small bases (Limitless Rage Aspect is 0.175% → 0.625%), so a 3.6× there is not a 3.6× stronger build.

### 3. What kind of stat changed?

*How to read it:* rows are stat types (grouped from the workbook's 31 `Scope` labels), columns are classes. The label in each cell is `buffs↑ nerfs↓`; the colour is the net.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/png/3-stat-heatmap-dark.png">
  <img alt="Heat map of numeric changes by stat type (damage, timing, resource, defense, chance, other) and class, showing buffs and nerfs per cell. Druid and Necromancer have the most damage buffs; Sorcerer has 8 timing buffs." src="assets/png/3-stat-heatmap-light.png" width="100%">
</picture>

**Takeaway:** damage is the biggest row for every class except **Sorcerer**, whose largest bucket is timing (8 buffs: shorter cooldowns on Meteor, Firewall and Ball Lightning, longer durations). **Necromancer** is the only class with a real defense block (6↑ 4↓).

### 4. Where did the change land?

*How to read it:* same layout, but rows are the *source* of the change: a skill itself, a Paragon node, a Legendary Aspect, a Unique item, a Talisman, or something else (Book of the Dead, Soul Shards, Oaths, Enchantments).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/png/4-source-heatmap-dark.png">
  <img alt="Heat map of numeric changes by source (skills, paragon, aspects, unique items, talismans, other) and class. Warlock skills 18 up 5 down; Druid skills 11 up and paragon 9 up." src="assets/png/4-source-heatmap-light.png" width="100%">
</picture>

**Takeaway:** skills carry most of the change for every class. Druid's buffs also run deep into **Paragon** (9↑); Necromancer's into **Book of the Dead** (most of its 7↑ 2↓ under "Other"); Rogue's non-skill changes are **Unique items** (4↑) and Talismans (2↑).

### 5. The 28 skills whose damage payload changed

*How to read it:* each bar is the **largest single payload change** on that skill, S16 ÷ S15, anchored at 1× on a log scale. (A *payload* is one damage instance, stored by the game as a % of weapon damage; the [glossary](#glossary) has the rest.)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/png/5-skill-movers-dark.png">
  <img alt="Horizontal bar chart of the 28 skills whose damage payload changed, from Command Laalish at 3.0x down to Ball Lightning at 0.25x." src="assets/png/5-skill-movers-light.png" width="100%">
</picture>

**Takeaway:** five payloads exactly **double** (Tortured Wretch, Double Swing, Boulder, Blood Surge, Trample). The cuts are fewer but sharper: Firewall 300 → 100%, Charge 252 → 126%. **†** Fireball and Ball Lightning: per-hit value fell while the number of hits rose, so read them with the patch-note text.

## Class by class

All eight classes, sorted by median damage multiplier. *"Skills changed"* means at least one damage payload on the skill differs between S15 and S16 in the data; *"lines"* are numeric patch-note lines.

| Class | Skills changed | Lines ↑ / ↓ | Median damage × | Biggest damage buff | Biggest damage cut |
|---|:---:|:---:|:---:|---|---|
| **Barbarian** | 2.0 / 24.0 | 11.0 / 4.0 | 1.69× (n=10.0) | Limitless Rage Aspect 0.175 → 0.625%[x] | Charge 252 → 126% |
| **Druid** | 4.0 / 26.0 | 28.0 / 0.0 | 1.54× (n=20.0) | Tectonic Glyph 15 → 35% | Earth and Sky Glyph 18 → 20% |
| **Sorcerer** | 4.0 / 25.0 | 13.0 / 1.0 | 1.50× (n=4.0) | Inferno 106 → 225% | Firewall 300 → 100% |
| **Rogue** | 1.0 / 24.0 | 8.0 / 3.0 | 1.38× (n=8.0) | Pitfighter's Gull 17.5 → 52.5%[x] | Rain of Arrows 10 → 4% |
| **Paladin** | 0.0 / 24.0 | 9.0 / 3.0 | 1.29× (n=7.0) | Heaven's Fury 20 → 30%[x] | Fortress 4 → 2% |
| **Warlock** | 10.0 / 28.0 | 22.0 / 13.0 | 1.28× (n=27.0) | Rampage 64 → 288% | Apocalypse 25 → 6.66% |
| **Necromancer** | 4.0 / 23.0 | 30.0 / 6.0 | 1.20× (n=21.0) | Reapers Warriors Sacrifice Bonus 15 → 40%[x] | Blood Wave 30 → 20%[x] |
| **Spiritborn** | 3.0 / 24.0 | 17.0 / 8.0 | 1.14× (n=21.0) | Peacemonger's Signet 17.5 → 35%[x] | Bliss of the Multitude 20 → 15%[x] |

Open a class for its changed skills and a one-line read:

<details>
<summary><b>Barbarian</b> &nbsp;·&nbsp; 2.0/24.0 skills changed &nbsp;·&nbsp; 11.0↑ 4.0↓ &nbsp;·&nbsp; 16.0 text-only reworks</summary>

Small footprint, big numbers: Double Swing doubles (75 → 150%) while Charge is halved (252 → 126%). Aspect damage lines are tiny bases with large multipliers.

| Skill | Biggest payload change (S15 → S16) | × | Verdict |
|---|---|:---:|:---:|
| Double Swing | 75.0% → 150.0% | 2.00× | Buff |
| Charge | 252.0% → 126.0% | 0.50× | Nerf |

</details>

<details>
<summary><b>Druid</b> &nbsp;·&nbsp; 4.0/26.0 skills changed &nbsp;·&nbsp; 28.0↑ 0.0↓ &nbsp;·&nbsp; 74.0 text-only reworks</summary>

The cleanest buff in the game: 28 numeric lines, **zero** nerfs, and the most text-only reworks (74). Pulverize, Trample, Boulder and Lacerate all gain payload.

| Skill | Biggest payload change (S15 → S16) | × | Verdict |
|---|---|:---:|:---:|
| Trample | 75.0% → 150.0% | 2.00× | Buff |
| Boulder | 60.0% → 120.0% | 2.00× | Buff |
| Lacerate | 600.0% → 900.0% | 1.50× | Buff |
| Pulverize | 175.0% → 250.0% | 1.43× | Buff |

</details>

<details>
<summary><b>Sorcerer</b> &nbsp;·&nbsp; 4.0/25.0 skills changed &nbsp;·&nbsp; 13.0↑ 1.0↓ &nbsp;·&nbsp; 26.0 text-only reworks</summary>

A re-shuffle rather than a buff. Inferno more than doubles (106 → 225%), Firewall is cut hard (300 → 100%) but gets shorter cooldown and longer duration. Only 4 damage lines, so the median is noisy.

| Skill | Biggest payload change (S15 → S16) | × | Verdict |
|---|---|:---:|:---:|
| Inferno | 106.25% → 224.83% | 2.12× | Buff |
| Fireball† | 85.0% → 51.0% | 0.60× | Nerf |
| Firewall | 300.0% → 100.0% | 0.33× | Nerf |
| Ball Lightning† | 60.0% → 15.0% | 0.25× | Mixed |

</details>

<details>
<summary><b>Rogue</b> &nbsp;·&nbsp; 1.0/24.0 skills changed &nbsp;·&nbsp; 8.0↑ 3.0↓ &nbsp;·&nbsp; 15.0 text-only reworks</summary>

Barely touched at skill level (Barrage 20 → 30%). The big swing is the unique Pitfighter's Gull (17.5 → 52.5%); a few secondary bow-skill damage values were trimmed.

| Skill | Biggest payload change (S15 → S16) | × | Verdict |
|---|---|:---:|:---:|
| Barrage | 20.0% → 30.03% | 1.50× | Buff |

</details>

<details>
<summary><b>Paladin</b> &nbsp;·&nbsp; 0.0/24.0 skills changed &nbsp;·&nbsp; 9.0↑ 3.0↓ &nbsp;·&nbsp; 14.0 text-only reworks</summary>

No skill damage payload changed at all (0 of 24). Changes are secondary stats, items and Talismans (Zeal Lucky Hit 3 → 5%, Heaven's Fury, Fortress stacks halved).

*No skill had a damage-payload change in the data.*

</details>

<details>
<summary><b>Warlock</b> &nbsp;·&nbsp; 10.0/28.0 skills changed &nbsp;·&nbsp; 22.0↑ 13.0↓ &nbsp;·&nbsp; 72.0 text-only reworks</summary>

The most contested class: 10 of 28 skills changed payload (nine buffs, one mixed), but 13 numeric nerfs land on Apocalypse, Dark Prison, shards and items.

| Skill | Biggest payload change (S15 → S16) | × | Verdict |
|---|---|:---:|:---:|
| Command Laalish | 100.0% → 300.0% | 3.00× | Buff |
| Umbral Chains | 25.0% → 60.0% | 2.40× | Buff |
| Tortured Wretch | 50.0% → 100.0% | 2.00× | Buff |
| Sigil of Summons | 96.0% → 144.0% | 1.50× | Buff |
| Rampage | 192.0% → 288.0% | 1.50× | Buff |
| Metamorphosis | 65.0% → 95.0% | 1.46× | Buff |
| Fiend of Abaddon | 700.0% → 999.6% | 1.43× | Buff |
| Terror Swarm | 260.0% → 364.0% | 1.40× | Buff |
| Profane Sentinel | 180.0% → 230.0% | 1.28× | Buff |
| Blazing Scream | 227.5% → 258.75% | 1.14× | Mixed |

</details>

<details>
<summary><b>Necromancer</b> &nbsp;·&nbsp; 4.0/23.0 skills changed &nbsp;·&nbsp; 30.0↑ 6.0↓ &nbsp;·&nbsp; 15.0 text-only reworks</summary>

Many small buffs (median 1.20×) plus Book of the Dead scaling. The nerfs are healing cuts (Decrepify, Skeleton Warriors, Blood Golem), not damage.

| Skill | Biggest payload change (S15 → S16) | × | Verdict |
|---|---|:---:|:---:|
| Blood Surge | 20.0% → 40.0% | 2.00× | Buff |
| Sever | 100.0% → 120.0% | 1.20× | Buff |
| Bone Spear | 160.0% → 175.0% | 1.09× | Buff |
| Blood Lance | 160.0% → 175.0% | 1.09× | Buff |

</details>

<details>
<summary><b>Spiritborn</b> &nbsp;·&nbsp; 3.0/24.0 skills changed &nbsp;·&nbsp; 17.0↑ 8.0↓ &nbsp;·&nbsp; 11.0 text-only reworks</summary>

The most even split (17 up, 8 down, median 1.14×, the lowest). Payback and Razor Wings go up, Stinger drops 140 → 125%.

| Skill | Biggest payload change (S15 → S16) | × | Verdict |
|---|---|:---:|:---:|
| Payback | 175.0% → 250.0% | 1.43× | Buff |
| Razor Wings | 120.0% → 160.0% | 1.33× | Buff |
| Stinger | 140.0% → 125.0% | 0.89× | Nerf |

</details>


## Skill values by rank

**New:** every Druid skill's numbers at **every skill rank from 1 to 40**, read straight from the **live Season 16 game data** (d4data branch `3.3`, build **3.3.0.74415**). Open [`data/D4_S16_skill_ranks.xlsx`](data/D4_S16_skill_ranks.xlsx?raw=true), sheet **Druid**.

- One row per damage payload (and per cooldown, charge or cost line) of each skill; columns **R1 to R40** give the value at that rank. Damage is % of weapon damage, the number the in-game tooltip shows, with no gear, aspects, Paragon or passives.
- **Variant** is `Base` (nothing picked) or one upgrade or form turned on by itself: Human, Werebear or Werewolf, or a named upgrade such as *Landslip* or *Mega Bear Punch*.
- **Shown in rank-up tooltip = Yes** marks the line the game shows when you put a point into the skill.
- Formulas the script cannot evaluate (they need a unique item or aspect value, or the game's own formula is malformed) are on the **Druid unresolved** sheet with the reason. Nothing is guessed: **9** Druid lines, listed there.
- The **Rank tables** sheet has the game's rank multipliers, so you can check any number by hand.

> [!IMPORTANT]
> **How "40/15" is read here (assumption).** Every Druid skill takes at most **15** points in the skill tree (`dwMaxTalentRanks = 15` in the game data), so headers **R1 to R15** are blue. **R16 to R40** (gold headers) are reachable only with **+Ranks from gear, Paragon and other bonuses**; 40 is taken as the highest effective rank worth planning for. The game's rank table goes to 150, so `--max-rank` can extend the sheet.

**Boulder** (a *Wrath* skill in Season 16, no longer Core), main hit, Base:

| Rank | 1 | 2 | 3 | 4 | 5 | 10 | 15 | 20 | 25 | 30 | 40 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Damage (%) | 120 | 132 | 144 | 156 | 174 | 240 | 306 | 372 | 438 | 504 | 636 |

*How scaling works:* most damage is `base × SkillRankBonus[rank]` (game table 34: 1.00× at R1, 1.45× at R5, 2.00× at R10, 2.55× at R15, 3.10× at R20, 5.30× at R40). **Trample** and **Cyclone Armor** use a steeper table (38, "2.5x": 4.875× at R15). No Druid cooldown or resource cost changes with rank; they change only with upgrades.

**What it found:** at rank 1 the live data matches the workbook's *S16 final* value for **75 of 78** Druid payloads. The 3 that differ are stale in the older `Payloads` sheet, because the post-PTR patch-note overrides only reached payloads whose value matched the note: **Boulder** *Landslip* bonus hit 120 → **240%**, **Lacerate** payload 0 60 → **90%** and payload 2 6.75 → **10.12%** (both follow Lacerate's 600 → 900% buff).

Other classes use the same script: `rank_tables.py <d4data_root> roster.json <out_dir> Barbarian Necromancer ...` adds a sheet per class. It runs for all eight classes today; only Druid is published so far.

## Get the data

| File | What it is |
|---|---|
| [`data/D4_S15_vs_S16_skill_damage.xlsx`](data/D4_S15_vs_S16_skill_damage.xlsx?raw=true) | **The main deliverable.** 7 sheets, named tables, formulas that recalculate. |
| [`data/D4_S16_skill_ranks.xlsx`](data/D4_S16_skill_ranks.xlsx?raw=true) | **Per-rank values (R1 to R40)** for every Druid skill from the live S16 data. Sheets: `README`, `Druid` (table `DruidRanks`), `Druid unresolved`, `Rank tables`. See [Skill values by rank](#skill-values-by-rank). |
| [`data/csv/`](data/csv) | The same tables as UTF-8 CSV (`skills`, `payloads`, `notes_numeric`, `notes_text_only`, `class_summary`, plus `skill_ranks_druid` and `skill_ranks_druid_unresolved`). |
| [`data/Notes_numeric_paste_ready.tsv`](data/Notes_numeric_paste_ready.tsv) | The 176-row numeric table as tab-separated text (with `Δ` and `×` as live formulas) for pasting into a sheet. |
| [`pipeline/d4_s15_s16_pipeline.zip`](pipeline/d4_s15_s16_pipeline.zip?raw=true) | The scripts and prompt that rebuild both workbooks from the raw sources. Same files as [`pipeline/src/`](pipeline/src), zipped. |
| [`pipeline/postprocess/`](pipeline/postprocess) | The two scripts used to audit and rebuild the *Notes - numeric* sheet afterwards (provided for audit; not standalone). |

### Inside the workbook

| Sheet | Rows | Contents |
|---|---:|---|
| `README` | | Definitions, sources and the trust numbers below. |
| `Class summary` | 8 + total | Skills buffed / nerfed / mixed / unchanged per class (formulas). |
| `Skills` | 198 | One row per skill: peak and lowest-ID payload S15 vs S16, × change, cost and cooldown, related note lines. |
| `Payloads` | 793 | Every damage payload with S15, S16-PTR and S16-final values, the source of each value and the S15 formula. |
| `Notes - numeric` | 176 | Table `Notes`. Every numeric patch-note line with Scope, Skill Variant, S15, S16, Unit, Positive/Negative, Δ, × and a link to the matching skill payload. |
| `Notes - numeric summary` | 8 | Table `NotesSummary`: per-class averages of S15, S16, Δ and × via `AVERAGEIFS` on structured references. |
| `Notes - text only` | 243 | Changes with no before/after number (new mechanics, removed penalties, behaviour changes). |

> [!TIP]
> The four named tables (`Skills`, `Payloads`, `Notes`, `NotesSummary`) are referenced by name in the formulas, so sort, filter or add rows and everything keeps working. Built and checked in Excel-compatible form with **0 formula errors** across 2,430 formulas; the CSVs open anywhere.

## How it was built

```mermaid
flowchart LR
    A["Blizzard 3.3.0<br/>patch notes"] -->|parse_notes.py| B["class > category ><br/>entity > line"]
    B -->|parse_changes.py| C["numeric from-to pairs"]
    D["d4data datamine<br/>3.2 = S15 final<br/>3.3_ptr = S16 PTR"] -->|extract_datamine.py| E["every payload formula<br/>evaluated at skill rank 1"]
    C --> F{{"merge.py"}}
    E --> F
    F -->|"PTR value, then post-PTR<br/>blue lines override"| G["build_tables.py<br/>make_xlsx.py"]
    G --> H[("Workbook")]
    H -->|"hand audit of 176 lines<br/>+ Scope / Variant / sign"| I["Notes - numeric"]
```

1. **S15 values** come from the datamine branch `3.2` (build 3.2.4.74043, S15 final).
2. **S16 values** start from the datamine branch `3.3_ptr` (build 3.3.0.74145, 2026-10-29). Blizzard's final 3.3.0 notes mark changes made *after* the PTR in blue; where such a line names the same skill and its "from" value equals that payload's S15 value, it overrides the PTR number.
3. Each skill's damage formulas are **evaluated by script** at skill rank 1 with every upgrade and variant off, for both builds.
4. The **Notes - numeric** sheet was then audited line by line: each row must compare the *same* quantity in S15 and S16 in the *same* unit. Mechanic replacements (for example a slow turned into stacks) are moved to the text-only sheet instead of being forced into a pair of numbers. Ranges such as "15-20%" are stored as midpoints and flagged.

**Trust numbers** (from the workbook's own README):

| Check | Result |
|---|---|
| Damage payload formulas evaluated | **745 of 786** (95%); the rest depend on gear/affix values and are left blank. (On the live 3.3 data the evaluator now resolves 746: it learned the game's `Pow` function.) |
| Patch-note damage lines whose "from" value equals a real S15 payload | **38 of 49** |
| Post-PTR (blue) lines linked to a payload and applied as overrides | **14 of 25** |

### Glossary

| Term | Meaning here |
|---|---|
| **Payload** | One damage instance on a skill (a hit, a damage-over-time total, a secondary explosion). The game stores it as a coefficient of weapon damage, shown as %. It is **not** DPS. |
| **×** | S16 ÷ S15. 2× means doubled; 0.5× means halved. |
| **Line** | One numeric change in the patch notes with a before and an after value (176 of them). |
| **Rework** | A change with no before/after number (243 text-only rows). |
| **Post-PTR** | A change Blizzard made after the PTR build; shown in blue in the official notes. |
| **Median ×** | The middle multiplier of a class's damage-related lines. Small *n* makes it noisy. |

## Read this before quoting a number

> [!WARNING]
> - **Payloads are not DPS.** They are rank-1 coefficients of weapon damage with every upgrade off. Gear, aspects, Paragon, passives, attack speed, Lucky Hit and crit are excluded on purpose.
> - **S16 "final" is PTR data plus Blizzard's blue post-PTR lines.** The live S16 datamine was not published when this was built (workbook date 2026-12-01). A post-PTR change that the notes do not state as "from X to Y" is invisible here. The live branch (`3.3`, build 3.3.0.74415) is now out: the rank workbook uses it, and it shows 3 Druid payloads that the comparison workbook still has at PTR values (see [Skill values by rank](#skill-values-by-rank)).
> - **Rank values are per-payload coefficients too.** R16 to R40 assume you have the bonus ranks; the sheet does not say how to get them. Companion pets (wolves, ravens, creepers) are shown through the summoning skill's own payloads only.
> - **Matching is by value.** Patch-note lines are linked to payloads because the numbers agree; payload IDs themselves are opaque, so a coincidence is possible. 11 of 49 damage lines match no single payload (they are displayed totals or bonuses). The `Payloads` sheet shows the source of every value so you can audit it.
> - **Averages vs medians.** The workbook's `NotesSummary` sheet averages every numeric line per class regardless of unit, so it is only a rough index; the charts use the **median of damage-related lines** instead.
> - **Multipliers flatter small bases.** A 0.175% → 0.625% aspect line is 3.6×, and still tiny. Medians mix lines of very different size, and Sorcerer (n=4) and Paladin (n=7) have few. Use them for direction, not for ranking builds.
> - **Hit counts.** Fireball and Ball Lightning lost per-hit damage while gaining hits; their totals may not have fallen.
> - **Positive/Negative is a judgement** from the player's point of view (lower cost or cooldown = Positive). It was assigned by hand and is easy to change in the workbook.

Spot-found a wrong number? Please open an issue with the row and the patch-note line.

## Repo map

```text
.
├── README.md
├── assets/png/                 charts (light + dark) and the hero banner
├── data/
│   ├── D4_S15_vs_S16_skill_damage.xlsx
│   ├── D4_S16_skill_ranks.xlsx   Druid skill values at ranks 1-40 (live S16)
│   ├── Notes_numeric_paste_ready.tsv
│   └── csv/                    skills, payloads, notes_numeric, notes_text_only, class_summary, skill_ranks_druid(_unresolved)
├── pipeline/
│   ├── d4_s15_s16_pipeline.zip   the same files as src/, zipped
│   ├── src/                      parse, extract, merge, build, rank_tables scripts + roster + the Claude Code prompt
│   └── postprocess/              audit + rebuild of the numeric Notes sheet
└── scripts/make_charts.py      regenerates every chart from the workbook
```

## Reproduce it

<details>
<summary><b>Regenerate the charts</b></summary>

```bash
pip install pandas openpyxl matplotlib
python scripts/make_charts.py
```

`pip install` fetches the three libraries; the script reads the workbook in `data/` and rewrites `assets/png/`. It uses the Inter font if installed and falls back to DejaVu Sans.
</details>

<details>
<summary><b>Rebuild the workbook from the raw sources</b></summary>

The full recipe, including the sparse datamine checkout, is in [`pipeline/src/CLAUDE_CODE_PROMPT.md`](pipeline/src/CLAUDE_CODE_PROMPT.md) (written as a prompt you can hand to Claude Code, but readable as plain steps). The commands worth understanding:

| Command / flag | What it does |
|---|---|
| `git clone --filter=blob:none --no-checkout --depth 1 --single-branch -b <branch> <url>` | Clones one branch's latest commit but downloads file contents lazily and writes nothing yet, because the datamine repo is huge. |
| `git sparse-checkout init --no-cone` then `set --stdin < sparse_patterns.txt` | Restricts the checkout to the listed path globs (`--no-cone` allows glob patterns). |
| `git checkout HEAD` | Fetches only the files that match, now that the patterns are set. |
| `python -I script.py` | Runs Python in **isolated mode**: ignores `PYTHONPATH` and the current directory, so a stray file cannot hijack an import. Used because everything downloaded is treated as untrusted data. |
| `pip install beautifulsoup4 lxml openpyxl` | The only third-party libraries the pipeline needs. |

Branches: `3.2` for S15, then the live `3.3` branch if it exists, otherwise `3.3_ptr`.
</details>

<details>
<summary><b>Rebuild the per-rank skill tables</b></summary>

```bash
pip install openpyxl
# sparse-checkout the live branch as above (git clone ... -b 3.3 ... d4data_3.3), then:
cd pipeline/src
python -I scripts/rank_tables.py ../../d4data_3.3 roster.json ../../data Druid
```

| Argument | What it does |
|---|---|
| `<d4data_root>` | The checked-out datamine branch to read (one build only; no S15/S16 comparison here). |
| `roster.json` | Which skills belong to which class (the same 198-skill roster the comparison uses). |
| `<out_dir>` | Writes `D4_S16_skill_ranks.xlsx` there and the CSVs to `<out_dir>/csv/`. |
| `Druid ...` | One or more class names; each becomes a sheet. Defaults to Druid. |
| `--max-rank N` | Last rank column (default 40). |

It reuses the formula evaluator in `extract_datamine.py` with the skill rank (`sLevel`) set to each rank in turn, and reads each skill's max points from `SkillTreeRewards.gam.json` (now in `sparse_patterns.txt`).
</details>

## Sources and credits

- **Patch notes:** [Blizzard, Diablo IV Patch Notes](https://news.blizzard.com/en-us/article/24316980/diablo-iv-patch-notes) (version 3.3.0).
- **Game data:** the community [**d4data**](https://github.com/DiabloTools/d4data) datamine, branches `3.2` and `3.3_ptr` (comparison workbook) and `3.3` live, build 3.3.0.74415 (rank workbook).
- Built with [Claude](https://claude.ai) for the research, parsing and charts, and audited and extended by hand in Excel.

## Legal

This is an **unofficial fan project** and is not affiliated with or endorsed by Blizzard Entertainment. *Diablo* is a registered trademark of Blizzard Entertainment, Inc. The "Patch-note line" columns in the workbook quote Blizzard's patch notes so that every figure can be audited against its source; that text remains © Blizzard Entertainment. If you represent Blizzard and want anything removed, open an issue and it will be taken down. The scripts and the original analysis are released under the [MIT License](LICENSE).
