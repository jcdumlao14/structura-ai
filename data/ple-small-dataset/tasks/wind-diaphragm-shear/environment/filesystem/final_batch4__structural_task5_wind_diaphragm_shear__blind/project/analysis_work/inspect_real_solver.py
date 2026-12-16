import csv
import ast
from pathlib import Path

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
MESH = PROJECT / "mesh"
LOADS = MESH / "loads"
SOURCE = Path(r"C:\Users\kambar\Documents\structura-ai-workspace\structura-ai")
VE1 = SOURCE / "ve1_verification.py"

def inspect_csv(path, sample_count=2):
    print(f"\nFILE: {path}")
    if not path.exists():
        print("  MISSING")
        return
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        print("  headers:", reader.fieldnames)
        for i, row in enumerate(reader):
            if i >= sample_count:
                break
            print("  sample:", row)

print("=" * 100)
print("1. ACTUAL L2 MODEL INPUTS")
print("=" * 100)

files = [
    MESH / "A2_L2_nodes.csv",
    MESH / "A2_L2_elements.csv",
    MESH / "A2_L2_q4_connectivity.csv",
    MESH / "A2_L2_element_properties.csv",
    MESH / "bars" / "A2_L2_bar_elements.csv",
    MESH / "supports" / "A2_L2_pier_springs.csv",
    MESH / "supports" / "A2_L2_combined_springs.csv",
]
for p in files:
    inspect_csv(p)

print("\n" + "=" * 100)
print("2. ACTUAL CANDIDATE LOAD INPUTS")
print("=" * 100)

direct = LOADS / "candidate_roof_reactions_20261209"
torsion = LOADS / "candidate_torsional_roof_reactions_20261210"

for scenario in [f"W{i:02d}" for i in range(1, 9)]:
    inspect_csv(direct / f"A2_L2_{scenario}_roof_reaction_candidate.csv", 1)

for scenario in [f"W{i:02d}" for i in range(9, 13)]:
    inspect_csv(torsion / f"A2_L2_{scenario}_torsional_roof_reaction_candidate.csv", 1)

print("\n" + "=" * 100)
print("3. VE-1 SOLVER SOURCE (BOM-SAFE)")
print("=" * 100)

if not VE1.exists():
    print("MISSING:", VE1)
else:
    source = VE1.read_text(encoding="utf-8-sig")
    lines = source.splitlines()
    print(f"Source: {VE1}")
    print(f"Lines: {len(lines)}")
    print(f"Bytes: {VE1.stat().st_size:,}")
    ast.parse(source)
    print("Python syntax: PASS")
    print("\n--- COMPLETE SOURCE ---")
    for i, line in enumerate(lines, start=1):
        print(f"{i:4d}: {line}")

print("\n" + "=" * 100)
print("4. INPUT FILE COUNTS")
print("=" * 100)

for level in ("L1", "L2", "L3"):
    expected = [
        MESH / f"A2_{level}_nodes.csv",
        MESH / f"A2_{level}_elements.csv",
        MESH / f"A2_{level}_q4_connectivity.csv",
        MESH / f"A2_{level}_element_properties.csv",
        MESH / "bars" / f"A2_{level}_bar_elements.csv",
        MESH / "supports" / f"A2_{level}_pier_springs.csv",
        MESH / "supports" / f"A2_{level}_combined_springs.csv",
    ]
    print(level, "PASS" if all(p.exists() for p in expected) else "INCOMPLETE")
    for p in expected:
        print(" ", "OK" if p.exists() else "MISSING", p.name)

print("\nCORRECTED INPUT AND SOLVER INSPECTION COMPLETE.")
