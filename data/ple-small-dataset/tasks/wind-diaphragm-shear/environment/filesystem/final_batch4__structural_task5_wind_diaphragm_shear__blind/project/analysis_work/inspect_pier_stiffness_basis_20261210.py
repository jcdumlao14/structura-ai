from pathlib import Path
import csv

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
WORKSPACE = Path(r"C:\Users\kambar\Documents\structura-ai-workspace")
INVENTORY = WORKSPACE / "structura-ai" / "pier_inventory.csv"

with INVENTORY.open("r", encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

print("=" * 100)
print("COMPLETE PIER INVENTORY REVIEW")
print("=" * 100)
print("Inventory:", INVENTORY)
print("Total pier legs:", len(rows))

for panel in ("E06", "W04", "W12"):
    selected = [r for r in rows if r["panel"] == panel]
    print(f"\n--- {panel}: {len(selected)} pier legs ---")
    for r in selected:
        print(" | ".join(f"{k}={v}" for k, v in r.items()))

print("\n--- COMPARISON GROUPS ---")
for label, selected in [
    ("Ordinary 12-ft-wide piers", [r for r in rows if float(r["width_ft"]) == 12]),
    ("4-ft-wide piers", [r for r in rows if float(r["width_ft"]) == 4]),
    ("All reduced-stiffness piers", [r for r in rows if float(r["k_kip_per_in"]) < 100]),
]:
    print(f"\n{label}: count={len(selected)}")
    for r in selected:
        print(f'{r["pier_id"]}: width={r["width_ft"]} ft, thickness={r["thickness_in"]} in, '
              f'top={r["top_z_ft"]} ft, k={r["k_kip_per_in"]} kip/in')

print("\n--- STIFFNESS VALUES IN SOURCE FILES ---")
roots = [PROJECT, WORKSPACE / "structura-ai"]
extensions = {".py", ".csv", ".md", ".txt", ".json", ".yaml", ".yml", ".xlsx"}
skip = {".git", ".venv", "__pycache__", "node_modules"}
seen = set()

for root in roots:
    if not root.exists():
        continue
    for p in root.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in extensions:
            continue
        if any(part in skip for part in p.parts):
            continue
        try:
            rp = str(p.resolve()).lower()
            if rp in seen:
                continue
            seen.add(rp)
            if p.suffix.lower() == ".xlsx":
                continue
            lines = p.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        except Exception:
            continue

        hits = []
        for n, line in enumerate(lines, 1):
            if "23.144" in line or "557.643" in line:
                hits.append((n, line.strip()))
        if hits:
            print(f"\nFILE: {p}")
            for n, line in hits[:20]:
                print(f"  LINE {n}: {line[:400]}")
            if len(hits) > 20:
                print(f"  ... {len(hits)-20} more occurrences")

print("\n--- INVENTORY STIFFNESS STATISTICS ---")
values = sorted({float(r["k_kip_per_in"]) for r in rows})
for value in values:
    group = [r for r in rows if float(r["k_kip_per_in"]) == value]
    print(f"k={value:g} kip/in | count={len(group)} | piers={', '.join(r['pier_id'] for r in group)}")

print("\nREAD-ONLY INSPECTION COMPLETE. NO FILES MODIFIED.")