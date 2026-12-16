from pathlib import Path
import csv

root = Path(
    r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\mesh"
)

print("=" * 110)
print("PIER-TO-MESH-NODE MAPPING FILE DISCOVERY — READ ONLY")
print("=" * 110)

if not root.exists():
    raise FileNotFoundError(root)

files = sorted(
    p for p in root.rglob("*")
    if p.is_file()
    and p.suffix.lower() in (".csv", ".json")
    and any(word in p.name.lower() for word in ("spring", "pier", "support"))
)

print("Matching files:", len(files))

for path in files:
    print("\n" + "-" * 105)
    print("FILE:", path.relative_to(root))
    print("SIZE:", path.stat().st_size)

    if path.suffix.lower() != ".csv":
        continue

    try:
        with path.open("r", newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            print("COLUMNS:", reader.fieldnames)
            rows = []
            for _, row in zip(range(3), reader):
                rows.append(row)
            for row in rows:
                print("SAMPLE:", row)
    except Exception as exc:
        print("READ ERROR:", repr(exc))

print("\n" + "=" * 110)
print("DISCOVERY COMPLETE — NO FILES MODIFIED")
print("=" * 110)