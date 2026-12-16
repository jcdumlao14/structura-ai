import csv
from pathlib import Path
import ast

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
TASK = PROJECT.parent
MESH = PROJECT / "mesh"
SOURCE = Path(r"C:\Users\kambar\Documents\structura-ai-workspace\structura-ai")
VE1 = SOURCE / "ve1_verification.py"

def inspect_csv(path, samples=2):
    print(f"\nFILE: {path}")
    if not path.exists():
        print("  MISSING")
        return
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = []
        for i, row in enumerate(reader):
            if i < samples:
                rows.append(row)
        print("  headers:", reader.fieldnames)
        print("  sample rows:")
        for row in rows:
            print("   ", row)

print("=" * 100)
print("1. L2 FINITE-ELEMENT INPUT FILES")
print("=" * 100)

for folder in ("nodes", "elements", "properties", "bars", "springs"):
    p = MESH / folder
    print(f"\n[{folder}]")
    if p.exists():
        for f in sorted(p.glob("*L2*")):
            print(" ", f.name)

candidate_folders = [
    PROJECT / "candidate_roof_reactions_20261209",
    PROJECT / "candidate_torsional_roof_reactions_20261210",
]

for folder in candidate_folders:
    if not folder.exists():
        print(f"\nMISSING CANDIDATE FOLDER: {folder}")
        continue
    print(f"\n[{folder.name}]")
    for f in sorted(folder.glob("*L2*")):
        print(" ", f.name)

print("\n" + "=" * 100)
print("2. L2 CSV SCHEMAS AND SAMPLE RECORDS")
print("=" * 100)

targets = [
    MESH / "nodes" / "A2_L2_nodes.csv",
    MESH / "elements" / "A2_L2_q4_connectivity.csv",
    MESH / "elements" / "A2_L2_element_properties.csv",
    MESH / "bars" / "A2_L2_bar_elements.csv",
    MESH / "springs" / "A2_L2_pier_springs.csv",
    MESH / "springs" / "A2_L2_combined_springs.csv",
    PROJECT / "candidate_roof_reactions_20261209" / "A2_L2_W01_roof_reaction_candidate.csv",
    PROJECT / "candidate_torsional_roof_reactions_20261210" / "A2_L2_W09_roof_reaction_candidate.csv",
]
for p in targets:
    inspect_csv(p)

print("\n" + "=" * 100)
print("3. VERIFIED VE-1 SOLVER FUNCTION MAP")
print("=" * 100)

if not VE1.exists():
    print("VE-1 solver missing:", VE1)
else:
    source = VE1.read_text(encoding="utf-8")
    lines = source.splitlines()
    tree = ast.parse(source)

    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start = node.lineno
            end = getattr(node, "end_lineno", start)
            print(f"\n{type(node).__name__}: {node.name} | lines {start}-{end}")
            for line_no in range(start, min(end, start + 3) + 1):
                print(f"  {line_no:4d}: {lines[line_no-1]}")

    print("\n--- SOLVER CORE SOURCE ---")
    for i, line in enumerate(lines, start=1):
        low = line.lower()
        if any(term in low for term in (
            "def assemble", "def solve", "def element",
            "def compute", "spsolve", "coo_matrix",
            "pier", "chord", "unit_shear", "reaction",
            "residual", "gauss"
        )):
            lo = max(1, i - 2)
            hi = min(len(lines), i + 5)
            print(f"\nContext lines {lo}-{hi}:")
            for j in range(lo, hi + 1):
                print(f"  {j:4d}: {lines[j-1]}")

print("\n" + "=" * 100)
print("4. L2 INPUT COMPLETENESS")
print("=" * 100)

required = [
    MESH / "nodes" / "A2_L2_nodes.csv",
    MESH / "elements" / "A2_L2_q4_connectivity.csv",
    MESH / "elements" / "A2_L2_element_properties.csv",
    MESH / "bars" / "A2_L2_bar_elements.csv",
    MESH / "springs" / "A2_L2_pier_springs.csv",
    PROJECT / "candidate_roof_reactions_20261209" / "A2_L2_W01_roof_reaction_candidate.csv",
    PROJECT / "candidate_torsional_roof_reactions_20261210" / "A2_L2_W09_roof_reaction_candidate.csv",
]
for p in required:
    print(("PASS " if p.exists() else "FAIL ") + str(p.relative_to(PROJECT)))

print("\nREAD-ONLY SOLVER INPUT INSPECTION COMPLETE.")
