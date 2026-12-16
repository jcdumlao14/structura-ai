from pathlib import Path
import re

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
SKIP_DIRS = {"analysis_work", ".git", ".venv", "__pycache__"}
EXTS = {".csv", ".txt", ".json", ".md", ".yaml", ".yml", ".xlsx"}
VALUES = ("23.144", "557.643")
NAME_TERMS = ("pier", "spring", "support", "wall", "foundation", "panel", "mesh", "stiff")

files = []
for p in PROJECT.rglob("*"):
    if p.is_file() and p.suffix.lower() in EXTS:
        if not any(part in SKIP_DIRS for part in p.parts):
            files.append(p)

print("=" * 100)
print("EXACT PIER STIFFNESS VALUE SEARCH")
print("=" * 100)
print(f"Files scanned: {len(files)}")
print("\n--- FILES WITH RELEVANT NAMES ---")
for p in files:
    if any(t in p.name.lower() for t in NAME_TERMS):
        print(p.relative_to(PROJECT))

print("\n--- EXACT NUMERIC VALUE MATCHES ---")
total = 0

for p in files:
    try:
        if p.suffix.lower() == ".xlsx":
            from openpyxl import load_workbook
            wb = load_workbook(p, read_only=True, data_only=True)
            for ws in wb.worksheets:
                for row_num, row in enumerate(ws.iter_rows(values_only=True), 1):
                    vals = ["" if v is None else str(v) for v in row]
                    line = " | ".join(vals)
                    if any(re.search(r"(?<![0-9])" + re.escape(v) + r"(?![0-9])", line) for v in VALUES):
                        print(f"\nFILE: {p.relative_to(PROJECT)} | SHEET: {ws.title} | ROW: {row_num}")
                        print(line[:1500])
                        total += 1
            wb.close()
        else:
            with p.open("r", encoding="utf-8-sig", errors="replace") as f:
                for line_num, line in enumerate(f, 1):
                    if any(re.search(r"(?<![0-9])" + re.escape(v) + r"(?![0-9])", line) for v in VALUES):
                        print(f"\nFILE: {p.relative_to(PROJECT)} | LINE: {line_num}")
                        print(line.rstrip()[:1500])
                        total += 1
    except Exception as e:
        print(f"READ ERROR: {p.relative_to(PROJECT)}: {e}")

print("\n" + "=" * 100)
print(f"TOTAL EXACT VALUE MATCHES: {total}")
print("READ-ONLY SEARCH COMPLETE. NO FILES MODIFIED.")