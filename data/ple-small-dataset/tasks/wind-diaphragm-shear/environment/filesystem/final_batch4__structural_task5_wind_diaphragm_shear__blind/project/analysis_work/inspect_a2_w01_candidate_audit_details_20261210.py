import csv
from pathlib import Path
from collections import defaultdict

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
loads = project / "mesh" / "loads"
candidate_dir = loads / "candidate_roof_reactions_20261209"

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames or [], list(reader)

def find_column(headers, aliases):
    lookup = {h.lower(): h for h in headers}
    for name in aliases:
        if name.lower() in lookup:
            return lookup[name.lower()]
    return None

def num(row, col):
    try:
        return float(row[col])
    except (TypeError, ValueError, KeyError):
        return None

print("=" * 105)
print("1. DIRECT CANDIDATE W01 FILES")
print("=" * 105)

for level in ("L1", "L2", "L3"):
    path = candidate_dir / f"A2_{level}_W01_roof_reaction_candidate.csv"
    print(f"\n{level}: {path}")
    if not path.exists():
        print("MISSING")
        continue

    headers, rows = read_csv(path)
    print("Rows:", len(rows))
    print("Columns:", headers)
    for i, row in enumerate(rows[:3], 1):
        print(f"Sample {i}:", row)

    xcol = find_column(headers, ["x_ft", "node_x_ft", "x", "X_ft"])
    ycol = find_column(headers, ["y_ft", "node_y_ft", "y", "Y_ft"])
    fxcol = find_column(headers, ["Fx_kip", "fx_kip", "Fx", "fx"])
    fycol = find_column(headers, ["Fy_kip", "fy_kip", "Fy", "fy"])
    print("Detected coordinate/force fields:", {
        "x": xcol, "y": ycol, "Fx": fxcol, "Fy": fycol
    })

    if all((xcol, ycol, fxcol, fycol)):
        fx_total = fy_total = mz = 0.0
        valid = 0
        for row in rows:
            x, y = num(row, xcol), num(row, ycol)
            fx, fy = num(row, fxcol), num(row, fycol)
            if None not in (x, y, fx, fy):
                fx_total += fx
                fy_total += fy
                mz += x * fy - y * fx
                valid += 1
        print(f"Valid rows: {valid}")
        print(f"Sum Fx: {fx_total:.12f} kip")
        print(f"Sum Fy: {fy_total:.12f} kip")
        print(f"Mz:     {mz:.12f} kip-ft")
        print(f"ASD 0.6 Fx: {0.6*fx_total:.12f} kip")
        print(f"ASD 0.6 Fy: {0.6*fy_total:.12f} kip")
        print(f"ASD 0.6 Mz: {0.6*mz:.12f} kip-ft")

print("\n" + "=" * 105)
print("2. DIRECT CANDIDATE EQUILIBRIUM AUDITS")
print("=" * 105)

for filename in ("global_equilibrium_audit.csv", "line_equilibrium_audit.csv"):
    path = candidate_dir / filename
    print(f"\nFILE: {path}")
    if not path.exists():
        print("MISSING")
        continue
    headers, rows = read_csv(path)
    print("Rows:", len(rows))
    print("Columns:", headers)
    for i, row in enumerate(rows[:12], 1):
        print(f"Row {i}:", row)
    if len(rows) > 12:
        print(f"... {len(rows)-12} additional rows not printed")

print("\n" + "=" * 105)
print("3. CANDIDATE VS OLDER NODAL EXPORT — W01")
print("=" * 105)

for level in ("L1", "L2", "L3"):
    candidate = candidate_dir / f"A2_{level}_W01_roof_reaction_candidate.csv"
    older = loads / f"A2_{level}_W01_nodal_loads.csv"
    print(f"\n{level}:")
    if not candidate.exists() or not older.exists():
        print("One or both files missing.")
        continue

    ch, cr = read_csv(candidate)
    oh, orows = read_csv(older)

    cx = find_column(ch, ["x_ft", "node_x_ft", "x", "X_ft"])
    cy = find_column(ch, ["y_ft", "node_y_ft", "y", "Y_ft"])
    cfx = find_column(ch, ["Fx_kip", "fx_kip", "Fx", "fx"])
    cfy = find_column(ch, ["Fy_kip", "fy_kip", "Fy", "fy"])

    ox = find_column(oh, ["x_ft", "node_x_ft", "x", "X_ft"])
    oy = find_column(oh, ["y_ft", "node_y_ft", "y", "Y_ft"])
    ofx = find_column(oh, ["Fx_kip", "fx_kip", "Fx", "fx"])
    ofy = find_column(oh, ["Fy_kip", "fy_kip", "Fy", "fy"])

    print("Candidate columns:", ch)
    print("Older export columns:", oh)

    if not all((cx, cy, cfx, cfy, ox, oy, ofx, ofy)):
        print("Coordinate/force comparison unavailable due to column names.")
        continue

    def coordinate_map(rows, xcol, ycol, fxcol, fycol):
        result = {}
        for row in rows:
            x, y = num(row, xcol), num(row, ycol)
            fx, fy = num(row, fxcol), num(row, fycol)
            if None not in (x, y, fx, fy):
                result[(round(x, 6), round(y, 6))] = (fx, fy)
        return result

    cm = coordinate_map(cr, cx, cy, cfx, cfy)
    om = coordinate_map(orows, ox, oy, ofx, ofy)
    common = set(cm) & set(om)
    only_candidate = set(cm) - set(om)
    only_older = set(om) - set(cm)

    max_dfx = max((abs(cm[p][0] - om[p][0]) for p in common), default=0.0)
    max_dfy = max((abs(cm[p][1] - om[p][1]) for p in common), default=0.0)

    print("Candidate coordinate count:", len(cm))
    print("Older export coordinate count:", len(om))
    print("Common coordinates:", len(common))
    print("Candidate-only coordinates:", len(only_candidate))
    print("Older-only coordinates:", len(only_older))
    print(f"Maximum common-coordinate |dFx|: {max_dfx:.12g} kip")
    print(f"Maximum common-coordinate |dFy|: {max_dfy:.12g} kip")

print("\nREAD-ONLY INSPECTION COMPLETE. NO FILES MODIFIED.")