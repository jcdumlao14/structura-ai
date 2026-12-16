from pathlib import Path
import csv
import math

task = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")
mesh = task / "project" / "mesh"
analysis = task / "project" / "analysis_work"
source = Path(r"C:\Users\kambar\Documents\structura-ai-workspace\structura-ai")

levels = {
    "L1": (
        mesh / "supports" / "A2_L1_pier_springs.csv",
        analysis / "A2_L1_D22_ASD_06W_CONVERGENCE_20261210",
        mesh / "A2_L1_nodes.csv",
    ),
    "L2": (
        mesh / "supports" / "A2_L2_pier_springs.csv",
        analysis / "A2_L2_D22_ASD_06W_20261210",
        mesh / "A2_L2_nodes.csv",
    ),
    "L3": (
        mesh / "supports" / "A2_L3_pier_springs.csv",
        analysis / "A2_L3_D22_ASD_06W_CONVERGENCE_20261210",
        mesh / "A2_L3_nodes.csv",
    ),
}

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def find_nodes_file(level):
    candidates = [
        mesh / f"A2_{level}_nodes.csv",
        mesh / level / f"A2_{level}_nodes.csv",
        mesh / "nodes" / f"A2_{level}_nodes.csv",
    ]
    for p in candidates:
        if p.exists():
            return p
    raise FileNotFoundError(
        f"Could not locate node coordinate file for {level}. Tried: "
        + ", ".join(str(x) for x in candidates)
    )

inventory = {
    r["pier_id"]: r
    for r in read_csv(source / "pier_inventory.csv")
    if r["line"].upper() == "W"
}

all_results = {}

print("=" * 125)
print("W01 W-LINE PHYSICAL-MIDPOINT INTERPOLATION AUDIT")
print("DIAGNOSTIC ONLY — NO SPRING LOCATIONS OR SOLVER INPUTS MODIFIED")
print("=" * 125)

for level, (mapping_path, output, _) in levels.items():
    mapping = [
        r for r in read_csv(mapping_path)
        if r["line"].upper() == "W"
    ]

    disp_rows = read_csv(output / "W01_nodal_displacements.csv")
    disp = {r["node_id"]: r for r in disp_rows}

    node_path = find_nodes_file(level)
    node_rows = read_csv(node_path)

    # Boundary displacement field: nodes on x=0.
    boundary = []
    for n in node_rows:
        x = float(n.get("x_ft", n.get("x", "nan")))
        y = float(n.get("y_ft", n.get("y", "nan")))
        node_id = str(n.get("node_id", n.get("id", "")))

        if abs(x) < 1e-8 and node_id in disp:
            boundary.append((y, node_id, float(disp[node_id]["Ux_in"])))

    boundary.sort()
    if len(boundary) < 2:
        raise RuntimeError(f"{level}: insufficient x=0 boundary nodes")

    level_data = {}

    for m in mapping:
        pid = m["pier_id"]
        node_id = m["node_id"]
        k = float(m["k_kip_per_in"])
        y_mid = float(inventory[pid]["mid_y_ft"])

        if node_id not in disp:
            raise RuntimeError(f"{level} {pid}: assigned node absent from displacement file")

        assigned_u = float(disp[node_id]["Ux_in"])

        lower = None
        upper = None
        for item in boundary:
            if item[0] <= y_mid + 1e-10:
                lower = item
            if item[0] >= y_mid - 1e-10:
                upper = item
                break

        if lower is None or upper is None:
            raise RuntimeError(f"{level} {pid}: midpoint outside boundary node range")

        if abs(upper[0] - lower[0]) < 1e-10:
            interp_u = lower[2]
        else:
            ratio = (y_mid - lower[0]) / (upper[0] - lower[0])
            interp_u = lower[2] + ratio * (upper[2] - lower[2])

        delta_u = assigned_u - interp_u
        assigned_r = -k * assigned_u
        interp_r = -k * interp_u
        delta_r = assigned_r - interp_r

        level_data[pid] = {
            "k": k,
            "y_mid": y_mid,
            "assigned_u": assigned_u,
            "interp_u": interp_u,
            "delta_u": delta_u,
            "assigned_r": assigned_r,
            "interp_r": interp_r,
            "delta_r": delta_r,
            "bracket": (lower[0], upper[0]),
        }

    all_results[level] = level_data

    sum_assigned = sum(r["assigned_r"] for r in level_data.values())
    sum_interp = sum(r["interp_r"] for r in level_data.values())
    sum_delta = sum(r["delta_r"] for r in level_data.values())

    print(f"\n{level}: {len(level_data)} W-line piers")
    print(f"  Sum assigned-node reactions:          {sum_assigned:+.9f} kip")
    print(f"  Sum midpoint-interpolated reactions:  {sum_interp:+.9f} kip")
    print(f"  Difference (assigned - interpolated):{sum_delta:+.9f} kip")
    print(f"  Max |displacement difference|:        {max(abs(r['delta_u']) for r in level_data.values()):.8f} in")
    print(f"  Max |reaction difference|:            {max(abs(r['delta_r']) for r in level_data.values()):.8f} kip")

print("\n" + "=" * 125)
print("PER-PIER MIDPOINT INTERPOLATION")
print("=" * 125)
print(
    f"{'Pier':<12} {'L1 dU in':>12} {'L2 dU in':>12} {'L3 dU in':>12} "
    f"{'L1 dR kip':>12} {'L2 dR kip':>12} {'L3 dR kip':>12}"
)

for pid in sorted(all_results["L1"]):
    a, b, c = (all_results[level][pid] for level in ("L1", "L2", "L3"))
    print(
        f"{pid:<12} {a['delta_u']:>12.7f} {b['delta_u']:>12.7f} {c['delta_u']:>12.7f} "
        f"{a['delta_r']:>12.6f} {b['delta_r']:>12.6f} {c['delta_r']:>12.6f}"
    )

print("\n" + "=" * 125)
print("ATTACHMENT-DISCRETIZATION CONTRIBUTION BY MESH")
print("=" * 125)

for level in ("L1", "L2", "L3"):
    rows = all_results[level]
    total = sum(r["delta_r"] for r in rows.values())
    abs_total = sum(abs(r["delta_r"]) for r in rows.values())
    max_pid = max(rows, key=lambda p: abs(rows[p]["delta_r"]))
    print(
        f"{level}: net={total:+.9f} kip | sum_abs={abs_total:.9f} kip | "
        f"largest={max_pid} ({rows[max_pid]['delta_r']:+.6f} kip)"
    )

print("\n" + "=" * 125)
print("L2-TO-L3 CHANGE")
print("=" * 125)

actual_l2 = sum(r["assigned_r"] for r in all_results["L2"].values())
actual_l3 = sum(r["assigned_r"] for r in all_results["L3"].values())
interp_l2 = sum(r["interp_r"] for r in all_results["L2"].values())
interp_l3 = sum(r["interp_r"] for r in all_results["L3"].values())

print(f"Assigned-node L2-to-L3 change:       {actual_l3-actual_l2:+.9f} kip")
print(f"Midpoint-interpolated L2-to-L3 change:{interp_l3-interp_l2:+.9f} kip")
print(f"Change in attachment correction:    {(actual_l3-interp_l3)-(actual_l2-interp_l2):+.9f} kip")

print("\nIMPORTANT:")
print("- Midpoint interpolation is a diagnostic, not an alternate EOR spring model.")
print("- Actual EOR spring reactions remain based on nearest-node displacements.")
print("- This test estimates sensitivity to the discrete spring attachment location.")
print("- No original input, mesh, mapping, or solver output was modified.")
print("\nAUDIT COMPLETE")