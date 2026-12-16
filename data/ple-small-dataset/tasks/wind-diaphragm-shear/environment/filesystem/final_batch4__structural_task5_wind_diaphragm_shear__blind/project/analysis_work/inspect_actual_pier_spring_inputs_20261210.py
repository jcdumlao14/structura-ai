from pathlib import Path
import csv

task = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")
project = task / "project"
mesh = project / "mesh"

print("=" * 110)
print("ACTUAL PIER SPRING INPUT INSPECTION — READ ONLY")
print("=" * 110)

for level in ("L1", "L2", "L3"):
    print("\n" + "=" * 100)
    print(f"{level} PIER SPRING INPUT")
    print("=" * 100)

    path = mesh / "supports" / f"A2_{level}_pier_springs.csv"
    print("FILE:", path)
    if not path.exists():
        print("MISSING")
        continue

    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        rows = list(reader)
        fields = reader.fieldnames or []

    print("ROWS:", len(rows))
    print("COLUMNS:", fields)

    for i, row in enumerate(rows[:12], 1):
        print(f"ROW {i}:")
        for key, value in row.items():
            print(f"  {key} = {value}")

    print("\nUNIQUE VALUES BY POSSIBLE STIFFNESS COLUMN:")
    for col in fields:
        if any(token in col.lower() for token in ("k_", "stiff", "spring")):
            vals = sorted({str(r.get(col, "")) for r in rows})
            print(f"  {col}: {len(vals)} unique")
            print("   ", vals[:30])

    print("\nUNIQUE VALUES BY POSSIBLE PIER / PANEL / AXIS COLUMN:")
    for col in fields:
        if any(token in col.lower() for token in ("pier", "panel", "line", "axis", "direction")):
            vals = sorted({str(r.get(col, "")) for r in rows})
            print(f"  {col}: {len(vals)} unique")
            print("   ", vals[:50])

    combined = mesh / "supports" / f"A2_{level}_combined_springs.csv"
    print("\nCOMBINED SPRING FILE:", combined)
    if combined.exists():
        with combined.open("r", newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            combined_rows = list(reader)
            print("ROWS:", len(combined_rows))
            print("COLUMNS:", reader.fieldnames)
            for i, row in enumerate(combined_rows[:5], 1):
                print(f"  SAMPLE {i}: {row}")
    else:
        print("MISSING")

print("\n" + "=" * 100)
print("SEARCH FOR PIER INVENTORY / SOURCE GEOMETRY FILES")
print("=" * 100)

for root in (project, task):
    print(f"\nSEARCH ROOT: {root}")
    count = 0
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        name = p.name.lower()
        if ("pier" in name or "support" in name) and p.suffix.lower() in (".csv", ".json", ".xlsx", ".py", ".txt"):
            print(p.relative_to(task))
            count += 1
            if count >= 100:
                print("... listing capped at 100 files")
                break

print("\nINSPECTION COMPLETE — NO MODEL INPUTS MODIFIED")