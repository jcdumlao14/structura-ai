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

def find_nodes_file(level):
    candidates = [
        mesh / f"A2_{level}_nodes.csv",
        mesh / level / f"A2_{level}_nodes.csv",
        mesh / "nodes" / f"A2_{level}_nodes.csv",
    ]
    for p in candidates:
        if p.exists():
            return p

    matches = list(mesh.rglob(f"*{level}*nodes*.csv"))
    if len(matches) == 1:
        return matches[0]
    raise FileNotFoundError(
        f"Could not uniquely locate {level} node coordinate CSV. "
        f"Candidates: {[str(p) for p in matches]}"
    )

inventory = {
    r["pier_id"]: r
    for r in read_csv(source / "pier_inventory.csv")
    if r["line"].upper() == "W"
}

level_fields = {}

print("=" * 130)
print("W01 COMMON PHYSICAL-LOCATION DISPLACEMENT COMPARISON")
print("READ ONLY — SAME PHYSICAL PIER MIDPOINTS COMPARED AT ALL THREE MESH LEVELS")
print("=" * 130)

for level, spec in levels.items():
    mapping_rows = [
        r for r in read_csv(spec["mapping"])
        if r["line"].upper() == "W"
    ]
    mapping = {r["pier_id"]: r for r in mapping_rows}

    output = spec["output"]
    disp_rows = read_csv(output / "W01_nodal_displacements.csv")
    disp = {r["node_id"]: r for r in disp_rows}

    node_path = find_nodes_file(level)
    node_rows = read_csv(node_path)

    boundary = []
    for n in node_rows:
        x = float(n.get("x_ft", n.get("x", "nan")))
        y = float(n.get("y_ft", n.get("y", "nan")))
        nid = str(n.get("node_id", n.get("id", "")))

        if abs(x) < 1e-8 and nid in disp:
            boundary.append((y, nid, float(disp[nid]["Ux_in"])))

    boundary.sort(key=lambda z: z[0])

    if len(boundary) < 2:
        raise RuntimeError(f"{level}: fewer than two W-boundary nodes")

    values = {}

    for pid, inv in inventory.items():
        ymid = float(inv["mid_y_ft"])
        m = mapping[pid]
        assigned_node = m["node_id"]

        if assigned_node not in disp:
            raise RuntimeError(f"{level} {pid}: assigned node missing")

        assigned_u = float(disp[assigned_node]["Ux_in"])

        lower = None
        upper = None

        for item in boundary:
            if item[0] <= ymid + 1e-10:
                lower = item
            if item[0] >= ymid - 1e-10:
                upper = item
                break

        if lower is None or upper is None:
            raise RuntimeError(f"{level} {pid}: midpoint outside boundary range")

        if abs(upper[0] - lower[0]) < 1e-10:
            midpoint_u = lower[2]
        else:
            ratio = (ymid - lower[0]) / (upper[0] - lower[0])
            midpoint_u = lower[2] + ratio * (upper[2] - lower[2])

        values[pid] = {
            "midpoint_u": midpoint_u,
            "assigned_u": assigned_u,
            "assigned_node": assigned_node,
            "assigned_y": float(m["node_y_ft"]),
            "midpoint_y": ymid,
            "lower_y": lower[0],
            "upper_y": upper[0],
            "interval_ft": upper[0] - lower[0],
        }

    level_fields[level] = values

    print(f"\n{level}:")
    print(f"  Node coordinate file: {node_path}")
    print(f"  W-boundary nodes used: {len(boundary)}")
    print(f"  Minimum boundary interval: {min(boundary[i+1][0]-boundary[i][0] for i in range(len(boundary)-1)):.3f} ft")
    print(f"  Maximum boundary interval: {max(boundary[i+1][0]-boundary[i][0] for i in range(len(boundary)-1)):.3f} ft")

print("\n" + "=" * 130)
print("SAME PHYSICAL MIDPOINT — INTERPOLATED Ux")
print("=" * 130)
print(
    f"{'Pier':<12} {'Y mid':>8} {'L1 Ux':>13} {'L2 Ux':>13} {'L3 Ux':>13} "
    f"{'L2-L1':>12} {'L3-L2':>12} {'L2 interval':>12} {'L3 interval':>12}"
)

midpoint_deltas_12 = []
midpoint_deltas_23 = []

for pid in sorted(inventory):
    a = level_fields["L1"][pid]
    b = level_fields["L2"][pid]
    c = level_fields["L3"][pid]

    d12 = b["midpoint_u"] - a["midpoint_u"]
    d23 = c["midpoint_u"] - b["midpoint_u"]

    midpoint_deltas_12.append(d12)
    midpoint_deltas_23.append(d23)

    print(
        f"{pid:<12} {a['midpoint_y']:>8.2f} "
        f"{a['midpoint_u']:>13.8f} {b['midpoint_u']:>13.8f} "
        f"{c['midpoint_u']:>13.8f} {d12:>+12.8f} {d23:>+12.8f} "
        f"{b['interval_ft']:>12.3f} {c['interval_ft']:>12.3f}"
    )

print("\n" + "=" * 130)
print("NEAREST-NODE DISPLACEMENT — SAME PHYSICAL PIERS")
print("=" * 130)
print(
    f"{'Pier':<12} {'L1 Ux':>13} {'L2 Ux':>13} {'L3 Ux':>13} "
    f"{'L2-L1':>12} {'L3-L2':>12}"
)

for pid in sorted(inventory):
    a = level_fields["L1"][pid]
    b = level_fields["L2"][pid]
    c = level_fields["L3"][pid]

    print(
        f"{pid:<12} {a['assigned_u']:>13.8f} {b['assigned_u']:>13.8f} "
        f"{c['assigned_u']:>13.8f} "
        f"{b['assigned_u']-a['assigned_u']:>+12.8f} "
        f"{c['assigned_u']-b['assigned_u']:>+12.8f}"
    )

def stats(vals):
    maximum = max(abs(x) for x in vals)
    rms = math.sqrt(sum(x*x for x in vals) / len(vals))
    return maximum, rms

max12, rms12 = stats(midpoint_deltas_12)
max23, rms23 = stats(midpoint_deltas_23)

print("\n" + "=" * 130)
print("COMMON-LOCATION DISPLACEMENT CHANGE SUMMARY")
print("=" * 130)
print(f"L1-to-L2 max absolute midpoint displacement change: {max12:.8f} in")
print(f"L1-to-L2 RMS midpoint displacement change:         {rms12:.8f} in")
print(f"L2-to-L3 max absolute midpoint displacement change: {max23:.8f} in")
print(f"L2-to-L3 RMS midpoint displacement change:          {rms23:.8f} in")

print("\n" + "=" * 130)
print("INTERPRETATION GUARDRAILS")
print("=" * 130)
print("- Midpoint displacements are linearly interpolated along the x=0 boundary.")
print("- The same physical y-coordinate is used at every mesh level.")
print("- Nearest-node displacement remains the displacement used by the actual spring.")
print("- Interpolated midpoint displacement is not a replacement spring reaction.")
print("- This comparison diagnoses displacement-field convergence, not spring-model compliance.")
print("- No original input, mesh, mapping, or solver output was modified.")

print("\nAUDIT COMPLETE")