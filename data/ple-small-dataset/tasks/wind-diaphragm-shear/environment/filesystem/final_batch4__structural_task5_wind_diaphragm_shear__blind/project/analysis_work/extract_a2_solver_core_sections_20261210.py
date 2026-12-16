from pathlib import Path
import hashlib

root = Path(
    r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\analysis_work"
)

files = [
    root / "solve_a2_l1_d22_asd_06w_convergence_20261210.py",
    root / "solve_a2_l2_d22_asd_06w_20261210.py",
    root / "solve_a2_l3_d22_asd_06w_convergence_20261210.py",
]

sections = [
    ("Q4 SHAPE FUNCTIONS AND STRAIN-DISPLACEMENT MATRIX", 28, 75),
    ("Q4 MEMBRANE STIFFNESS ASSEMBLY", 165, 212),
    ("BAR STIFFNESS ASSEMBLY", 213, 250),
    ("PIER SPRING ASSEMBLY", 251, 283),
]

print("=" * 110)
print("A2 SOLVER CORE FORMULATION — EXACT SOURCE EXTRACT")
print("=" * 110)

for path in files:
    print("\n" + "=" * 105)
    print("SOLVER:", path.name)
    print("=" * 105)

    if not path.exists():
        print("FILE NOT FOUND:", path)
        continue

    raw = path.read_bytes()
    lines = raw.decode("utf-8-sig", errors="replace").splitlines()

    print("SHA256:", hashlib.sha256(raw).hexdigest())
    print("Total source lines:", len(lines))

    for title, start, end in sections:
        print(f"\n--- {title} | LINES {start}-{end} ---")
        for n in range(start, min(end, len(lines)) + 1):
            print(f"{n:5d}: {lines[n-1]}")

print("\n" + "=" * 110)
print("EXTRACTION COMPLETE — NO SOLVER FILES MODIFIED")
print("=" * 110)