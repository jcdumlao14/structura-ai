from pathlib import Path
from collections import Counter, defaultdict
import csv
import math

MESH = Path(
    r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\mesh"
)

EXPECTED_AREA_SF = 39600.0
TOL = 1e-7

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def num(row, key):
    return float(row[key])

def signed_area(points):
    total = 0.0
    for i in range(len(points)):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % len(points)]
        total += x1 * y2 - x2 * y1
    return total / 2.0

def canonical_cell(points):
    # Canonicalize all rotations and both directions.
    pts = tuple((round(x, 7), round(y, 7)) for x, y in points)
    variants = []
    for seq in (pts, tuple(reversed(pts))):
        for i in range(len(seq)):
            variants.append(seq[i:] + seq[:i])
    return min(variants)

print("=" * 112)
print("A2 THREE-LEVEL MESH INTEGRITY AUDIT — READ ONLY")
print("=" * 112)

overall = []

for level in ("L1", "L2", "L3"):
    print("\n" + "=" * 100)
    print(f"{level} MESH")
    print("=" * 100)

    nodes_path = MESH / f"A2_{level}_nodes.csv"
    elements_path = MESH / f"A2_{level}_elements.csv"
    conn_path = MESH / f"A2_{level}_q4_connectivity.csv"
    props_path = MESH / f"A2_{level}_element_properties.csv"
    bars_path = MESH / "bars" / f"A2_{level}_bar_elements.csv"

    for p in (nodes_path, elements_path, conn_path, props_path, bars_path):
        if not p.exists():
            raise FileNotFoundError(p)

    nodes_rows = read_csv(nodes_path)
    elem_rows = read_csv(elements_path)
    conn_rows = read_csv(conn_path)
    prop_rows = read_csv(props_path)
    bar_rows = read_csv(bars_path)

    nodes = {}
    duplicate_node_ids = []
    for r in nodes_rows:
        nid = int(r["node_id"])
        if nid in nodes:
            duplicate_node_ids.append(nid)
        nodes[nid] = (num(r, "x_ft"), num(r, "y_ft"))

    print(f"Nodes: {len(nodes_rows)} | unique IDs: {len(nodes)} | duplicate IDs: {len(duplicate_node_ids)}")
    print(f"Elements geometry rows: {len(elem_rows)}")
    print(f"Q4 connectivity rows: {len(conn_rows)}")
    print(f"Element property rows: {len(prop_rows)}")
    print(f"Bars: {len(bar_rows)}")

    # Index records by element ID.
    elem_by_id = {int(r["element_id"]): r for r in elem_rows}
    conn_by_id = {int(r["element_id"]): r for r in conn_rows}
    prop_by_id = {int(r["element_id"]): r for r in prop_rows}

    print("\n--- Element record consistency ---")
    print("Element IDs match geometry/connectivity:",
          set(elem_by_id) == set(conn_by_id))
    print("Element IDs match geometry/properties:",
          set(elem_by_id) == set(prop_by_id))

    missing_node_refs = []
    coordinate_mismatches = []
    bad_orientation = []
    bad_area = []
    duplicate_cells = []
    connectivity_geometry_errors = []
    zone_area = defaultdict(float)
    element_area_sum = 0.0
    min_edge = float("inf")
    max_edge = 0.0
    min_area = float("inf")
    max_area = 0.0

    for eid, cr in conn_by_id.items():
        er = elem_by_id.get(eid)
        pr = prop_by_id.get(eid)

        try:
            ids = [int(cr[f"n{i}"]) for i in range(1, 5)]
        except Exception as e:
            connectivity_geometry_errors.append((eid, f"bad connectivity fields: {e}"))
            continue

        missing = [nid for nid in ids if nid not in nodes]
        if missing:
            missing_node_refs.append((eid, missing))
            continue

        pts = [nodes[nid] for nid in ids]
        area_signed = signed_area(pts)
        area = abs(area_signed)

        if area_signed <= 0:
            bad_orientation.append((eid, area_signed))

        if len(set(ids)) != 4:
            connectivity_geometry_errors.append((eid, "repeated node ID"))

        # Compare the connectivity coordinates against the element geometry CSV.
        expected_pts = [
            (num(er, f"n{i}_x_ft"), num(er, f"n{i}_y_ft"))
            for i in range(1, 5)
        ]

        for i, (actual, expected) in enumerate(zip(pts, expected_pts), start=1):
            if abs(actual[0] - expected[0]) > TOL or abs(actual[1] - expected[1]) > TOL:
                coordinate_mismatches.append(
                    (eid, i, actual, expected)
                )

        # Compare property area against geometry-derived area.
        if pr is not None:
            property_area = num(pr, "area_sf")
            if abs(property_area - area) > TOL:
                bad_area.append((eid, area, property_area))

            zone = pr["zone"]
            zone_area[zone] += area

        element_area_sum += area
        min_area = min(min_area, area)
        max_area = max(max_area, area)

        edges = []
        for i in range(4):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % 4]
            length = math.hypot(x2 - x1, y2 - y1)
            edges.append(length)
            min_edge = min(min_edge, length)
            max_edge = max(max_edge, length)

        if max(edges) - min(edges) > TOL:
            connectivity_geometry_errors.append(
                (eid, f"non-square edge lengths {edges}")
            )

        cell_key = canonical_cell(pts)
        duplicate_cells.append(cell_key)

    cell_counts = Counter(duplicate_cells)
    duplicate_geometry_count = sum(1 for _, count in cell_counts.items() if count > 1)

    print(f"Missing node references: {len(missing_node_refs)}")
    print(f"Node-coordinate mismatches: {len(coordinate_mismatches)}")
    print(f"Non-positive element orientations: {len(bad_orientation)}")
    print(f"Element/property area mismatches: {len(bad_area)}")
    print(f"Duplicate geometric cells: {duplicate_geometry_count}")
    print(f"Other connectivity/geometry errors: {len(connectivity_geometry_errors)}")
    print(f"Total geometry-derived Q4 area: {element_area_sum:.6f} sf")
    print(f"Expected roof area: {EXPECTED_AREA_SF:.6f} sf")
    print(f"Area difference: {element_area_sum - EXPECTED_AREA_SF:+.9f} sf")
    print(f"Element area range: {min_area:.6f} to {max_area:.6f} sf")
    print(f"Element edge range: {min_edge:.6f} to {max_edge:.6f} ft")

    print("\nZone area totals:")
    for zone in sorted(zone_area):
        print(f"  {zone}: {zone_area[zone]:.6f} sf")

    # Check properties/connectivity center coordinates and material values.
    property_mismatches = []
    for eid, pr in prop_by_id.items():
        cr = conn_by_id.get(eid)
        if cr is None:
            continue
        for field in ("zone", "center_x_ft", "center_y_ft", "area_sf",
                      "EAx_kip_per_ft", "EAy_kip_per_ft"):
            if field == "zone":
                if pr[field] != cr[field]:
                    property_mismatches.append((eid, field, pr[field], cr[field]))
            else:
                if abs(num(pr, field) - num(cr, field)) > TOL:
                    property_mismatches.append((eid, field, pr[field], cr[field]))

    print(f"Property/connectivity field mismatches: {len(property_mismatches)}")

    # Validate bars against node table.
    print("\n--- Bar connectivity and geometry ---")
    missing_bar_nodes = []
    bar_endpoint_mismatches = []
    bad_bar_lengths = []
    duplicate_bar_ids = []
    seen_bar_ids = set()
    bar_type_counts = Counter()
    bar_line_counts = Counter()

    for br in bar_rows:
        bid = br["bar_id"]
        if bid in seen_bar_ids:
            duplicate_bar_ids.append(bid)
        seen_bar_ids.add(bid)

        bar_type_counts[br["bar_type"]] += 1
        bar_line_counts[(br["line_id"], br["bar_type"])] += 1

        ni = int(br["node_i"])
        nj = int(br["node_j"])

        if ni not in nodes or nj not in nodes:
            missing_bar_nodes.append((bid, ni, nj))
            continue

        actual_i = nodes[ni]
        actual_j = nodes[nj]
        expected_i = (num(br, "xi_ft"), num(br, "yi_ft"))
        expected_j = (num(br, "xj_ft"), num(br, "yj_ft"))

        if (abs(actual_i[0] - expected_i[0]) > TOL or
            abs(actual_i[1] - expected_i[1]) > TOL):
            bar_endpoint_mismatches.append((bid, "i", actual_i, expected_i))

        if (abs(actual_j[0] - expected_j[0]) > TOL or
            abs(actual_j[1] - expected_j[1]) > TOL):
            bar_endpoint_mismatches.append((bid, "j", actual_j, expected_j))

        actual_length = math.dist(actual_i, actual_j)
        listed_length = num(br, "length_ft")
        if abs(actual_length - listed_length) > TOL:
            bad_bar_lengths.append((bid, actual_length, listed_length))

    print(f"Missing bar endpoint nodes: {len(missing_bar_nodes)}")
    print(f"Bar endpoint coordinate mismatches: {len(bar_endpoint_mismatches)}")
    print(f"Bar length mismatches: {len(bad_bar_lengths)}")
    print(f"Duplicate bar IDs: {len(duplicate_bar_ids)}")

    print("Bar type counts:")
    for k, v in sorted(bar_type_counts.items()):
        print(f"  {k}: {v}")

    print("Bar line counts:")
    for (line, typ), count in sorted(bar_line_counts.items()):
        print(f"  {line} / {typ}: {count}")

    # Display a few examples only if a category fails.
    for label, records in (
        ("Missing node references", missing_node_refs),
        ("Coordinate mismatches", coordinate_mismatches),
        ("Bad orientations", bad_orientation),
        ("Bad areas", bad_area),
        ("Connectivity/geometry errors", connectivity_geometry_errors),
        ("Property mismatches", property_mismatches),
        ("Missing bar nodes", missing_bar_nodes),
        ("Bar endpoint mismatches", bar_endpoint_mismatches),
        ("Bar length mismatches", bad_bar_lengths),
    ):
        if records:
            print(f"\nExamples — {label}:")
            for item in records[:8]:
                print(" ", item)

    level_pass = (
        not duplicate_node_ids
        and not missing_node_refs
        and not coordinate_mismatches
        and not bad_orientation
        and not bad_area
        and duplicate_geometry_count == 0
        and not connectivity_geometry_errors
        and not property_mismatches
        and abs(element_area_sum - EXPECTED_AREA_SF) <= 1e-5
        and not missing_bar_nodes
        and not bar_endpoint_mismatches
        and not bad_bar_lengths
        and not duplicate_bar_ids
    )

    overall.append((level, level_pass))
    print("\nLEVEL RESULT:", "PASS" if level_pass else "REVIEW REQUIRED")

print("\n" + "=" * 112)
print("OVERALL RESULT")
print("=" * 112)
for level, passed in overall:
    print(f"{level}: {'PASS' if passed else 'REVIEW REQUIRED'}")

print("\nREAD-ONLY AUDIT COMPLETE — NO PROJECT FILES MODIFIED")