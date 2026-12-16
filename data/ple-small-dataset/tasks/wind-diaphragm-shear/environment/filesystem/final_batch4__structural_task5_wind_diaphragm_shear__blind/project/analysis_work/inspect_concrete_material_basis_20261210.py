from pathlib import Path
import re

ROOT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")
PROJECT = ROOT / "project"

patterns = [
    r"\bf'?c\b", r"concrete strength", r"compressive strength",
    r"modulus of elasticity", r"elastic modulus", r"\bE_c\b",
    r"precast concrete", r"pier stiffness", r"spring stiffness",
    r"modulus.*concrete", r"psi", r"ksi"
]
rx = re.compile("|".join(patterns), re.I)

extensions = {".md", ".txt", ".csv", ".py", ".yaml", ".yml"}
skip = {".venv", ".git", "__pycache__", "node_modules"}

print("=" * 100)
print("PROJECT CONCRETE MATERIAL / STIFFNESS SOURCE SEARCH")
print("=" * 100)

for base in (ROOT, PROJECT):
    for p in base.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in extensions:
            continue
        if any(x in skip for x in p.parts):
            continue
        try:
            lines = p.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        except Exception:
            continue

        found = []
        for i, line in enumerate(lines):
            if rx.search(line):
                found.append((i, line.strip()))

        if found:
            print(f"\nFILE: {p}")
            for i, line in found[:35]:
                print(f"  LINE {i+1}: {line[:450]}")
            if len(found) > 35:
                print(f"  ... {len(found)-35} additional matches omitted")

print("\nSearch complete. No files modified.")