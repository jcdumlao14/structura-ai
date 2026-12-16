from pathlib import Path
import csv
import math

task = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")
mesh = task / "project" / "mesh"
analysis = task / "project" / "analysis_work"
source = Path(r"C:\Users\kambar\Documents\structura-ai-workspace\structura-ai")

levels = {
    "L1": {
        "mapping": mesh / "supports" / "A2_L1_pier_springs.csv",
        "output": analysis / "A2_L1_D22_ASD_06W_CONVERGENCE_20261210",
    },
    "L2": {
        "mapping": mesh / "supports" / "A2_L2_pier_springs.csv",
        "output": analysis / "A2_L2_D22_ASD_06W_20261210",
    },
    "L3": {
        "mapping": mesh / "supports" / "A2_L3_pier_springs.csv",
        "output": analysis / "A2_L3_D22_ASD_06W_CONVERGENCE_20261210",
    },
}

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def index_unique(rows, key, label):
    out = {}
    for r in rows:
        k = r[key]
        if k in out:
            raise ValueError(f"Duplicate {label}: {k}")
        out[k] = r
    return out

inventory_path = source / "pier_inventory.csv"
if not inventory_path.exists():
    raise FileNotFoundError(inventory_path)

inventory = {
    r["pier_id"]: r
    for r in read_csv(inventory_path)
    if r["line"].upper() == "W"
}

results = {}
reported_totals = {}

print("=" * 125)
print("W01 PHYSICAL PIER REACTION REDISTRIBUTION — L1 / L2 / L3")
print("READ ONLY — ORIGINAL INPUTS AND SOLVER OUTPUTS ARE NOT MODIFIED")
print("=" * 125)

for level, spec in levels.items():
    mapping_path = spec["mapping"]
    output = spec["output"]

    mapping_rows = [
        r for r in read_csv(mapping_path)
        if r["line"].upper() == "W"
    ]

    disp_path = output / "W01_nodal_displacements.csv"
    reaction_path = output / "W01_spring_reactions.csv"

    displacements = index_unique(
        read_csv(disp_path), "node_id", f"{level} displacement node"
    )
    reactions = read_csv(reaction_path)

    reaction_index = {}
    for r in reactions:
        key = (r["node_id"], r["axis"].upper())
        if key in reaction_index:
            raise ValueError(f"Duplicate spring reaction key {level}: {key}")
        reaction_index[key] = r

    level_results = {}

    for m in mapping_rows:
        pid = m["pier_id"]
        if pid not in inventory:
            raise ValueError(f"{pid} missing from original pier inventory")

        node = m["node_id"]
        axis = m["spring_axis"].upper()

        if node not in displacements:
            raise ValueError(f"{level} {pid}: displacement node {node} missing")

        if (node, axis) not in reaction_index:
            raise ValueError(f"{level} {pid}: spring reaction record missing")

        d = displacements[node]
        inv = inventory[pid]

        u = float(d["Ux_in"] if axis == "X" else d["Uy_in"])
        k = float(m["k_kip_per_in"])
        reconstructed = -k * u

        assigned_x = float(m["node_x_ft"])
        assigned_y = float(m["node_y_ft"])
        true_x = float(inv["mid_x_ft"])
        true_y = float(inv["mid_y_ft"])

        distance = math.hypot(assigned_x - true_x, assigned_y - true_y)
        recorded_distance = float(m["distance_ft"])

        level_results[pid] = {
            "panel": m["panel"],
            "axis": axis,
            "node": node,
            "x": assigned_x,
            "y": assigned_y,
            "true_x": true_x,
            "true_y": true_y,
            "distance": distance,
            "recorded_distance": recorded_distance,
            "k": k,
            "u": u,
            "reaction": reconstructed,
        }

    results[level] = level_results

    # Sum reactions by physical pier, not by node ID.
    total = sum(r["reaction"] for r in level_results.values())
    reported = sum(
        float(r["reaction_kip"])
        for r in reactions
        if r["axis"].upper() == "X"
        and float(r["spring_k_kip_per_in"]) > 0
        and any(
            m["node_id"] == r["node_id"] and m["spring_axis"].upper() == "X"
            for m in mapping_rows
        )
    )

    reported_totals[level] = total

    print(f"\n{level}: W-line piers={len(level_results)}")
    print(f"  Physical-pier reconstructed W01 reaction: {total:+.9f} kip")
    print(f"  Sum of W-axis spring reaction records:      {reported:+.9f} kip")
    print(f"  Difference:                                 {total-reported:+.3e} kip")

    max_distance_error = max(
        abs(r["distance"] - r["recorded_distance"])
        for r in level_results.values()
    )
    print(f"  Maximum mapping-distance discrepancy:      {max_distance_error:.3e} ft")

