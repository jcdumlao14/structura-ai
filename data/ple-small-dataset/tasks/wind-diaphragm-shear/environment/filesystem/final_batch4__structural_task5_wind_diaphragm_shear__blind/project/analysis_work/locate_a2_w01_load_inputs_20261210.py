from pathlib import Path

task = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")
analysis = task / "project" / "analysis_work"

solvers = [
    analysis / "solve_a2_l1_d22_asd_06w_convergence_20261210.py",
    analysis / "solve_a2_l2_d22_asd_06w_20261210.py",
    analysis / "solve_a2_l3_d22_asd_06w_convergence_20261210.py",
]

keywords = (
    "load_dir", "load_root", "load_path", "load_file",
    "candidate", "glob(", "rglob(", "wind_panel",
    "roof_reaction", "input_dir", "data_dir"
)

print("=" * 100)
print("1. SOLVER INPUT PATH CONFIGURATION")
print("=" * 100)

for path in solvers:
    print(f"\nSOLVER: {path.name}")
    if not path.exists():
        print("MISSING")
        continue

    lines = path.read_text(encoding="utf-8").splitlines()
    hits = set()

    for i, line in enumerate(lines):
        if any(k in line.lower() for k in keywords):
            for j in range(max(0, i-2), min(len(lines), i+3)):
                hits.add(j)

    for j in sorted(hits):
        print(f"{j+1:4}: {lines[j]}")

print("\n" + "=" * 100)
print("2. SEARCH FOR W01 LOAD FILES UNDER THE BLIND TASK")
print("=" * 100)

patterns = (
    "A2_L1_W01*",
    "A2_L2_W01*",
    "A2_L3_W01*",
)

for pattern in patterns:
    print(f"\nPATTERN: {pattern}")
    found = 0
    for path in task.rglob(pattern):
        if path.is_file():
            print(path)
            found += 1
            if found >= 30:
                print("Search display capped at 30 matches.")
                break
    if found == 0:
        print("No matching file found.")

print("\n" + "=" * 100)
print("3. OTHER W01 CANDIDATE CSV FILES")
print("=" * 100)

found = 0
for path in task.rglob("*W01*"):
    if path.is_file() and path.suffix.lower() == ".csv":
        print(path)
        found += 1
        if found >= 60:
            print("Search display capped at 60 matches.")
            break

if found == 0:
    print("No W01 CSV files found.")

print("\nREAD-ONLY SEARCH COMPLETE. NO FILES MODIFIED.")