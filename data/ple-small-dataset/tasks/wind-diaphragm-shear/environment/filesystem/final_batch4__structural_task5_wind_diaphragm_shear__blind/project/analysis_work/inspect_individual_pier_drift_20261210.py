from pathlib import Path
import csv
import re

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
analysis = project / "analysis_work"
mesh = project / "mesh"
support_file = mesh / "supports" / "A2_L2_pier_springs.csv"
output = analysis / "A2_L2_D22_DISPLACEMENT_EXPORT_20261210"

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

print("=" * 100)
print("1. POSSIBLE PANEL / PIER GEOMETRY FILES")
print("=" * 100)

for p in sorted(project.rglob("*")):
    if not p.is_file() or "analysis_work" in p.parts:
        continue
    name = p.name.lower()
    if any(t in name for t in ("panel", "pier", "wall", "geometry", "elevation", "support")):
        print(f"{p.relative_to(project)} | {p.stat().st_size:,} bytes")

print("\n" + "=" * 100)
print("2. ALL L2 INDIVIDUAL PIER RECORDS")
print("=" * 100)

piers = read_csv(support_file)
print("Count:", len(piers))
print("Columns:", list(piers[0].keys()) if piers else [])

for r in piers:
    print(
        f'{r["pier_id"]:12} panel={r["panel"]:8} line={r["line"]:4} '
        f'node={r["node_id"]:5} axis={r["spring_axis"]:1} '
        f'k={float(r["k_kip_per_in"]):10.3f} kip/in '
        f'xy=({r["node_x_ft"]},{r["node_y_ft"]})'
    )

print("\n" + "=" * 100)
print("3. INDIVIDUAL PIER DISPLACEMENTS — W01 AND W08")
print("=" * 100)

for scenario in ("W01", "W08"):
    path = output / f"{scenario}_nodal_displacements.csv"
    if not path.exists():
        print(f"{scenario}: displacement file not found: {path.name}")
        continue

    disp = read_csv(path)
    by_id = {int(r["node_id"]): r for r in disp}
    print(f"\n{scenario}:")
    print("Pier ID       Panel    Axis   Node      k (kip/in)    u (in)")

    values = []
    for p in piers:
        node = int(p["node_id"])
        if node not in by_id:
            print(f'{p["pier_id"]:12} {p["panel"]:8} MISSING NODE {node}')
            continue

        d = by_id[node]
        axis = p["spring_axis"].upper()
        key = "ux_in" if axis == "X" else "uy_in"
        if key not in d:
            print("Unexpected displacement columns:", list(d.keys()))
            break

        u = float(d[key])
        k = float(p["k_kip_per_in"])
        values.append((abs(u), p["pier_id"], p["panel"], axis, node, k, u))

    for _, pid, panel, axis, node, k, u in sorted(values, reverse=True):
        print(f"{pid:12} {panel:8} {axis:4} {node:7} {k:12.3f} {u:12.6f}")

    if values:
        worst = max(values)
        print(
            f"MAX |u| = {worst[0]:.6f} in; "
            f"pier={worst[1]}, panel={worst[2]}, axis={worst[3]}"
        )

print("\n" + "=" * 100)
print("4. SOLVER MODELING BASIS FOR INDIVIDUAL SPRINGS")
print("=" * 100)

solver = analysis / "solve_a2_l2_d22_displacement_export_20261210.py"
lines = solver.read_text(encoding="utf-8").splitlines()
for i, line in enumerate(lines):
    if re.search(r"pier_springs|combined_springs|spring_k|pier_count|distance_ft", line, re.I):
        lo = max(0, i-3)
        hi = min(len(lines), i+6)
        print(f"\nSolver lines {lo+1}-{hi}:")
        for j in range(lo, hi):
            print(f"{j+1:5}: {lines[j]}")

print("\n" + "=" * 100)
print("5. EOR PDF: MODEL AND PIER SPRING REQUIREMENTS")
print("=" * 100)

pdfs = list((project / "30_structural").glob("*Design*Criteria*.pdf"))
if pdfs:
    from pypdf import PdfReader
    reader = PdfReader(str(pdfs[0]))
    for page_num, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        if re.search(r"pier|spring|stiffness|h\s*/\s*400", text, re.I):
            print(f"\nPDF PAGE {page_num}")
            for line in text.splitlines():
                if re.search(r"pier|spring|stiffness|h\s*/\s*400", line, re.I):
                    print(line)

print("\nInspection complete. No files modified.")
