from pathlib import Path
import csv
import re
from pypdf import PdfReader

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
analysis = project / "analysis_work"
pdf_path = project / "30_structural" / "EOR-NDDC-A2-S01_Structural_Design_Criteria_Rev2.pdf"
pier_path = project / "mesh" / "supports" / "A2_L2_pier_springs.csv"
disp_dir = analysis / "A2_L2_D22_DISPLACEMENT_EXPORT_20261210"

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

print("=" * 100)
print("1. COMPLETE EOR PDF PAGES 1 AND 2 — PIER DEFINITION AND HEIGHT")
print("=" * 100)

reader = PdfReader(str(pdf_path))
for page_index in (0, 1):
    print(f"\n--- PDF PAGE {page_index + 1} ---")
    print(reader.pages[page_index].extract_text() or "[No extractable text]")

print("\n" + "=" * 100)
print("2. L2 INDIVIDUAL PIER AND DISPLACEMENT FILE VALIDATION")
print("=" * 100)

piers = read_csv(pier_path)
print("Individual pier count:", len(piers))
print("Pier IDs unique:", len({r["pier_id"] for r in piers}) == len(piers))
print("Spring node IDs:", len({int(r["node_id"]) for r in piers}))
print("Displacement directory exists:", disp_dir.exists())

scenario_results = []
missing_nodes = []
all_pier_results = []

for scenario in [f"W{i:02d}" for i in range(1, 13)]:
    candidates = [
        disp_dir / f"{scenario}_nodal_displacements.csv",
        disp_dir / f"{scenario}_displacements.csv",
    ]
    path = next((p for p in candidates if p.exists()), None)

    if path is None:
        print(f"\n{scenario}: displacement file not found")
        continue

    rows = read_csv(path)
    if not rows:
        print(f"\n{scenario}: displacement file is empty")
        continue

    print(f"\n{scenario} displacement columns: {list(rows[0].keys())}")

    by_id = {int(r["node_id"]): r for r in rows}
    results = []

    for pier in piers:
        node = int(pier["node_id"])
        axis = pier["spring_axis"].strip().upper()

        if node not in by_id:
            missing_nodes.append((scenario, pier["pier_id"], node))
            continue

        d = by_id[node]
        key = "Ux_in" if axis == "X" else "Uy_in"

        if key not in d:
            raise KeyError(f"Expected {key}; found {list(d.keys())}")

        u = float(d[key])
        k = float(pier["k_kip_per_in"])
        result = {
            "scenario": scenario,
            "pier_id": pier["pier_id"],
            "panel": pier["panel"],
            "line": pier["line"],
            "node_id": node,
            "axis": axis,
            "k": k,
            "u_in": u,
            "abs_u_in": abs(u),
        }
        results.append(result)
        all_pier_results.append(result)

    if results:
        worst = max(results, key=lambda r: r["abs_u_in"])
        by_axis = {}
        for axis in ("X", "Y"):
            axis_rows = [r for r in results if r["axis"] == axis]
            if axis_rows:
                by_axis[axis] = max(axis_rows, key=lambda r: r["abs_u_in"])

        scenario_results.append((scenario, worst, by_axis, len(results)))

        print(
            f"Matched individual piers: {len(results)}/{len(piers)}; "
            f"maximum |u|={worst['abs_u_in']:.6f} in; "
            f"pier={worst['pier_id']}; panel={worst['panel']}; "
            f"axis={worst['axis']}; node={worst['node_id']}"
        )

print("\n" + "=" * 100)
print("3. GOVERNING INDIVIDUAL PIER DISPLACEMENT BY SCENARIO")
print("=" * 100)

for scenario, worst, by_axis, count in scenario_results:
    print(f"\n{scenario} ({count} piers matched)")
    for axis in ("X", "Y"):
        if axis in by_axis:
            r = by_axis[axis]
            print(
                f"  {axis}: |u|={r['abs_u_in']:.6f} in "
                f"pier={r['pier_id']} panel={r['panel']} "
                f"node={r['node_id']} k={r['k']:.3f} kip/in"
            )
    print(
        f"  Overall: |u|={worst['abs_u_in']:.6f} in "
        f"pier={worst['pier_id']} axis={worst['axis']}"
    )

print("\n" + "=" * 100)
print("4. OVERALL GOVERNING PIER DISPLACEMENT")
print("=" * 100)

if all_pier_results:
    worst = max(all_pier_results, key=lambda r: r["abs_u_in"])
    print("Scenario:", worst["scenario"])
    print("Pier:", worst["pier_id"])
    print("Panel:", worst["panel"])
    print("Line:", worst["line"])
    print("Axis:", worst["axis"])
    print("Node:", worst["node_id"])
    print("Spring stiffness (kip/in):", worst["k"])
    print("Signed displacement (in):", worst["u_in"])
    print("Absolute displacement (in):", worst["abs_u_in"])

print("\n" + "=" * 100)
print("5. NODE MATCHING AND DUPLICATE-NODE CHECK")
print("=" * 100)

print("Missing scenario/pier/node matches:", len(missing_nodes))
for item in missing_nodes[:20]:
    print(item)

from collections import defaultdict
node_groups = defaultdict(list)
for r in piers:
    node_groups[(int(r["node_id"]), r["spring_axis"])].append(r)

duplicates = {k: v for k, v in node_groups.items() if len(v) > 1}
print("Nodes shared by multiple individual piers:", len(duplicates))
for (node, axis), group in duplicates.items():
    print(
        f"Node {node} axis {axis}: "
        + ", ".join(r["pier_id"] for r in group)
        + f"; individual k sum={sum(float(r['k_kip_per_in']) for r in group):.3f} kip/in"
    )

print("\nInspection complete. No project files modified.")
