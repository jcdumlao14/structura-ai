import csv
import math
from pathlib import Path
from collections import defaultdict

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
source = Path(r"C:\Users\kambar\Documents\structura-ai-workspace\structura-ai")
inventory_path = source / "pier_inventory.csv"

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

inventory = read_csv(inventory_path)

print("=" * 112)
print("PIER PHYSICAL MIDPOINT → NEAREST MESH NODE AUDIT — READ ONLY")
print("=" * 112)
print("Inventory piers:", len(inventory))

overall = []

for level in ("L1", "L2", "L3"):
    print("\n" + "=" * 105)
    print(level)
    print("=" * 105)

    nodes_path = project / "mesh" / f"A2_{level}_nodes.csv"
    springs_path = project / "mesh" / "supports" / f"A2_{level}_pier_springs.csv"

    nodes_raw = read_csv(nodes_path)
    springs = read_csv(springs_path)

    nodes = []
    node_by_id = {}
    for r in nodes_raw:
        nid = str(r["node_id"])
        x = float(r["x_ft"])
        y = float(r["y_ft"])
        nodes.append((nid, x, y))
        node_by_id[nid] = (x, y)

    spring_by_pier = {r["pier_id"]: r for r in springs}
    missing_springs = []
    wrong_nearest = []
    coordinate_errors = []
    axis_errors = []
    ties = []
    distances = []

    shared = defaultdict(list)

    for p in inventory:
        pid = p["pier_id"]
        if pid not in spring_by_pier:
            missing_springs.append(pid)
            continue

        s = spring_by_pier[pid]
        mx = float(p["mid_x_ft"])
        my = float(p["mid_y_ft"])
        assigned_id = str(s["node_id"])

        # Euclidean distance to every node in this mesh.
        dlist = []
        for nid, x, y in nodes:
            d = math.hypot(x - mx, y - my)
            dlist.append((d, nid, x, y))

        min_d = min(v[0] for v in dlist)
        nearest = [v for v in dlist if abs(v[0] - min_d) <= 1e-9]

        if len(nearest) > 1:
            ties.append((pid, min_d, [(v[1], v[2], v[3]) for v in nearest]))

        if assigned_id not in node_by_id:
            coordinate_errors.append((pid, assigned_id, "assigned node absent"))
            continue

        ax, ay = node_by_id[assigned_id]
        assigned_d = math.hypot(ax - mx, ay - my)
        distances.append(assigned_d)

        stored_x = float(s["node_x_ft"])
        stored_y = float(s["node_y_ft"])
        if abs(stored_x - ax) > 1e-9 or abs(stored_y - ay) > 1e-9:
            coordinate_errors.append((pid, assigned_id, "spring coords differ from node table"))

        if abs(assigned_d - min_d) > 1e-8:
            wrong_nearest.append({
                "pier": pid,
                "midpoint": (mx, my),
                "assigned": (assigned_id, ax, ay, assigned_d),
                "nearest": [(v[1], v[2], v[3], v[0]) for v in nearest],
            })

        line = p["line"]
        expected_axis = "X" if line in ("W", "E", "E2") else "Y"
        actual_axis = s["spring_axis"]
        if actual_axis != expected_axis:
            axis_errors.append((pid, line, expected_axis, actual_axis))

        shared[(assigned_id, actual_axis)].append({
            "pier": pid,
            "midpoint": (mx, my),
            "distance": assigned_d,
            "k": float(s["k_kip_per_in"]),
        })

    shared_groups = [(key, vals) for key, vals in shared.items() if len(vals) > 1]

    print("NODE ROWS:", len(nodes))
    print("SPRING ROWS:", len(springs))
    print("MISSING PIER SPRINGS:", len(missing_springs))
    print("ASSIGNED NODE NOT ACTUAL NEAREST:", len(wrong_nearest))
    print("SPRING/NODE COORDINATE ERRORS:", len(coordinate_errors))
    print("SPRING AXIS ERRORS:", len(axis_errors))
    print("PIERS WITH TIED NEAREST NODES:", len(ties))
    print("SHARED NODE+AXIS GROUPS:", len(shared_groups))
    print("MAX ASSIGNED MIDPOINT DISTANCE FT:", f"{max(distances):.6f}" if distances else "N/A")
    print("MEAN ASSIGNED MIDPOINT DISTANCE FT:", f"{sum(distances)/len(distances):.6f}" if distances else "N/A")

    if missing_springs:
        print("\nMISSING:", missing_springs)

    if wrong_nearest:
        print("\nNON-NEAREST ASSIGNMENTS:")
        for v in wrong_nearest:
            print(v)

    if coordinate_errors:
        print("\nCOORDINATE ERRORS:")
        for v in coordinate_errors:
            print(v)

    if axis_errors:
        print("\nAXIS ERRORS:")
        for v in axis_errors:
            print(v)

    if ties:
        print("\nTIED NEAREST NODE CASES:")
        for v in ties:
            print(v)

    print("\nSHARED NODE GROUPS:")
    for (nid, axis), vals in shared_groups:
        sum_k = sum(v["k"] for v in vals)
        print(f"node={nid} axis={axis} sum_k={sum_k:.6f}")
        for v in vals:
            print(
                f"  {v['pier']:12s} midpoint={v['midpoint']} "
                f"distance={v['distance']:.3f}ft k={v['k']:.3f}"
            )

    if level == "L1" or level == "L2" or level == "L3":
        print("\nWEST-LINE PIER ATTACHMENTS:")
        for p in inventory:
            if p["line"] != "W":
                continue
            s = spring_by_pier.get(p["pier_id"])
            if not s:
                continue
            mx, my = float(p["mid_x_ft"]), float(p["mid_y_ft"])
            nx, ny = node_by_id[str(s["node_id"])]
            d = math.hypot(nx - mx, ny - my)
            print(
                f"{p['pier_id']:10s} midpoint_y={my:6.2f} "
                f"node=({nx:7.2f},{ny:7.2f}) "
                f"distance={d:5.2f}ft axis={s['spring_axis']} "
                f"k={float(s['k_kip_per_in']):8.3f}"
            )

    overall.append({
        "level": level,
        "missing": len(missing_springs),
        "wrong_nearest": len(wrong_nearest),
        "coord_errors": len(coordinate_errors),
        "axis_errors": len(axis_errors),
        "shared_groups": len(shared_groups),
    })

print("\n" + "=" * 112)
print("OVERALL SUMMARY")
print("=" * 112)
for r in overall:
    print(r)

print("\nAUDIT COMPLETE — NO FILES MODIFIED")