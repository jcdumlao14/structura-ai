import csv
import json
import math
import os
import sys
from pathlib import Path
from collections import defaultdict

PROJECT = Path(os.environ["PLE_PROJECT_ROOT"])
WORK = Path(os.environ["PLE_ANALYSIS_WORK"])
RESULTS = WORK / "preflight_results"
RESULTS.mkdir(parents=True, exist_ok=True)

errors = []
warnings = []
report = {
    "project_root": str(PROJECT),
    "mesh_levels": {},
    "load_cases": {},
    "deck_candidates": {},
    "checks": {},
}

def read_csv(path):
    if not path.exists():
        errors.append(f"MISSING FILE: {path}")
        return []
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def num(row, key):
    return float(row[key])

def check_close(a, b, tol=1e-5):
    return abs(a - b) <= tol

def audit_mesh(level):
    mesh = PROJECT / "mesh"
    nodes_file = mesh / f"A2_{level}_nodes.csv"
    q4_file = mesh / f"A2_{level}_q4_connectivity.csv"
    prop_file = mesh / f"A2_{level}_element_properties.csv"
    elem_file = mesh / f"A2_{level}_elements.csv"
    bar_file = mesh / "bars" / f"A2_{level}_bar_elements.csv"
    spring_file = mesh / "supports" / f"A2_{level}_combined_springs.csv"
    pier_file = mesh / "supports" / f"A2_{level}_pier_springs.csv"

    nodes = read_csv(nodes_file)
    q4 = read_csv(q4_file)
    props = read_csv(prop_file)
    elements = read_csv(elem_file)
    bars = read_csv(bar_file)
    springs = read_csv(spring_file)
    piers = read_csv(pier_file)

    node_map = {}
    for r in nodes:
        nid = int(r["node_id"])
        if nid in node_map:
            errors.append(f"{level}: duplicate node_id {nid}")
        node_map[nid] = (float(r["x_ft"]), float(r["y_ft"]))

    q4_bad = []
    for r in q4:
        ids = [int(r[f"n{i}"]) for i in range(1, 5)]
        missing = [n for n in ids if n not in node_map]
        if missing:
            q4_bad.append((int(r["element_id"]), missing))
        area = float(r["area_sf"])
        if area <= 0:
            errors.append(f"{level}: non-positive Q4 area at element {r['element_id']}")

    if q4_bad:
        errors.append(f"{level}: Q4 connectivity has missing node references; sample={q4_bad[:5]}")

    if len(q4) != len(props) or len(q4) != len(elements):
        errors.append(
            f"{level}: Q4/property/element row counts differ "
            f"({len(q4)}/{len(props)}/{len(elements)})"
        )

    prop_by_id = {int(r["element_id"]): r for r in props}
    q4_by_id = {int(r["element_id"]): r for r in q4}
    prop_mismatch = []
    for eid, qr in q4_by_id.items():
        pr = prop_by_id.get(eid)
        if pr is None:
            prop_mismatch.append(eid)
            continue
        for key in ("zone",):
            if qr[key] != pr[key]:
                prop_mismatch.append(eid)
                break
    if prop_mismatch:
        errors.append(f"{level}: Q4/property mismatch; sample={prop_mismatch[:10]}")

    bar_bad = []
    bar_placeholders = 0
    bar_types = defaultdict(int)
    bar_lines = defaultdict(int)
    for r in bars:
        ni, nj = int(r["node_i"]), int(r["node_j"])
        if ni not in node_map or nj not in node_map:
            bar_bad.append(r["bar_id"])
            continue
        bar_types[r["bar_type"]] += 1
        bar_lines[r["line_id"]] += 1
        if r["area_in2"] == "SECTION_TO_BE_DESIGNED":
            bar_placeholders += 1
        else:
            try:
                if float(r["area_in2"]) <= 0:
                    errors.append(f"{level}: non-positive bar area {r['bar_id']}")
            except ValueError:
                errors.append(f"{level}: invalid bar area {r['bar_id']}={r['area_in2']}")

        xi, yi = float(r["xi_ft"]), float(r["yi_ft"])
        xj, yj = float(r["xj_ft"]), float(r["yj_ft"])
        if ni in node_map and not (
            check_close(xi, node_map[ni][0]) and check_close(yi, node_map[ni][1])
        ):
            errors.append(f"{level}: bar start coordinate/node mismatch {r['bar_id']}")
        if nj in node_map and not (
            check_close(xj, node_map[nj][0]) and check_close(yj, node_map[nj][1])
        ):
            errors.append(f"{level}: bar end coordinate/node mismatch {r['bar_id']}")

    if bar_bad:
        errors.append(f"{level}: bar elements reference missing nodes; sample={bar_bad[:10]}")

    spring_map = defaultdict(float)
    for r in piers:
        nid = int(r["node_id"])
        if nid not in node_map:
            errors.append(f"{level}: pier spring references missing node {nid}")
        key = (nid, r["spring_axis"])
        spring_map[key] += float(r["k_kip_per_in"])

    combined_map = {}
    for r in springs:
        key = (int(r["node_id"]), r["spring_axis"])
        combined_map[key] = float(r["combined_k_kip_per_in"])
        if key[0] not in node_map:
            errors.append(f"{level}: combined spring references missing node {key[0]}")

    spring_mismatch = []
    for key in set(spring_map) | set(combined_map):
        a = spring_map.get(key, 0.0)
        b = combined_map.get(key, 0.0)
        if not check_close(a, b, 1e-4):
            spring_mismatch.append((key, a, b))
    if spring_mismatch:
        errors.append(f"{level}: combined spring sums differ from pier springs; sample={spring_mismatch[:5]}")

    report["mesh_levels"][level] = {
        "nodes": len(nodes),
        "q4_elements": len(q4),
        "element_properties": len(props),
        "coordinate_elements": len(elements),
        "bars": len(bars),
        "bar_placeholders": bar_placeholders,
        "bar_types": dict(bar_types),
        "bar_lines": dict(bar_lines),
        "individual_pier_springs": len(piers),
        "combined_springs": len(springs),
        "q4_missing_node_references": len(q4_bad),
        "bar_missing_node_references": len(bar_bad),
        "spring_sum_mismatches": len(spring_mismatch),
        "zones": dict(sorted({
            r["zone"]: sum(1 for x in q4 if x["zone"] == r["zone"])
            for r in q4
        }.items())),
    }
    return node_map

