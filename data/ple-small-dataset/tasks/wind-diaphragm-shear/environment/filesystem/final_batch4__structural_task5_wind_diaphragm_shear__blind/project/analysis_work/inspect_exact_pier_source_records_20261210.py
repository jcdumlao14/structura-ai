from pathlib import Path
import csv

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
TARGETS = {"E06", "W04", "W05", "W11", "W12"}
SKIP = {"analysis_work", ".git", ".venv", "__pycache__"}

def read_csv(p):
    with p.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

print("=" * 100)
print("EXACT PIER SOURCE RECORD INSPECTION")
print("=" * 100)

# A. Actual support file schemas and complete target records.
for level in ("L1", "L2", "L3"):
    p = PROJECT / "mesh" / "supports" / f"A2_{level}_pier_springs.csv"
    print(f"\n--- {level} PIER SPRING FILE ---")
    if not p.exists():
        print("MISSING:", p)
        continue

    rows = read_csv(p)
    print("HEADERS:", list(rows[0].keys()) if rows else "EMPTY")
    for r in rows:
        values = {str(v).strip() for v in r.values() if v is not None}
        if values.intersection(TARGETS):
            print(" | ".join(f"{k}={v}" for k, v in r.items()))

# B. Inventory all potential original structural schedules.
print("\n--- POTENTIAL ORIGINAL STRUCTURAL SCHEDULES ---")
for p in sorted(PROJECT.rglob("*")):
    if not p.is_file() or any(part in SKIP for part in p.parts):
        continue
    if p.suffix.lower() not in {".csv", ".xlsx", ".xls", ".pdf", ".docx"}:
        continue
    name = p.name.lower()
    if any(term in name for term in (
        "pier", "spring", "precast", "panel", "support",
        "schedule", "foundation", "structural", "criteria"
    )):
        print(p.relative_to(PROJECT))

# C. CSV exact field matching. Exclude wind load files explicitly.
print("\n--- EXACT CSV FIELD MATCHES ---")
csv_matches = 0
for p in sorted(PROJECT.rglob("*.csv")):
    if any(part in SKIP for part in p.parts):
        continue
    if "wind_panel_band" in p.name.lower() or "wind_wall_line" in p.name.lower():
        continue
    try:
        rows = read_csv(p)
        if not rows:
            continue
        for row_num, r in enumerate(rows, 2):
            exact_fields = [
                (k, str(v).strip())
                for k, v in r.items()
                if str(v or "").strip().upper() in TARGETS
            ]
            if exact_fields:
                print(f"\nFILE: {p.relative_to(PROJECT)} | ROW: {row_num}")
                print("EXACT FIELDS:", exact_fields)
                print("RECORD:", " | ".join(f"{k}={v}" for k, v in r.items()))
                csv_matches += 1
    except Exception as e:
        print(f"CSV READ ERROR: {p.relative_to(PROJECT)}: {e}")

print("Exact CSV matching rows:", csv_matches)

# D. Excel exact cell matching.
print("\n--- EXACT EXCEL CELL MATCHES ---")
xlsx_matches = 0
try:
    from openpyxl import load_workbook
    for p in sorted(PROJECT.rglob("*.xlsx")):
        if any(part in SKIP for part in p.parts):
            continue
        try:
            wb = load_workbook(p, read_only=True, data_only=True)
            for ws in wb.worksheets:
                for row_num, vals in enumerate(ws.iter_rows(values_only=True), 1):
                    row = ["" if v is None else str(v).strip() for v in vals]
                    exact = [(i + 1, v) for i, v in enumerate(row) if v.upper() in TARGETS]
                    if exact:
                        print(f"\nFILE: {p.relative_to(PROJECT)} | SHEET: {ws.title} | ROW: {row_num}")
                        print("EXACT CELLS:", exact)
                        print("ROW:", " | ".join(row))
                        xlsx_matches += 1
            wb.close()
        except Exception as e:
            print(f"XLSX READ ERROR: {p.relative_to(PROJECT)}: {e}")
except ImportError:
    print("openpyxl unavailable; Excel files were not inspected.")

print("Exact Excel matching rows:", xlsx_matches)
print("\nREAD-ONLY INSPECTION COMPLETE. NO FILES MODIFIED.")