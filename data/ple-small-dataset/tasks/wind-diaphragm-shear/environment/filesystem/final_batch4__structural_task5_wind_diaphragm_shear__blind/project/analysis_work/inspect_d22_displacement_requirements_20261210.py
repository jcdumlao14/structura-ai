import csv
from pathlib import Path

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
task_root = project.parent
analysis = project / "analysis_work"
run = analysis / "A2_L2_D22_36_4_2_trial_20261210"
solver = analysis / "solve_a2_l2_d22_trial_20261210.py"

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

print("=" * 100)
print("1. EOR DEFLECTION AND DRIFT REQUIREMENTS")
print("=" * 100)

task_md = task_root / "task.md"
if task_md.exists():
    lines = task_md.read_text(encoding="utf-8", errors="replace").splitlines()
    for i, line in enumerate(lines):
        if any(term in line.lower() for term in (
            "deflection", "drift", "0.55", "h/400", "relative"
        )):
            start = max(0, i - 2)
            end = min(len(lines), i + 3)
            print(f"\nTask.md lines {start+1}-{end}:")
            for j in range(start, end):
                print(f"{j+1:5}: {lines[j]}")

print("\n" + "=" * 100)
print("2. SOLVER DISPLACEMENT AND OUTPUT LOGIC")
print("=" * 100)

source = solver.read_text(encoding="utf-8").splitlines()
for start, end in ((300, 350), (370, 445)):
    print(f"\nSolver lines {start+1}-{min(end, len(source))}:")
    for i in range(start, min(end, len(source))):
        print(f"{i+1:5}: {source[i]}")

print("\n" + "=" * 100)
print("3. L2 NODE COORDINATE FILE STRUCTURE")
print("=" * 100)

nodes_path = project / "mesh" / "A2_L2_nodes.csv"
nodes = read_csv(nodes_path)
print("File:", nodes_path)
print("Rows:", len(nodes))
print("Columns:", list(nodes[0].keys()) if nodes else [])
for row in nodes[:5]:
    print(row)

print("\n" + "=" * 100)
print("4. COMBINED SPRING INPUT STRUCTURE")
print("=" * 100)

spring_path = project / "mesh" / "supports" / "A2_L2_combined_springs.csv"
springs = read_csv(spring_path)
print("File:", spring_path)
print("Rows:", len(springs))
print("Columns:", list(springs[0].keys()) if springs else [])
for row in springs[:8]:
    print(row)

print("\n" + "=" * 100)
print("5. D22 SPRING REACTION OUTPUTS")
print("=" * 100)

for scenario in ("W01", "W08"):
    path = run / f"{scenario}_spring_reactions.csv"
    rows = read_csv(path)
    print(f"\n{scenario}: {len(rows)} rows; columns={list(rows[0].keys()) if rows else []}")

    by_axis = {}
    for row in rows:
        axis = row["axis"]
        by_axis.setdefault(axis, []).append(row)

    for axis, axis_rows in sorted(by_axis.items()):
        max_row = max(axis_rows, key=lambda r: abs(float(r["displacement_in"])))
        print(
            f"Axis {axis}: max absolute spring-node displacement "
            f"{float(max_row['displacement_in']):.6f} in; "
            f"node={max_row['node_id']}; "
            f"reaction={float(max_row['reaction_kip']):.6f} kip"
        )

    print("First 5 rows:")
    for row in rows[:5]:
        print(row)

print("\n" + "=" * 100)
print("6. D22 OUTPUT FILE INVENTORY")
print("=" * 100)

for path in sorted(run.iterdir()):
    if path.is_file():
        print(f"{path.name:45} {path.stat().st_size:>10,} bytes")

print("\nInspection complete. No files modified.")
