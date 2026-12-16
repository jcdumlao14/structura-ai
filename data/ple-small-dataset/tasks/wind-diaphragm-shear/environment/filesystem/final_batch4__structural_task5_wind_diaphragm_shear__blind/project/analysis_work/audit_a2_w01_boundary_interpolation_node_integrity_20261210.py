from pathlib import Path
import csv
import math
from collections import defaultdict

task = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")
mesh = task / "project" / "mesh"
analysis = task / "project" / "analysis_work"
source = Path(r"C:\Users\kambar\Documents\structura-ai-workspace\structura-ai")

levels = {
    "L1": (
        mesh / "supports" / "A2_L1_pier_springs.csv",
        mesh / "A2_L1_nodes.csv",
        analysis / "A2_L1_D22_ASD_06W_CONVERGENCE_20261210",
    ),
    "L2": (
        mesh / "supports" / "A2_L2_pier_springs.csv",
        mesh / "A2_L2_nodes.csv",
        analysis / "A2_L2_D22_ASD_06W_20261210",
    ),
    "L3": (
        mesh / "supports" / "A2_L3_pier_springs.csv",
        mesh / "A2_L3_nodes.csv",
        analysis / "A2_L3_D22_ASD_06W_CONVERGENCE_20261210",
    ),
}

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

inventory = {
    r["pier_id"]: r
    for r in read_csv(source / "pier_inventory.csv")
    if r["line"].upper() == "W"
}

print("=" * 125)
print("W01 W-BOUNDARY NODE AND INTERPOLATION INTEGRITY CHECK")
print("READ ONLY")
print("=" * 125)

for level, (mapping_path, node_path, output) in levels.items():
    print(f"\n{'='*125}\n{level}\n{'='*125}")

    mapping = {
        r["pier_id"]: r
        for r in read_csv(mapping_path)
        if r["line"].upper() == "W"
    }

    node_rows = read_csv(node_path)
    disp_rows = read_csv(output / "W01_nodal_displacements.csv")

    nodes = {}
    duplicate_ids = []
    for r in node_rows:
        nid = str(r.get("node_id", r.get("id", "")))
        if nid in nodes:
            duplicate_ids.append(nid)
        nodes[nid] = r

    disps = {}
    for r in disp_rows:
        disps[str(r["node_id"])] = r

    # Check whether coordinates are unique on the x=0 boundary.
    boundary_by_y = defaultdict(list)
    boundary = []

    for nid, n in nodes.items():
        x = float(n.get("x_ft", n.get("x", "nan")))
        y = float(n.get("y_ft", n.get("y", "nan")))
        if abs(x) < 1e-8:
            if nid in disps:
                u = float(disps[nid]["Ux_in"])
                boundary.append((y, nid, u))
                boundary_by_y[round(y, 8)].append((nid, u))

    boundary.sort(key=lambda z: (z[0], z[1]))

    print(f"Node rows: {len(node_rows)}")
    print(f"Unique node IDs: {len(nodes)}")
    print(f"Duplicate node IDs: {len(duplicate_ids)}")
    print(f"Displacement rows: {len(disp_rows)}")
    print(f"X=0 boundary nodes with displacements: {len(boundary)}")
    print(f"Unique X=0 boundary Y coordinates: {len(boundary_by_y)}")
    print(f"Boundary coordinates with multiple nodes: {sum(1 for v in boundary_by_y.values() if len(v)>1)}")

    # Check each physical W pier.
    print("\nPIER NODE AND INTERPOLATION DETAILS")
    print(
        f"{'Pier':<12} {'Ymid':>7} {'Assigned':>9} {'MapY':>7} "
        f"{'MapU':>12} {'LowerID':>9} {'LowerY':>7} {'LowerU':>12} "
        f"{'UpperID':>9} {'UpperY':>7} {'UpperU':>12} {'InterpU':>12}"
    )

    for pid in sorted(mapping):
        m = mapping[pid]
        inv = inventory[pid]
        ymid = float(inv["mid_y_ft"])
        assigned = str(m["node_id"])

        if assigned not in nodes or assigned not in disps:
            print(f"{pid}: assigned node {assigned} missing from node or displacement data")
            continue

        nr = nodes[assigned]
        map_x = float(nr.get("x_ft", nr.get("x", "nan")))
        map_y = float(nr.get("y_ft", nr.get("y", "nan")))
        map_u = float(disps[assigned]["Ux_in"])

        lower = None
        upper = None

        for item in boundary:
            if item[0] <= ymid + 1e-10:
                lower = item
            if item[0] >= ymid - 1e-10:
                upper = item
                break

        if lower is None or upper is None:
            print(f"{pid}: midpoint outside boundary range")
            continue

        if abs(upper[0] - lower[0]) < 1e-10:
            interp_u = lower[2]
        else:
            ratio = (ymid-lower[0])/(upper[0]-lower[0])
            interp_u = lower[2] + ratio*(upper[2]-lower[2])

        print(
            f"{pid:<12} {ymid:>7.2f} {assigned:>9} {map_y:>7.2f} "
            f"{map_u:>12.7f} {lower[1]:>9} {lower[0]:>7.2f} "
            f"{lower[2]:>12.7f} {upper[1]:>9} {upper[0]:>7.2f} "
            f"{upper[2]:>12.7f} {interp_u:>12.7f}"
        )

    print("\nBOUNDARY DISPLACEMENT PROFILE")
    print(f"{'Y ft':>9} {'Node ID':>12} {'Ux in':>15}")
    for y, nid, u in boundary:
        print(f"{y:>9.2f} {nid:>12} {u:>15.8f}")

    print("\nMAPPING COORDINATE CHECK")
    coord_errors = 0
    axis_errors = 0

    for pid, m in mapping.items():
        nid = str(m["node_id"])
        n = nodes[nid]
        x = float(n.get("x_ft", n.get("x", "nan")))
        y = float(n.get("y_ft", n.get("y", "nan")))
        mx = float(m["node_x_ft"])
        my = float(m["node_y_ft"])

        if abs(x-mx)>1e-8 or abs(y-my)>1e-8:
            coord_errors += 1

        if abs(x)>1e-8:
            axis_errors += 1

    print(f"Mapping-to-node coordinate mismatches: {coord_errors}")
    print(f"W-line assigned nodes not on x=0 boundary: {axis_errors}")

print("\nAUDIT COMPLETE — NO FILES MODIFIED")