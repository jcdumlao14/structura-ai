from pathlib import Path
import csv
import re

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
analysis = project / "analysis_work"
trial = analysis / "A2_L2_D22_36_4_2_trial_20261210"
mesh = project / "mesh"

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

print("=" * 100)
print("1. STEEL CATALOGUE FILE INVENTORY")
print("=" * 100)

catalog_files = []
for p in project.rglob("*"):
    if not p.is_file() or "analysis_work" in p.parts or "90_archive" in p.parts:
        continue
    if any(s in p.name.lower() for s in ("steel", "chord", "collector", "section", "member", "shape")):
        catalog_files.append(p)

for p in sorted(catalog_files):
    print(f"{p.relative_to(project)} | {p.stat().st_size:,} bytes")

print("\n" + "=" * 100)
print("2. CATALOGUE CSV CONTENT")
print("=" * 100)

for p in sorted(catalog_files):
    if p.suffix.lower() != ".csv":
        continue
    rows = read_csv(p)
    print(f"\nFILE: {p.relative_to(project)}")
    print("Rows:", len(rows))
    if rows:
        print("Columns:", list(rows[0].keys()))
        for r in rows[:20]:
            print(r)

print("\n" + "=" * 100)
print("3. L2 BAR ELEMENT GEOMETRY")
print("=" * 100)

bar_candidates = [
    mesh / "bars" / "A2_L2_bar_elements.csv",
    mesh / "A2_L2_bar_elements.csv",
]

bar_file = next((p for p in bar_candidates if p.exists()), None)
if bar_file is None:
    print("Bar element file not found in expected locations.")
else:
    bars = read_csv(bar_file)
    print("File:", bar_file)
    print("Rows:", len(bars))
    print("Columns:", list(bars[0].keys()) if bars else [])
    for r in bars[:15]:
        print(r)

print("\n" + "=" * 100)
print("4. BAR FORCE OUTPUT INVENTORY AND SCHEMA")
print("=" * 100)

force_files = sorted(trial.glob("*/bar_forces.csv"))
if not force_files:
    force_files = sorted(trial.rglob("*bar*force*.csv"))

print("Force files found:", len(force_files))
for p in force_files[:20]:
    rows = read_csv(p)
    print(f"\nFILE: {p.relative_to(trial)}")
    print("Rows:", len(rows))
    print("Columns:", list(rows[0].keys()) if rows else [])
    for r in rows[:3]:
        print(r)

print("\n" + "=" * 100)
print("5. MAXIMUM ABSOLUTE BAR FORCE BY MEMBER — ALL SCENARIOS")
print("=" * 100)

member_max = {}
scenario_max = {}

for p in force_files:
    rows = read_csv(p)
    scenario_match = re.search(r"W\d{2}", str(p))
    scenario = scenario_match.group(0) if scenario_match else p.parent.name

    for r in rows:
        member_key = next(
            (k for k in r if k.lower() in ("bar_id", "element_id", "member_id", "chord_id", "id")),
            None
        )
        force_key = next(
            (k for k in r if "force" in k.lower() and ("kip" in k.lower() or "axial" in k.lower())),
            None
        )

        if member_key is None or force_key is None:
            continue

        member = r[member_key]
        force = float(r[force_key])
        item = {
            "scenario": scenario,
            "member": member,
            "force": force,
            "row": r
        }

        if member not in member_max or abs(force) > abs(member_max[member]["force"]):
            member_max[member] = item

        if scenario not in scenario_max or abs(force) > abs(scenario_max[scenario]["force"]):
            scenario_max[scenario] = item

for scenario in sorted(scenario_max):
    r = scenario_max[scenario]
    print(f"{scenario}: {r['member']} | signed force={r['force']:.6f} kip")

print("\nUnique members with force results:", len(member_max))
for member, r in sorted(member_max.items()):
    print(f"{member:24} {r['force']:12.6f} kip | governing {r['scenario']}")

print("\n" + "=" * 100)
print("6. EOR STEEL / CHORD / COLLECTOR DESIGN REQUIREMENTS")
print("=" * 100)

pdfs = list((project / "30_structural").glob("*Design*Criteria*.pdf"))
if pdfs:
    from pypdf import PdfReader
    reader = PdfReader(str(pdfs[0]))
    terms = re.compile(
        r"chord|collector|steel|compression|tension|buckl|unbraced|splice|"
        r"allowable|yield|section|bar element|29,000|29000",
        re.I
    )
    for page_num, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        if terms.search(text):
            print(f"\n--- PDF PAGE {page_num} ---")
            lines = text.splitlines()
            for i, line in enumerate(lines):
                if terms.search(line):
                    lo = max(0, i-1)
                    hi = min(len(lines), i+2)
                    for j in range(lo, hi):
                        print(lines[j])
                    print()

print("\n" + "=" * 100)
print("7. TRIAL SECTION AND STEEL ASSUMPTION REFERENCES")
print("=" * 100)

solver = analysis / "solve_a2_l2_d22_trial_20261210.py"
if solver.exists():
    lines = solver.read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if re.search(r"TRIAL_SECTION|TRIAL_AREA|STEEL_E|splice|unbraced|compression|tension", line, re.I):
            lo = max(0, i-2)
            hi = min(len(lines), i+4)
            print(f"\nSolver lines {lo+1}-{hi}:")
            for j in range(lo, hi):
                print(f"{j+1:5}: {lines[j]}")

print("\nInspection complete. No project files modified.")
