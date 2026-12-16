from pathlib import Path
import csv

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
ANALYSIS = PROJECT / "analysis_work"
LOADS = PROJECT / "mesh" / "loads"

def show_source(path, start=1, end=None):
    print("\n" + "=" * 110)
    print("SOURCE:", path)
    print("=" * 110)
    if not path.exists():
        print("NOT FOUND")
        return
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    last = min(len(lines), end or len(lines))
    for i in range(start - 1, last):
        print(f"{i+1:4d}: {lines[i]}")

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def inspect_load_file(level):
    path = LOADS / f"A2_{level}_W01_nodal_loads.csv"
    print("\n" + "=" * 110)
    print(f"{level} NODAL LOAD EXPORT")
    print("=" * 110)
    print("Path:", path)
    if not path.exists():
        print("NOT FOUND")
        return

    rows = read_csv(path)
    print("Rows:", len(rows))
    print("Columns:", list(rows[0].keys()) if rows else [])
    if not rows:
        return

    print("First 5 rows:")
    for row in rows[:5]:
        print(row)
    print("Last 5 rows:")
    for row in rows[-5:]:
        print(row)

    print("\nNumeric field totals:")
    for field in rows[0].keys():
        vals = []
        ok = True
        for row in rows:
            try:
                vals.append(float(row[field]))
            except (ValueError, TypeError):
                ok = False
                break
        if ok and vals:
            print(f"  {field}: sum={sum(vals):.12g}, min={min(vals):.12g}, max={max(vals):.12g}")

    # Identify common coordinate and force fields for a first-pass moment check.
    aliases = {
        "x": ["x_ft", "node_x_ft", "x", "X_ft"],
        "y": ["y_ft", "node_y_ft", "y", "Y_ft"],
        "fx": ["Fx_kip", "fx_kip", "Fx", "fx"],
        "fy": ["Fy_kip", "fy_kip", "Fy", "fy"],
    }
    fields = list(rows[0].keys())
    found = {}
    for key, choices in aliases.items():
        found[key] = next((c for c in choices if c in fields), None)

    print("\nDetected coordinate/force fields:", found)
    if all(found.values()):
        fx = sum(float(r[found["fx"]]) for r in rows)
        fy = sum(float(r[found["fy"]]) for r in rows)
        mz = sum(
            float(r[found["x"]]) * float(r[found["fy"]])
            - float(r[found["y"]]) * float(r[found["fx"]])
            for r in rows
        )
        print(f"Resultant Fx={fx:.12f} kip")
        print(f"Resultant Fy={fy:.12f} kip")
        print(f"Moment Mz={mz:.12f} kip-ft")
    else:
        print("Moment calculation skipped: coordinate/force columns not identified.")

print("=" * 110)
print("READ-ONLY W01 LOAD LINEAGE AND NODAL EXPORT INSPECTION")
print("=" * 110)

show_source(ANALYSIS / "audit_load_lineage.py", 1, 250)
show_source(ANALYSIS / "inspect_a2_w01_load_representations_20261210.py", 1, 240)

for level in ("L1", "L2", "L3"):
    inspect_load_file(level)

print("\n" + "=" * 110)
print("CANDIDATE LOAD FILES")
print("=" * 110)
candidate_dir = LOADS / "candidate_roof_reactions_20261209"
for level in ("L1", "L2", "L3"):
    path = candidate_dir / f"A2_{level}_W01_roof_reaction_candidate.csv"
    print(f"{level}: exists={path.exists()} path={path}")

print("\nREAD-ONLY INSPECTION COMPLETE. NO PROJECT INPUTS MODIFIED.")