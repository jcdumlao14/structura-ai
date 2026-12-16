import csv
import math
from pathlib import Path

root = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")
loads = root / "project" / "mesh" / "loads"

files = []
for level in ("L1", "L2", "L3"):
    files.append((level, "candidate", loads / "candidate_roof_reactions_20261209" / f"A2_{level}_W01_roof_reaction_candidate.csv"))
    files.append((level, "nodal_export", loads / f"A2_{level}_W01_nodal_loads.csv"))

def read_rows(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames or [], list(reader)

def find_col(headers, aliases):
    lookup = {h.lower(): h for h in headers}
    for alias in aliases:
        if alias.lower() in lookup:
            return lookup[alias.lower()]
    return None

def number(row, col):
    try:
        return float(row[col])
    except (TypeError, ValueError, KeyError):
        return None

print("=" * 105)
print("W01 CANDIDATE REACTION VS NODAL-LOAD EXPORT")
print("=" * 105)

for level, kind, path in files:
    print(f"\n{'-'*105}")
    print(f"LEVEL: {level} | FILE TYPE: {kind}")
    print(f"FILE: {path}")

    if not path.exists():
        print("FILE NOT FOUND")
        continue

    headers, rows = read_rows(path)
    print("ROWS:", len(rows))
    print("COLUMNS:", headers)

    for i, row in enumerate(rows[:3], 1):
        print(f"SAMPLE {i}:", row)

    xcol = find_col(headers, ["x_ft", "node_x_ft", "x", "X_ft", "x_coord_ft"])
    ycol = find_col(headers, ["y_ft", "node_y_ft", "y", "Y_ft", "y_coord_ft"])
    fxcol = find_col(headers, ["Fx_kip", "fx_kip", "Fx", "fx", "load_fx_kip"])
    fycol = find_col(headers, ["Fy_kip", "fy_kip", "Fy", "fy", "load_fy_kip"])

    print("DETECTED:", {"x": xcol, "y": ycol, "Fx": fxcol, "Fy": fycol})

    if all((xcol, ycol, fxcol, fycol)):
        sx = sy = mz = 0.0
        valid = 0
        for row in rows:
            x, y = number(row, xcol), number(row, ycol)
            fx, fy = number(row, fxcol), number(row, fycol)
            if None not in (x, y, fx, fy):
                sx += fx
                sy += fy
                mz += x * fy - y * fx
                valid += 1

        print("VALID COORDINATE/FORCE ROWS:", valid)
        print(f"UNFACTORED SUM Fx = {sx:.12f} kip")
        print(f"UNFACTORED SUM Fy = {sy:.12f} kip")
        print(f"UNFACTORED Mz     = {mz:.12f} kip-ft")
        print(f"ASD 0.6 SUM Fx    = {0.6*sx:.12f} kip")
        print(f"ASD 0.6 SUM Fy    = {0.6*sy:.12f} kip")
        print(f"ASD 0.6 Mz        = {0.6*mz:.12f} kip-ft")
    else:
        print("Moment calculation deferred: coordinate/force columns not all present.")

print("\n" + "=" * 105)
print("RELATED MESH NODE FILES")
print("=" * 105)

mesh = root / "project" / "mesh"
for path in sorted(mesh.glob("*.csv")):
    if any(word in path.name.lower() for word in ("node", "mesh")):
        print(path.name)

print("\nREAD-ONLY INSPECTION COMPLETE. NO FILES MODIFIED.")