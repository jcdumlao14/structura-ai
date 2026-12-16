from pathlib import Path

TASK = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")
SOURCE = Path(r"C:\Users\kambar\Documents\structura-ai-workspace\structura-ai")

def show_matches(root, predicate, label, limit=100):
    print(f"\n--- {label} ---")
    count = 0
    for p in root.rglob("*"):
        if p.is_file() and predicate(p):
            try:
                size = p.stat().st_size
            except OSError:
                size = -1
            print(f"{p} | {size:,} bytes")
            count += 1
            if count >= limit:
                print(f"... output capped at {limit} files")
                break
    if count == 0:
        print("No matches found.")

print("=" * 100)
print("1. TASK WORKSPACE ROOTS")
print("=" * 100)
for p in (TASK, TASK / "project", TASK / "project" / "mesh"):
    print(f"{'EXISTS' if p.exists() else 'MISSING'}: {p}")

print("\n" + "=" * 100)
print("2. MESH CSV FILES")
print("=" * 100)
show_matches(
    TASK,
    lambda p: p.suffix.lower() == ".csv" and (
        "node" in p.name.lower()
        or "q4" in p.name.lower()
        or "element" in p.name.lower()
        or "spring" in p.name.lower()
        or "bar" in p.name.lower()
    ),
    "Mesh and structural CSVs",
    160
)

print("\n" + "=" * 100)
print("3. CANDIDATE ROOF REACTION FILES AND FOLDERS")
print("=" * 100)
show_matches(
    TASK,
    lambda p: "candidate" in str(p).lower()
        and ("roof_reaction" in p.name.lower()
             or "equilibrium_audit" in p.name.lower()
             or "torsional_equilibrium" in p.name.lower()),
    "Candidate load files and audits",
    120
)

print("\n" + "=" * 100)
print("4. VE-1 SOLVER LOCATION")
print("=" * 100)
show_matches(
    SOURCE,
    lambda p: p.name.lower() == "ve1_verification.py",
    "VE-1 solver",
    20
)

print("\n" + "=" * 100)
print("5. TOP-LEVEL PROJECT DIRECTORY STRUCTURE")
print("=" * 100)
project = TASK / "project"
if project.exists():
    for p in sorted(project.iterdir()):
        kind = "DIR " if p.is_dir() else "FILE"
        print(f"{kind} {p.name}")

print("\nREAD-ONLY FILE LOCATION DISCOVERY COMPLETE.")
