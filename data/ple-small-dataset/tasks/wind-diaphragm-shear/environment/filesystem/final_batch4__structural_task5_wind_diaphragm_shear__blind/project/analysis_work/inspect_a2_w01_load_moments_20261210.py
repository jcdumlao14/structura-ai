import csv
import math
from pathlib import Path

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
load_dir = project / "mesh" / "loads" / "candidate_roof_reactions_20261209"

levels = ["L1", "L2", "L3"]
results = []

print("=" * 110)
print("READ-ONLY W01 LOAD FILE FORCE AND MOMENT AUDIT")
print("=" * 110)
print("Load directory:", load_dir)

for level in levels:
    path = load_dir / f"A2_{level}_W01_roof_reaction_candidate.csv"

    print("\n" + "=" * 100)
    print("LEVEL:", level)
    print("FILE:", path)

    if not path.exists():
        print("FILE NOT FOUND")
        continue

    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fields = reader.fieldnames or []

    print("Rows:", len(rows))
    print("Columns:", fields)

    required = ["x_ft", "y_ft", "Fx_kip", "Fy_kip"]
    missing = [c for c in required if c not in fields]

    if missing:
        print("MISSING REQUIRED COLUMNS:", missing)
        if rows:
            print("First row:", rows[0])
        continue

    sx = sy = mz = 0.0
    abs_fx = abs_fy = 0.0
    nonzero = 0

    for r in rows:
        x = float(r["x_ft"])
        y = float(r["y_ft"])
        fx = float(r["Fx_kip"])
        fy = float(r["Fy_kip"])

        sx += fx
        sy += fy
        mz += x * fy - y * fx
        abs_fx += abs(fx)
        abs_fy += abs(fy)

        if abs(fx) > 1e-12 or abs(fy) > 1e-12:
            nonzero += 1

    result = {
        "level": level,
        "rows": len(rows),
        "nonzero": nonzero,
        "Fx": sx,
        "Fy": sy,
        "Mz": mz,
        "ASD_Fx": 0.6 * sx,
        "ASD_Fy": 0.6 * sy,
        "ASD_Mz": 0.6 * mz,
        "abs_Fx_sum": abs_fx,
        "abs_Fy_sum": abs_fy,
    }
    results.append(result)

    print(f"Nonzero load nodes: {nonzero}")
    print(f"Unfactored Fx:       {sx:.12f} kip")
    print(f"Unfactored Fy:       {sy:.12f} kip")
    print(f"Unfactored Mz:       {mz:.12f} kip-ft")
    print(f"ASD Fx (0.6):        {0.6*sx:.12f} kip")
    print(f"ASD Fy (0.6):        {0.6*sy:.12f} kip")
    print(f"ASD Mz (0.6):        {0.6*mz:.12f} kip-ft")
    print(f"Sum |Fx|:            {abs_fx:.12f} kip")
    print(f"Sum |Fy|:            {abs_fy:.12f} kip")

    print("\nFirst three records:")
    for r in rows[:3]:
        print(r)

print("\n" + "=" * 110)
print("CROSS-MESH COMPARISON")
print("=" * 110)

if len(results) == 3:
    ref = results[1]
    print(f"{'Level':<8}{'Rows':>8}{'Fx ASD':>18}{'Fy ASD':>18}{'Mz ASD':>22}")
    for r in results:
        print(
            f"{r['level']:<8}{r['rows']:>8}"
            f"{r['ASD_Fx']:>18.9f}"
            f"{r['ASD_Fy']:>18.9f}"
            f"{r['ASD_Mz']:>22.9f}"
        )

    print("\nDifferences relative to L2:")
    for r in results:
        print(
            f"{r['level']}: "
            f"dFx={r['ASD_Fx']-ref['ASD_Fx']:+.12e} kip, "
            f"dFy={r['ASD_Fy']-ref['ASD_Fy']:+.12e} kip, "
            f"dMz={r['ASD_Mz']-ref['ASD_Mz']:+.12e} kip-ft"
        )
else:
    print("Comparison incomplete: expected all three load files.")

print("\nREAD-ONLY AUDIT COMPLETE. NO INPUT FILES MODIFIED.")