from pathlib import Path
import csv
import re

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
SKIP_DIRS = {"analysis_work", ".git", ".venv", "__pycache__"}
EXTS = {".csv", ".txt", ".json", ".md", ".yaml", ".yml", ".xlsx"}

tokens = ("W04", "W12", "23.144", "557.643")
name_terms = ("pier", "spring", "support", "wall", "foundation", "panel", "stiff")

files = []
for p in PROJECT.rglob("*"):
    if not p.is_file() or p.suffix.lower() not in EXTS:
        continue
    if any(part in SKIP_DIRS for part in p.parts):
        continue
    files.append(p)

print("=" * 100)
print("W04 / W12 ORIGINAL PIER STIFFNESS SOURCE TRACE")
print("=" * 100)
print(f"Project files scanned: {len(files)}")

named = [p for p in files if any(term in p.name.lower() for term in name_terms)]
print("\n--- RELEVANT INPUT FILE INVENTORY ---")
for p in named:
    print(f"{p.relative_to(PROJECT)}")

print("\n--- MATCHING CONTENT ---")
total = 0
for p in files:
    try:
        if p.suffix.lower() == ".xlsx":
            try:
                from openpyxl import load_workbook
                wb = load_workbook(p, read_only=True, data_only=True)
                for ws in wb.worksheets:
                    for row_num, row in enumerate(ws.iter_rows(values_only=True), 1):
                        vals = ["" if v is None else str(v) for v in row]
                        line = " | ".join(vals)
                        if any(t.lower() in line.lower() for t in tokens):
                            print(f"\nFILE: {p.relative_to(PROJECT)} | SHEET: {ws.title} | ROW: {row_num}")
                            print(line[:1200])
                            total += 1
                wb.close()
            except Exception as e:
                print(f"XLSX READ ERROR: {p.relative_to(PROJECT)}: {e}")
            continue

        with p.open("r", encoding="utf-8-sig", errors="replace") as f:
            for line_num, line in enumerate(f, 1):
                if any(t.lower() in line.lower() for t in tokens):
                    print(f"\nFILE: {p.relative_to(PROJECT)} | LINE: {line_num}")
                    print(line.rstrip()[:1200])
                    total += 1
                    if total >= 250:
                        print("\nMATCH DISPLAY LIMIT REACHED.")
                        raise SystemExit(0)
    except (OSError, UnicodeError) as e:
        print(f"READ ERROR: {p.relative_to(PROJECT)}: {e}")

print("\n" + "=" * 100)
print(f"TOTAL MATCHING ROWS/LINES: {total}")
print("READ-ONLY TRACE COMPLETE. NO PROJECT INPUTS MODIFIED.")