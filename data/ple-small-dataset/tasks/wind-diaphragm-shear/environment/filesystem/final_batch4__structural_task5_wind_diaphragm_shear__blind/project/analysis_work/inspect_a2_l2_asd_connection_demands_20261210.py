import csv
from pathlib import Path
from collections import defaultdict

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
ANALYSIS = PROJECT / "analysis_work"
RUN_DIR = ANALYSIS / "A2_L2_D22_ASD_06W_20261210"
MESH = PROJECT / "mesh"

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def show_file(path, max_rows=8):
    print("\nFILE:", path)
    if not path.is_file():
        print("MISSING")
        return None
    rows = read_csv(path)
    print("Rows:", len(rows))
    print("Columns:", list(rows[0].keys()) if rows else [])
    for r in rows[:max_rows]:
        print(r)
    return rows

print("=" * 100)
print("1. ASD SPRING REACTION FILE STRUCTURE")
print("=" * 100)

for scenario in ("W01", "W08"):
    show_file(RUN_DIR / f"{scenario}_spring_reactions.csv", 10)

print("\n" + "=" * 100)
print("2. L2 PIER SPRING INPUTS")
print("=" * 100)

pier_file = MESH / "supports" / "A2_L2_pier_springs.csv"
piers = show_file(pier_file, 12)

if piers:
    print("\nPier columns and unique counts:")
    for key in piers[0]:
        vals = {r[key] for r in piers}
        print(f"{key}: {len(vals)} unique values; sample={list(sorted(vals))[:12]}")

print("\n" + "=" * 100)
print("3. WALL PANEL / PIER MAPPING FILE DISCOVERY")
print("=" * 100)

for folder in (MESH, PROJECT):
    for p in sorted(folder.rglob("*.csv")):
        name = p.name.lower()
        if any(term in name for term in (
            "pier", "panel", "wall", "embed", "connection",
            "reaction", "support", "shear_wall"
        )):
            try:
                rel = p.relative_to(PROJECT)
                print(f"{rel} | {p.stat().st_size:,} bytes")
            except Exception:
                pass

print("\n" + "=" * 100)
print("4. ASD SPRING REACTION FIELD SUMMARY — ALL SCENARIOS")
print("=" * 100)

all_reactions = []
for i in range(1, 13):
    scenario = f"W{i:02d}"
    path = RUN_DIR / f"{scenario}_spring_reactions.csv"
    if not path.is_file():
        raise FileNotFoundError(path)
    rows = read_csv(path)
    print(f"\n{scenario}: {len(rows)} spring reaction rows")
    if rows:
        print("Columns:", list(rows[0].keys()))
        all_reactions.extend((scenario, r) for r in rows)

if all_reactions:
    print("\nSample combined records:")
    for scenario, row in all_reactions[:12]:
        print(scenario, row)

print("\n" + "=" * 100)
print("5. CONNECTION SOURCE DOCUMENT DISCOVERY")
print("=" * 100)

for p in sorted(PROJECT.rglob("*")):
    if p.is_file() and any(term in p.name.lower() for term in (
        "krs-cn", "connection_vendor", "connection_schedule"
    )):
        print(f"{p.relative_to(PROJECT)} | {p.stat().st_size:,} bytes")

print("\nREAD-ONLY INSPECTION COMPLETE. NO PROJECT FILES MODIFIED.")