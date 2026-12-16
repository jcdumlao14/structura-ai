from pathlib import Path
import csv
import re

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
TASK = PROJECT.parent
WORKSPACE = Path(r"C:\Users\kambar\Documents\structura-ai-workspace")

terms = (
    "k_kip_per_in", "pier_springs", "combined_springs",
    "557.643", "23.144", "spring stiffness",
    "pier stiffness", "nearest mesh node", "distance_ft"
)
skip = {".git", ".venv", "__pycache__", "node_modules"}
extensions = {".py", ".ps1", ".csv", ".md", ".txt", ".json", ".yaml", ".yml"}

print("=" * 100)
print("PIER SPRING GENERATION AND STIFFNESS LINEAGE")
print("=" * 100)

# A. Print all support-file records, not only the affected panels.
print("\n--- SUPPORT FILE HEADERS AND ROW COUNTS ---")
for p in sorted((PROJECT / "mesh" / "supports").glob("*.csv")):
    with p.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    print(f"\n{p.name}: {len(rows)} rows")
    if rows:
        print("Headers:", list(rows[0].keys()))
        for r in rows:
            if r.get("panel") in {"E06", "W04", "W12"}:
                print(" | ".join(f"{k}={v}" for k, v in r.items()))

# B. Find scripts/docs containing exact generation terminology or values.
roots = [PROJECT, TASK]
if (WORKSPACE / "structura-ai").exists():
    roots.append(WORKSPACE / "structura-ai")

seen = set()
matches = 0
print("\n--- GENERATOR / STIFFNESS REFERENCES ---")
for root in roots:
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in extensions:
            continue
        if any(part in skip for part in p.parts):
            continue
        try:
            resolved = str(p.resolve()).lower()
            if resolved in seen:
                continue
            seen.add(resolved)
            lines = p.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        except Exception:
            continue

        relevant = []
        for i, line in enumerate(lines, 1):
            low = line.lower()
            if any(t in low for t in terms):
                relevant.append((i, line.strip()))

        if relevant:
            print(f"\nFILE: {p}")
            for i, line in relevant[:30]:
                print(f"  LINE {i}: {line[:500]}")
                matches += 1
            if len(relevant) > 30:
                print(f"  ... {len(relevant)-30} additional matching lines omitted")

print("\n" + "=" * 100)
print("Total matching lines displayed:", matches)
print("READ-ONLY TRACE COMPLETE. NO FILES MODIFIED.")