print("\n" + "=" * 125)
print("PER-PIER W01 COMPARISON")
print("=" * 125)
print(
    f"{'Pier':<12} {'k kip/in':>10} {'L1 R kip':>12} {'L2 R kip':>12} "
    f"{'L3 R kip':>12} {'L2-L3':>12} {'L1 d ft':>9} {'L2 d ft':>9} {'L3 d ft':>9}"
)

all_ids = sorted(results["L1"])
if set(all_ids) != set(results["L2"]) or set(all_ids) != set(results["L3"]):
    raise ValueError("W-line physical pier IDs differ across mesh levels")

for pid in all_ids:
    a, b, c = (results[level][pid] for level in ("L1", "L2", "L3"))
    print(
        f"{pid:<12} {a['k']:>10.3f} "
        f"{a['reaction']:>12.6f} {b['reaction']:>12.6f} "
        f"{c['reaction']:>12.6f} "
        f"{c['reaction']-b['reaction']:>+12.6f} "
        f"{a['distance']:>9.3f} {b['distance']:>9.3f} {c['distance']:>9.3f}"
    )

print("\n" + "=" * 125)
print("L2-TO-L3 CHANGE CONTRIBUTIONS")
print("=" * 125)

delta_total = reported_totals["L3"] - reported_totals["L2"]
sum_abs = 0.0

contributions = []
for pid in all_ids:
    delta = results["L3"][pid]["reaction"] - results["L2"][pid]["reaction"]
    sum_abs += abs(delta)
    contributions.append((pid, delta))

for pid, delta in sorted(contributions, key=lambda x: abs(x[1]), reverse=True):
    share = (delta / delta_total * 100.0) if abs(delta_total) > 1e-12 else 0.0
    print(f"{pid:<12} delta={delta:+.6f} kip | signed share of net change={share:+.2f}%")

print(f"\nNet L2-to-L3 change: {delta_total:+.9f} kip")
print(f"Sum of absolute individual pier changes: {sum_abs:.9f} kip")
print(f"Cancellation ratio: {abs(delta_total)/sum_abs:.4%}" if sum_abs else "Cancellation ratio: n/a")

print("\n" + "=" * 125)
print("ASSIGNED-NODE DISPLACEMENT COMPARISON")
print("=" * 125)
print(f"{'Pier':<12} {'L1 U in':>12} {'L2 U in':>12} {'L3 U in':>12} {'L2-L3':>12}")

for pid in all_ids:
    a, b, c = (results[level][pid] for level in ("L1", "L2", "L3"))
    print(
        f"{pid:<12} {a['u']:>12.7f} {b['u']:>12.7f} "
        f"{c['u']:>12.7f} {c['u']-b['u']:>+12.7f}"
    )

print("\n" + "=" * 125)
print("DIAGNOSTIC LIMITATIONS")
print("=" * 125)
print("- Reactions are reconstructed as -k*u for each physical pier.")
print("- Multiple piers sharing a node are separated using their individual k values.")
print("- Assigned-node displacements are not midpoint-interpolated.")
print("- No spring, mesh, load, material, or solver input was changed.")
print("- This comparison identifies reaction redistribution; it does not establish convergence.")

print("\nAUDIT COMPLETE")