def audit_loads(level, node_map):
    load_dir = PROJECT / "mesh" / "loads"
    cases = {}
    for scenario in [f"W{i:02d}" for i in range(1, 13)]:
        path = load_dir / f"A2_{level}_{scenario}_nodal_loads.csv"
        rows = read_csv(path)
        if not rows:
            continue
        seen = set()
        fx = fy = mz = 0.0
        bad = []
        coordinate_bad = []
        for r in rows:
            nid = int(r["node_id"])
            if nid in seen:
                errors.append(f"{level}/{scenario}: duplicate load node {nid}")
            seen.add(nid)
            if nid not in node_map:
                bad.append(nid)
                continue
            x, y = node_map[nid]
            if not (
                check_close(x, float(r["x_ft"])) and
                check_close(y, float(r["y_ft"]))
            ):
                coordinate_bad.append(nid)
            fxi, fyi = float(r["Fx_kip"]), float(r["Fy_kip"])
            fx += fxi
            fy += fyi
            mz += x * fyi - y * fxi

        if bad:
            errors.append(f"{level}/{scenario}: load references missing nodes; sample={bad[:10]}")
        if coordinate_bad:
            errors.append(f"{level}/{scenario}: load/node coordinate mismatch; sample={coordinate_bad[:10]}")

        cases[scenario] = {
            "rows": len(rows),
            "unique_nodes": len(seen),
            "sum_Fx_kip": fx,
            "sum_Fy_kip": fy,
            "sum_Mz_kip_ft": mz,
            "missing_node_references": len(bad),
            "coordinate_mismatches": len(coordinate_bad),
        }

    report["load_cases"][level] = cases

