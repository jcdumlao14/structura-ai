from pathlib import Path
import csv
import math

task = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")
mesh = task / "project" / "mesh"

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames or [], list(reader)

def norm(s):
    return str(s or "").strip().lower()

print("=" * 110)
print("PIER SPRING NODE INTEGRITY AUDIT — READ ONLY")
print("=" * 110)

for level in ("L1", "L2", "L3"):
    print("\n" + "=" * 100)
    print(level)
    print("=" * 100)

    spring_path = mesh / "supports" / f"A2_{level}_pier_springs.csv"
    if not spring_path.exists():
        print("MISSING SPRING FILE:", spring_path)
        continue

    sf, springs = read_csv(spring_path)
    required = {"node_id", "node_x_ft", "node_y_ft", "spring_axis", "k_kip_per_in", "pier_id"}
    if not required.issubset(set(sf)):
        print("UNEXPECTED SPRING SCHEMA:", sf)
        continue

    # Discover a mesh node file by its header and node-coordinate fields.
    candidates = []
    for p in mesh.rglob("*.csv"):
        if p == spring_path:
            continue
        try:
            with p.open("r", newline="", encoding="utf-8-sig") as f:
                header = next(csv.reader(f), [])
            h = {norm(x) for x in header}
            has_id = any(x in h for x in ("node_id", "id"))
            has_x = any(x in h for x in ("x_ft", "x", "x_coord_ft"))
            has_y = any(x in h for x in ("y_ft", "y", "y_coord_ft"))
            if has_id and has_x and has_y:
                candidates.append(p)
        except Exception:
            pass

    print("NODE FILE CANDIDATES:")
    for p in candidates[:20]:
        print(" ", p.relative_to(task))
    if not candidates:
        print("NO NODE FILE WITH RECOGNIZED ID/X/Y HEADER FOUND")
        continue

    # Prefer a file whose name includes the mesh level and node.
    preferred = [
        p for p in candidates
        if level.lower() in p.name.lower() and "node" in p.name.lower()
    ]
    if not preferred:
        preferred = [p for p in candidates if "node" in p.name.lower()]
    if not preferred:
        print("CANNOT SELECT NODE FILE UNAMBIGUOUSLY; no comparisons performed.")
        continue

    node_path = preferred[0]
    nf, nodes = read_csv(node_path)
    print("SELECTED NODE FILE:", node_path.relative_to(task))
    print("NODE ROWS:", len(nodes), "COLUMNS:", nf)

    id_col = next((c for c in nf if norm(c) in ("node_id", "id")), None)
    x_col = next((c for c in nf if norm(c) in ("x_ft", "x", "x_coord_ft")), None)
    y_col = next((c for c in nf if norm(c) in ("y_ft", "y", "y_coord_ft")), None)

    node_map = {}
    duplicate_ids = []
    for row in nodes:
        key = str(row.get(id_col, "")).strip()
        if key in node_map:
            duplicate_ids.append(key)
        node_map[key] = row

    missing = []
    coord_mismatch = []
    axis_counts = {}
    k_values = set()
    pier_ids = set()

    for s in springs:
        nid = str(s["node_id"]).strip()
        axis = str(s["spring_axis"]).strip().upper()
        axis_counts[axis] = axis_counts.get(axis, 0) + 1
        k_values.add(str(s["k_kip_per_in"]).strip())
        pier_ids.add(str(s["pier_id"]).strip())

        n = node_map.get(nid)
        if n is None:
            missing.append((s["pier_id"], nid))
            continue

        try:
            sx, sy = float(s["node_x_ft"]), float(s["node_y_ft"])
            nx, ny = float(n[x_col]), float(n[y_col])
        except Exception:
            coord_mismatch.append((s["pier_id"], nid, "NONNUMERIC"))
            continue

        if abs(sx - nx) > 1e-8 or abs(sy - ny) > 1e-8:
            coord_mismatch.append((s["pier_id"], nid, (sx, sy), (nx, ny)))

    print("SPRING ROWS:", len(springs))
    print("UNIQUE PIER IDS:", len(pier_ids))
    print("AXIS COUNTS:", axis_counts)
    print("STIFFNESS VALUES:", sorted(k_values, key=float))
    print("DUPLICATE NODE IDS IN NODE FILE:", len(duplicate_ids))
    print("SPRINGS WITH MISSING NODE IDS:", len(missing))
    print("SPRING/NODE COORDINATE MISMATCHES:", len(coord_mismatch))

    for item in missing[:15]:
        print(" MISSING:", item)
    for item in coord_mismatch[:15]:
        print(" MISMATCH:", item)

    # Check whether multiple pier springs share the same node and axis.
    groups = {}
    for s in springs:
        key = (str(s["node_id"]).strip(), str(s["spring_axis"]).strip().upper())
        groups.setdefault(key, []).append(s)

    shared = [(key, vals) for key, vals in groups.items() if len(vals) > 1]
    print("SHARED NODE+AXIS GROUPS:", len(shared))
    for key, vals in shared[:20]:
        total = sum(float(v["k_kip_per_in"]) for v in vals)
        print(" SHARED:", key, "piers=", [v["pier_id"] for v in vals],
              "sum_k=", f"{total:.8f}")

print("\nAUDIT COMPLETE — NO FILES MODIFIED")