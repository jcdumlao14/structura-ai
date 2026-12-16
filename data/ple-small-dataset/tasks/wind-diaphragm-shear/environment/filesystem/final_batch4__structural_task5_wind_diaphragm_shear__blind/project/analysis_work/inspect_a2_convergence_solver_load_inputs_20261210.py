from pathlib import Path

root = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\analysis_work")

files = [
    "solve_a2_l1_d22_asd_06w_convergence_20261210.py",
    "solve_a2_l2_d22_asd_06w_20261210.py",
    "solve_a2_l3_d22_asd_06w_convergence_20261210.py",
]

keywords = (
    "candidate_roof",
    "candidate_torsional",
    "nodal_load",
    "load_path",
    "load_file",
    "load_rows",
    "load_dir",
    "scenario",
    "read_csv",
)

for filename in files:
    path = root / filename

    print("\n" + "=" * 110)
    print("SOLVER:", filename)
    print("=" * 110)

    if not path.exists():
        print("FILE NOT FOUND:", path)
        continue

    lines = path.read_text(encoding="utf-8").splitlines()

    hits = [
        i for i, line in enumerate(lines)
        if any(k in line.lower() for k in keywords)
    ]

    shown = set()
    print("\n--- LOAD-RELATED SOURCE CONTEXT ---")

    for i in hits:
        start = max(0, i - 3)
        end = min(len(lines), i + 5)

        if any(j in shown for j in range(start, end)):
            continue

        print(f"\nLines {start + 1}-{end}:")
        for j in range(start, end):
            print(f"{j + 1:4}: {lines[j]}")
            shown.add(j)

    print("\n--- LOAD ASSEMBLY CONTEXT ---")
    for i, line in enumerate(lines):
        if "ASD_W_FACTOR" in line:
            start = max(0, i - 8)
            end = min(len(lines), i + 18)
            print(f"\nLines {start + 1}-{end}:")
            for j in range(start, end):
                print(f"{j + 1:4}: {lines[j]}")

print("\nREAD-ONLY INSPECTION COMPLETE. NO FILES MODIFIED.")