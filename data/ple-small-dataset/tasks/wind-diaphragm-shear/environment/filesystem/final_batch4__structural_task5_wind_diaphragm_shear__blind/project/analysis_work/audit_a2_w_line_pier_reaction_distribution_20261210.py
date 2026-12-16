import csv
from pathlib import Path
from collections import defaultdict

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
analysis = project / "analysis_work"

levels = {
    "L1": analysis / "A2_L1_D22_ASD_06W_CONVERGENCE_20261210",
    "L2": analysis / "A2_L2_D22_ASD_06W_20261210",
    "L3": analysis / "A2_L3_D22_ASD_06W_CONVERGENCE_20261210",
}

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

all_results = {}
all_panels = defaultdict(dict)

for level, output in levels.items():
    print("\n" + "=" * 100)
    print(level)
    print("=" * 100)

    disp = {
        int(r["node_id"]): r
        for r in read_csv(output / "W01_nodal_displacements.csv")
    }
    piers = read_csv(project / "mesh" / "supports" / f"A2_{level}_pier_springs.csv")

    rows = []
    for p in piers:
        if p["line"].strip().upper() != "W":
            continue

        node = int(p["node_id"])
        axis = p["spring_axis"].strip().upper()
        if axis != "X":
            raise RuntimeError(f"{level} {p['pier_id']}: unexpected axis {axis}")
        if node not in disp:
            raise RuntimeError(f"{level} {p['pier_id']}: node {node} missing")

        ux = float(disp[node]["Ux_in"])
        uy = float(disp[node]["Uy_in"])
        k = float(p["k_kip_per_in"])
        reaction = -k * ux

        row = {
            "level": level,
            "pier_id": p["pier_id"],
            "panel": p["panel"],
            "node_id": node,
            "node_x_ft": float(disp[node]["x_ft"]),
            "node_y_ft": float(disp[node]["y_ft"]),
            "k_kip_per_in": k,
            "Ux_in": ux,
            "Uy_in": uy,
            "reaction_kip": reaction,
        }
        rows.append(row)
        all_panels[p["panel"]][level] = (
            all_panels[p["panel"]].get(level, 0.0) + reaction
        )

    total = sum(r["reaction_kip"] for r in rows)
    all_results[level] = total

    print("W-line pier count:", len(rows))
    print(f"Sum of W-line reactions: {total:.9f} kip")
    print("\nIndividual pier reactions:")
    print(
        f"{'PIER':12s} {'NODE':>6s} {'X(ft)':>9s} {'Y(ft)':>9s} "
        f"{'K':>11s} {'UX(in)':>12s} {'REACTION(kip)':>16s}"
    )
    for r in rows:
        print(
            f"{r['pier_id']:12s} {r['node_id']:6d} "
            f"{r['node_x_ft']:9.3f} {r['node_y_ft']:9.3f} "
            f"{r['k_kip_per_in']:11.3f} {r['Ux_in']:12.7f} "
            f"{r['reaction_kip']:16.8f}"
        )

print("\n" + "=" * 100)
print("PANEL-LEVEL REACTION COMPARISON")
print("=" * 100)
print(f"{'PANEL':12s} {'L1(kip)':>14s} {'L2(kip)':>14s} {'L3(kip)':>14s}")
for panel in sorted(all_panels):
    values = all_panels[panel]
    print(
        f"{panel:12s} "
        f"{values.get('L1', 0.0):14.8f} "
        f"{values.get('L2', 0.0):14.8f} "
        f"{values.get('L3', 0.0):14.8f}"
    )

print("\n" + "=" * 100)
print("TOTAL REACTION RECONCILIATION")
print("=" * 100)
for level in ("L1", "L2", "L3"):
    print(f"{level}: {all_results[level]:.9f} kip")

print("\nL2-L3 absolute difference:",
      f"{abs(all_results['L2'] - all_results['L3']):.9f} kip")
print("\nREAD-ONLY DIAGNOSTIC COMPLETE. No files modified.")