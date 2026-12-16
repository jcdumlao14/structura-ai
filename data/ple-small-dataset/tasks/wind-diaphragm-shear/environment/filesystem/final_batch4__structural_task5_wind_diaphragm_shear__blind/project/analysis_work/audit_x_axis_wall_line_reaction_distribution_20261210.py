import csv
from pathlib import Path
from collections import defaultdict

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
analysis = project / "analysis_work"

folders = {
    "L1": analysis / "A2_L1_D22_ASD_06W_CONVERGENCE_20261210",
    "L2": analysis / "A2_L2_D22_ASD_06W_20261210",
    "L3": analysis / "A2_L3_D22_ASD_06W_CONVERGENCE_20261210",
}

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

print("=" * 112)
print("X-AXIS WALL-LINE REACTION DISTRIBUTION — W01 — READ ONLY")
print("=" * 112)

all_results = {}

for level, folder in folders.items():
    print("\n" + "=" * 100)
    print(level)
    print("=" * 100)

    support_path = project / "mesh" / "supports" / f"A2_{level}_pier_springs.csv"
    disp_path = folder / "W01_nodal_displacements.csv"

    if not support_path.exists() or not disp_path.exists():
        print("MISSING INPUT:", support_path if not support_path.exists() else disp_path)
        continue

    supports = read_csv(support_path)
    displacements = read_csv(disp_path)

    ux = {str(r["node_id"]): float(r["Ux_in"]) for r in displacements}
    uy = {str(r["node_id"]): float(r["Uy_in"]) for r in displacements}

    line_sums = defaultdict(float)
    line_abs_sums = defaultdict(float)
    line_counts = defaultdict(int)
    missing = []

    axis_sums = defaultdict(float)
    axis_counts = defaultdict(int)

    for s in supports:
        axis = str(s["spring_axis"]).upper()
        line = str(s["line"])
        nid = str(s["node_id"])
        k = float(s["k_kip_per_in"])

        if axis == "X":
            if nid not in ux:
                missing.append((s["pier_id"], nid, axis))
                continue
            reaction = -k * ux[nid]
        elif axis == "Y":
            if nid not in uy:
                missing.append((s["pier_id"], nid, axis))
                continue
            reaction = -k * uy[nid]
        else:
            continue

        line_sums[(axis, line)] += reaction
        line_abs_sums[(axis, line)] += abs(reaction)
        line_counts[(axis, line)] += 1
        axis_sums[axis] += reaction
        axis_counts[axis] += 1

    all_results[level] = line_sums

    print("Support records:", len(supports))
    print("Missing displacement records:", missing)
    print("\nLINE-BY-LINE REACTIONS:")
    print(f"{'AXIS':<8}{'LINE':<10}{'PIERS':>8}{'SIGNED SUM (kip)':>22}{'SUM ABS (kip)':>18}")
    for (axis, line), value in sorted(line_sums.items()):
        print(
            f"{axis:<8}{line:<10}{line_counts[(axis,line)]:>8d}"
            f"{value:>22.9f}{line_abs_sums[(axis,line)]:>18.9f}"
        )

    print("\nAXIS TOTALS:")
    for axis in ("X", "Y"):
        print(
            f"{axis}: count={axis_counts[axis]}, "
            f"signed reaction={axis_sums[axis]:.12f} kip"
        )

    # Independent check against the solver's aggregate spring-reaction export.
    agg_path = folder / "W01_spring_reactions.csv"
    if agg_path.exists():
        agg = read_csv(agg_path)
        exported = defaultdict(float)
        for r in agg:
            axis = str(r["axis"]).upper()
            exported[axis] += float(r["reaction_kip"])
        print("\nAGGREGATED EXPORT CHECK:")
        for axis in ("X", "Y"):
            diff = axis_sums[axis] - exported[axis]
            print(
                f"{axis}: reconstructed={axis_sums[axis]:.12f}, "
                f"exported={exported[axis]:.12f}, difference={diff:.3e} kip"
            )

print("\n" + "=" * 112)
print("CROSS-MESH LINE REACTION COMPARISON")
print("=" * 112)

keys = sorted(set().union(*(set(v.keys()) for v in all_results.values())))
print(f"{'AXIS':<8}{'LINE':<10}{'L1 (kip)':>16}{'L2 (kip)':>16}{'L3 (kip)':>16}{'L2-L3 %':>14}")

for key in keys:
    vals = [all_results.get(level, {}).get(key, 0.0) for level in ("L1", "L2", "L3")]
    l1, l2, l3 = vals
    pct = abs(l2 - l3) / abs(l3) * 100 if abs(l3) > 1e-12 else float("nan")
    print(f"{key[0]:<8}{key[1]:<10}{l1:>16.6f}{l2:>16.6f}{l3:>16.6f}{pct:>14.4f}")

print("\nAUDIT COMPLETE — NO FILES MODIFIED")