for level in ("L1", "L2", "L3"):
    node_map = audit_mesh(level)
    audit_loads(level, node_map)

deck_file = PROJECT / "deck_zone_candidates.csv"
deck_rows = read_csv(deck_file)
if deck_rows:
    by_zone = defaultdict(list)
    for r in deck_rows:
        by_zone[r["zone"]].append(r)
    expected_zones = {
        "Z11", "Z12", "Z13", "Z21", "Z22", "Z23",
        "Z31", "Z32", "Z33", "Z41", "Z42", "Z43"
    }
    missing = sorted(expected_zones - set(by_zone))
    unexpected = sorted(set(by_zone) - expected_zones)
    counts = {z: len(v) for z, v in sorted(by_zone.items())}
    if missing:
        errors.append(f"Deck candidate file missing zones: {missing}")
    if unexpected:
        errors.append(f"Deck candidate file has unexpected zones: {unexpected}")
    for zone, rows in by_zone.items():
        codes = [r["deck_type"] for r in rows]
        if len(codes) != len(set(codes)):
            errors.append(f"Deck candidates duplicate products in {zone}")
    report["deck_candidates"] = {
        "rows": len(deck_rows),
        "zones": len(by_zone),
        "candidate_counts_by_zone": counts,
        "unique_products": sorted({r["deck_type"] for r in deck_rows}),
        "products_available": len({r["deck_type"] for r in deck_rows}),
        "selected_assignments": 0,
        "note": "Candidate alternatives only; no product selection is made by this preflight."
    }

report["checks"] = {
    "errors": errors,
    "warnings": warnings,
    "error_count": len(errors),
    "warning_count": len(warnings),
    "status": "PASS" if not errors else "FAIL",
}

json_path = RESULTS / "a2_input_preflight.json"
text_path = RESULTS / "a2_input_preflight.txt"
json_path.write_text(json.dumps(report, indent=2), encoding="utf-8")

lines = []
lines.append("=" * 88)
lines.append("BUILDING A2 STRUCTURAL INPUT PREFLIGHT")
lines.append("=" * 88)
for level, data in report["mesh_levels"].items():
    lines.append(
        f"{level}: nodes={data['nodes']}, Q4={data['q4_elements']}, "
        f"bars={data['bars']}, bar placeholders={data['bar_placeholders']}, "
        f"pier springs={data['individual_pier_springs']}, "
        f"combined springs={data['combined_springs']}"
    )
    lines.append(f"  bar types: {data['bar_types']}")
    lines.append(f"  zones: {data['zones']}")
for level, cases in report["load_cases"].items():
    lines.append(f"{level} load cases:")
    for scenario, data in cases.items():
        lines.append(
            f"  {scenario}: rows={data['rows']}, "
            f"Fx={data['sum_Fx_kip']:.6f}, Fy={data['sum_Fy_kip']:.6f}, "
            f"Mz={data['sum_Mz_kip_ft']:.6f} kip-ft"
        )
lines.append(f"Deck candidate rows: {len(deck_rows)}")
lines.append(f"Deck products: {report.get('deck_candidates', {}).get('products_available', 0)}")
lines.append(f"Deck zones: {report.get('deck_candidates', {}).get('zones', 0)}")
lines.append("")
lines.append(f"STATUS: {report['checks']['status']}")
lines.append(f"ERRORS: {len(errors)}")
for item in errors:
    lines.append(f"  ERROR: {item}")
for item in warnings:
    lines.append(f"  WARNING: {item}")
lines.append("")
lines.append("No original project input files were modified.")
text_path.write_text("\n".join(lines), encoding="utf-8")

print("\n".join(lines))
print(f"\nJSON report: {json_path}")
print(f"Text report: {text_path}")

sys.exit(0 if not errors else 2)
