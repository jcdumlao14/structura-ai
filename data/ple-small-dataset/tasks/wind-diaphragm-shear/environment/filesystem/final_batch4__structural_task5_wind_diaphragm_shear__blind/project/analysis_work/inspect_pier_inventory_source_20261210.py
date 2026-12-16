import csv
from pathlib import Path

inventory = Path(r"C:\Users\kambar\Documents\structura-ai-workspace\structura-ai\pier_inventory.csv")
geometry_script = Path(r"C:\Users\kambar\Documents\structura-ai-workspace\structura-ai\inspect_nonstandard_pier_geometry_20261210.py")

print("=" * 110)
print("ORIGINAL PIER INVENTORY — READ ONLY")
print("=" * 110)

if not inventory.exists():
    raise FileNotFoundError(inventory)

with inventory.open("r", newline="", encoding="utf-8-sig") as f:
    reader = csv.DictReader(f)
    print("COLUMNS:", reader.fieldnames)
    rows = list(reader)

print("ROW COUNT:", len(rows))
print("\nALL INVENTORY RECORDS:")
for i, row in enumerate(rows, 1):
    print(f"{i:03d}: " + " | ".join(f"{k}={v}" for k, v in row.items()))

print("\n" + "=" * 110)
print("NONSTANDARD GEOMETRY INSPECTION SCRIPT")
print("=" * 110)

if geometry_script.exists():
    lines = geometry_script.read_text(encoding="utf-8", errors="replace").splitlines()
    print("FILE:", geometry_script)
    print("LINE COUNT:", len(lines))
    for i, line in enumerate(lines, 1):
        print(f"{i:4d}: {line}")
else:
    print("SCRIPT NOT FOUND:", geometry_script)

print("\nINSPECTION COMPLETE — NO FILES MODIFIED")