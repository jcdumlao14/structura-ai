from pathlib import Path
import csv
import re

task = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")
project = task / "project"
analysis = project / "analysis_work"
source = Path(r"C:\Users\kambar\Documents\structura-ai-workspace\structura-ai")
output = analysis / "A2_L2_preliminary_trial_20261210"

def show_csv(path, max_rows=3):
    print(f"\nFILE: {path}")
    if not path.exists():
        print("  MISSING")
        return
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        print("  columns:", reader.fieldnames)
        for i, row in enumerate(reader):
            if i >= max_rows:
                break
            print(" ", row)

print("=" * 88)
print("1. PRELIMINARY SOLVER SOURCE AUDIT")
print("=" * 88)

solver = analysis / "solve_a2_l2_preliminary.py"
if not solver.exists():
    print("Solver script not found:", solver)
else:
    lines = solver.read_text(encoding="utf-8-sig").splitlines()
    patterns = [
        r"Gprime|G_prime|Gprime_kip|deck_zone|deck_catalog",
        r"EAx|EAy|Ghat|12\.0\s*\*|12000",
        r"combined|spring|pier_springs",
        r"area_in2|steel_E|bar_type|bar_elements",
        r"gauss|detJ|Jacobian|B\s*=|stiffness|ke\s*\+=",
        r"unit_shear|shear_plf|gamma|strain",
        r"reaction|residual|equilibrium|force.balance",
        r"displacement|max_u|deflection|drift",
        r"to_csv|DictWriter|writerow|xlsx|csv",
    ]
    selected = set()
    for i, line in enumerate(lines):
        if any(re.search(p, line, re.I) for p in patterns):
            for j in range(max(0, i-2), min(len(lines), i+3)):
                selected.add(j)
    for i in sorted(selected):
        print(f"{i+1:4}: {lines[i]}")
    print(f"\nTotal solver lines: {len(lines)}")

print("\n" + "=" * 88)
print("2. PRELIMINARY OUTPUT INVENTORY")
print("=" * 88)
if not output.exists():
    print("Output folder missing:", output)
else:
    files = sorted(p for p in output.rglob("*") if p.is_file())
    print("Files:", len(files))
    for p in files:
        print(f"{p.relative_to(output)} | {p.stat().st_size:,} bytes")
    for p in files:
        if p.suffix.lower() == ".csv":
            show_csv(p, 2)

print("\n" + "=" * 88)
print("3. DECK CANDIDATE GPRIME AUDIT")
print("=" * 88)
candidate = project / "deck_zone_candidates.csv"
if candidate.exists():
    with candidate.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    print("Rows:", len(rows))
    print("Columns:", list(rows[0]) if rows else [])
    if rows:
        for zone in sorted(set(r.get("zone", "") for r in rows)):
            subset = [r for r in rows if r.get("zone") == zone]
            values = []
            for r in subset:
                try:
                    values.append((float(r["Gprime_kip_per_in"]), r.get("deck_type", "")))
                except (ValueError, KeyError):
                    pass
            if values:
                print(f"{zone}: min={min(values)} max={max(values)} options={len(values)}")
        print("\nFirst 8 candidate rows:")
        for r in rows[:8]:
            print(r)
else:
    print("Missing:", candidate)

print("\n" + "=" * 88)
print("4. DECK CATALOG GPRIME AUDIT")
print("=" * 88)
catalog = project / "deck_catalog_asd.csv"
if catalog.exists():
    show_csv(catalog, 12)
else:
    print("Missing:", catalog)

print("\n" + "=" * 88)
print("5. L1/L2/L3 INPUT PROPERTY CONSISTENCY")
print("=" * 88)
mesh = project / "mesh"
for level in ("L1", "L2", "L3"):
    path = mesh / f"A2_{level}_q4_connectivity.csv"
    if not path.exists():
        print(level, "missing connectivity")
        continue
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    print(f"{level}: elements={len(rows)}")
    for col in ("EAx_kip_per_ft", "EAy_kip_per_ft"):
        vals = sorted(set(r.get(col, "") for r in rows))
        print(f"  {col}: {vals[:12]}{' ...' if len(vals)>12 else ''}")

print("\nREAD-ONLY AUDIT COMPLETE.")
