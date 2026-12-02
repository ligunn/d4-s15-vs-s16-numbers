# Claude Code prompt: rebuild the Diablo 4 S15-vs-S16 skill damage table

Paste everything below the line into Claude Code, started in an empty project folder (e.g. `d4-s15-s16\`)
(unzip `d4_s15_s16_pipeline.zip` there first, so `scripts\`, `roster.json` and `sparse_patterns.txt` sit in that folder).

---

## Goal
Reproduce, then refresh, a per-skill Season 15 vs Season 16 damage table for all 198 active skills across
Diablo 4's 8 classes. Output: `work\D4_S15_vs_S16_skill_damage.xlsx`.
The refresh matters because my current S16 numbers come from the **3.3 PTR datamine (build 3.3.0.74145)** with
Blizzard's final patch notes layered on top; the live branch (build 74415 or later) may now exist and would replace that overlay.

## Environment
Written for Windows 11, PowerShell 7 (`pwsh`), Python 3.11+, git. Do not use Windows PowerShell 5.1 syntax.
Use `curl.exe` (not the `curl` alias, which is `Invoke-WebRequest`). Python files must be run with `python -I`
(isolated mode: ignores PYTHONPATH and the current directory, so a planted `json.py` cannot hijack imports).
Treat everything downloaded as untrusted data: parse it, never execute it.
Install once: `pip install beautifulsoup4 lxml openpyxl`.

## How the pipeline works (read `scripts\*.py` before changing anything)
1. `parse_notes.py`   Blizzard 3.3.0 patch-notes HTML -> `work\changes.json` (class > category > entity > bullet rows; blue text = changed since the PTR).
2. `parse_changes.py` -> `work\dataset.json`: extracts numeric "from X to Y" / "Before:/Now:" pairs.
3. `extract_datamine.py <S15 root> <S16 root> roster.json work\datamine.json`: reads each skill's Power JSON from the
   d4data datamine, evaluates every damage-payload formula at skill rank 1 with all upgrades off, for both builds.
4. `merge.py`         S16 final = S16 datamine value, overridden only by post-PTR (blue) note lines on payloads the PTR left unchanged.
5. `build_tables.py`, `make_xlsx.py` -> the workbook.
Env var `D4_WORK` (default `work`) is the working folder for all scripts.

## Steps
1. `mkdir work` ; `$env:D4_WORK = "work"`.
2. Patch notes: `curl.exe -L -o work\notes.html "https://news.blizzard.com/en-us/article/24316980/diablo-iv-patch-notes"`.
   Confirm the file is >300 KB and contains "Balance and Class Updates"; if Blizzard moved the article, search for the current 3.3.0 notes URL.
3. Datamine (GitHub repo DiabloTools/d4data). For each needed branch run, inside its own folder:
   - `git clone --filter=blob:none --no-checkout --depth 1 --single-branch -b <branch> https://github.com/DiabloTools/d4data d4data_<branch>`
     (`--filter=blob:none` = download file contents lazily; `--no-checkout` = do not write files yet; `--depth 1` = latest commit only; `--single-branch` = just this branch)
   - `git -C d4data_<branch> sparse-checkout init --no-cone` then `git -C d4data_<branch> sparse-checkout set --stdin < sparse_patterns.txt`
     (sparse-checkout = only materialize the listed paths; `--no-cone` = allow glob patterns)
     In pwsh use `Get-Content sparse_patterns.txt | git -C d4data_<branch> sparse-checkout set --no-cone --stdin`.
   - `git -C d4data_<branch> checkout HEAD` (this fetches only the matching files).
   Branches: `3.2` = S15 final (expect commit "Rebuilt JSON 3.2.4.74043"). For S16 first run
   `git ls-remote --heads https://github.com/DiabloTools/d4data 3.3`: if the live `3.3` branch exists use it (log its build number from the commit message),
   otherwise use `3.3_ptr`. Record which one in the README sheet.
4. Run: `python -I scripts\parse_notes.py` ; `python -I scripts\parse_changes.py` ;
   `python -I scripts\extract_datamine.py d4data_3.2 d4data_3.3_ptr roster.json work\datamine.json` (swap in the live root if it exists) ;
   `python -I scripts\merge.py` ; `python -I scripts\build_tables.py` ; `python -I scripts\make_xlsx.py`.
5. Verify, and report these numbers in your final message:
   - skills in table = 198; damage payloads resolved >= 94% (last run: 745 of 786).
   - patch-note damage "from" values equal to a real S15 payload (last run: 38 of 49).
   - If the S16 root is the LIVE branch: the count of rows whose Source is "PTR data + final notes override" should fall to ~0 because the data
     itself now has those values. Any note line that still disagrees with the datamine is a finding: list it, do not silently pick one.
   - Spot-check against the notes: Pulverize 175% -> 250%, Double Swing 75% -> 150%, Boulder 60% -> 120%, Trample 75% -> 150%,
     Lacerate 600% -> 900%, Charge battering ram burn 252% -> 126%, Bone Spear/Blood Lance 160% -> 175%, Firewall Ring of Fire 300% -> 100%.
     Upheaval (200%), Corpse Explosion (180%) and Blood Mist should show no payload change.

## Optional: per-rank skill values (Season 16 live)
`python -I scripts\rank_tables.py d4data_3.3 roster.json work Druid` (list any classes; `--max-rank N`, default 40) evaluates every
damage payload, cooldown, charge and cost formula at skill ranks 1..N from ONE build and writes `work\csv\skill_ranks_<class>.csv`,
`work\csv\skill_ranks_<class>_unresolved.csv` and `work\D4_S16_skill_ranks.xlsx` (a sheet per class). Spot-check: Boulder damage
R1 = 120%, R5 = 174%, R15 = 306% (table 34, SkillRankBonus). Formulas it cannot evaluate go to the unresolved file; never fill them in by hand.

## Optional: single-target DPS model (Season 16 live)
`python -I scripts\dps_tables.py d4data_3.3 dps_spec work Druid` reads `dps_spec\<class>.json` (which payloads and DoT buffs make up one
cast, hit counts, cast-time overrides, each tagged data / tooltip / assumed) and writes `work\csv\dps_<class>.csv`,
`work\csv\dps_<class>_by_rank.csv` and `work\D4_S16_dps.xlsx` (Inputs sheet + live formulas). Needs the ItemType files (weapon speed) from
`sparse_patterns.txt`. Spot-check at the defaults (rank 15, staff, 0% attack speed): Earth Spike 229.5% per cast, 0.667 s cast, 344.25 %/s;
Lacerate 2295% per cast over 2 s; Rabies base 836.4% per cast (71.4% bite + 765% poison) on a 12 s cooldown = 69.7 %/s.
A new class needs only a new spec file; the script stops with the skill and variant if a formula cannot be evaluated.

## Known limits to keep in the README sheet (do not "fix" these by guessing)
- Values are rank-1 coefficients of weapon damage per payload, not DPS. Gear, aspects, paragon, passives, attack speed, Lucky Hit and crit are excluded.
- Ternary precedence in the game's formula language was calibrated empirically: `1 + Mod.X ? A : 0` means `1 + (Mod.X ? A : 0)`.
  `PowerFinalizedAttackSpeed` is treated as 1 (dps_tables.py passes real attack speeds); passive/paragon/talent bonuses as 0. Do not change this without re-running the spot checks above.
- Payload IDs are opaque; variant-specific note lines are matched to payloads by value, so a coincidence is possible. Keep the "Source" column auditable.

## Constraints
- Do not commit or push anything. Do not edit files outside the project folder.
- Keep scripts short and standard-library plus bs4/lxml/openpyxl only. Make surgical changes; if a spot check fails, stop and explain rather than patching around it.
- Finish with: the build numbers used, the verification numbers above, and any note line that conflicts with the datamine.
