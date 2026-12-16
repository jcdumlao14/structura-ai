import csv
from pathlib import Path

root = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_structural_task5__blind")
if not root.exists():
    root = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")

mesh = root / "project" / "mesh"
analysis = root / "project" / "analysis_work"

def inspect_csv(path, max_rows=3):
    print(f"\nFILE: {path}")
    if not path.exists():
        print("MISSING")
        return
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        print("ROWS:", len(rows))
        print("COLUMNS:", reader.fieldnames)
        for row in rows[:max_rows]:
            print("SAMPLE:", row)

print("=" * 100)
print("MESH INPUT INVENTORY")
print("=" * 100)

for path in sorted(mesh.rglob("*.csv")):
    print(path.relative_to(mesh))

print("\n" + "=" * 100)
print("LEVEL-SPECIFIC MESH FILE HEADERS AND SAMPLES")
print("=" * 100)

for level in ("L1", "L2", "L3"):
    for path in sorted(mesh.rglob(f"*{level}*.csv")):
        name = path.name.lower()
        if any(k in name for k in ("node", "pier", "spring", "bar", "element", "mesh")):
            inspect_csv(path)

print("\n" + "=" * 100)
print("SOLVER MATERIAL AND SUPPORT CONFIGURATION")
print("=" * 100)

solver_names = [
    "solve_a2_l1_d22_asd_06w_convergence_20261210.py",
    "solve_a2_l2_d22_asd_06w_20261210.py",
    "solve_a2_l3_d22_asd_06w_convergence_20261210.py",
]

for name in solver_names:
    path = analysis / name
    print(f"\nSOLVER: {name}")
    if not path.exists():
        print("MISSING")
        continue
    lines = path.read_text(encoding="utf-8").splitlines()
    terms = ("SPRING", "stiffness", "pier", "Gprime", "EAx", "EAy",
             "area_in2", "nearest", "argmin", "mesh_size", "H_FT")
    shown = set()
    for i, line in enumerate(lines):
        if any(term.lower() in line.lower() for term in terms):
            for j in range(max(0, i-1), min(len(lines), i+2)):
                shown.add(j)
    for j in sorted(shown):
        print(f"{j+1:4}: {lines[j]}")

print("\nREAD-ONLY INSPECTION COMPLETE. NO FILES MODIFIED.")