import csv
from pathlib import Path
from collections import Counter, defaultdict
from openpyxl import load_workbook

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
MESH = PROJECT / "mesh"

print("=" * 100)
print("1. PROJECT FILE DISCOVERY: SECTION SCHEDULES AND BAR ASSIGNMENTS")
print("=" * 100)

matches = []
for p in PROJECT.rglob("*"):
    if not p.is_file():
        continue
    name = p.name.lower()
    if any(k in name for k in (
        "krs-ch", "chord", "collector", "bar_schedule",
        "bar_section", "member_schedule", "steel_section"
    )):
        matches.append(p)

for p in sorted(matches):
    print(f"{p.relative_to(PROJECT)} | {p.stat().st_size:,} bytes")

print("\n" + "=" * 100)
print("2. BAR ELEMENT GEOMETRY AND PLACEHOLDER AUDIT")
print("=" * 100)

for level in ("L1", "L2", "L3"):
    path = MESH / "bars" / f"A2_{level}_bar_elements.csv"
    if not path.exists():
        print(f"\nMISSING: {path}")
        continue

    with path.open("r", newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    print(f"\n{level}: {len(rows)} bars")
    print("Columns:", list(rows[0]) if rows else [])

    type_counts = Counter(r.get("bar_type", "") for r in rows)
    print("Bar types:", dict(type_counts))

    line_groups = defaultdict(list)
    for r in rows:
        line_groups[(r.get("line_id", ""), r.get("bar_type", ""))].append(r)

    for (line, typ), group in sorted(line_groups.items()):
        lengths = [float(r["length_ft"]) for r in group]
        areas = sorted(set(r.get("area_in2", "") for r in group))
        print(
            f"  line={line:5s} type={typ:18s} count={len(group):4d} "
            f"length_ft={min(lengths):.3f}..{max(lengths):.3f} "
            f"area_values={areas}"
        )

    if level == "L2":
        print("\nL2 representative records:")
        for r in rows[:12]:
            print(" ", r)

print("\n" + "=" * 100)
print("3. CHORD/COLLECTOR SCHEDULE WORKBOOK")
print("=" * 100)

workbooks = [
    p for p in PROJECT.rglob("*.xlsx")
    if "KRS-CH" in p.name.upper()
]
if not workbooks:
    print("KRS-CH workbook not found.")
else:
    for path in workbooks:
        print(f"\nWORKBOOK: {path.relative_to(PROJECT)}")
        wb = load_workbook(path, data_only=True, read_only=True)
        print("Sheets:", wb.sheetnames)

        for ws in wb.worksheets:
            print(f"\nSHEET: {ws.title} | rows={ws.max_row} cols={ws.max_column}")
            for row in ws.iter_rows(values_only=True):
                vals = [v for v in row]
                if any(v is not None for v in vals):
                    print("  " + " | ".join("" if v is None else str(v) for v in vals))

print("\n" + "=" * 100)
print("4. OTHER SPREADSHEETS WITH POSSIBLE BAR ASSIGNMENTS")
print("=" * 100)

for path in sorted(PROJECT.rglob("*.xlsx")):
    if "KRS-CH" in path.name.upper():
        continue
    try:
        wb = load_workbook(path, data_only=True, read_only=True)
        relevant_sheets = []
        for ws in wb.worksheets:
            title = ws.title.lower()
            if any(k in title for k in ("chord", "collector", "bar", "steel", "schedule")):
                relevant_sheets.append((ws.title, ws.max_row, ws.max_column))
        if relevant_sheets:
            print(f"{path.relative_to(PROJECT)}: {relevant_sheets}")
    except Exception as exc:
        print(f"Could not inspect {path.name}: {exc}")

print("\nREAD-ONLY BAR SECTION AUDIT COMPLETE. NO PROJECT INPUTS WERE MODIFIED.")
