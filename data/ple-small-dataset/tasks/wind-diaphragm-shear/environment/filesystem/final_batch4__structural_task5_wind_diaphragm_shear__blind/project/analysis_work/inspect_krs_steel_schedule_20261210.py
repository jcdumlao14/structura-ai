from pathlib import Path
import csv
import re

root = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
analysis = root / "analysis_work"
trial = analysis / "A2_L2_D22_36_4_2_trial_20261210"

print("=" * 100)
print("1. LOCATE ORIGINAL KRS-CH AND KRS-CN DOCUMENTS")
print("=" * 100)

matches = []
for p in root.rglob("*"):
    if not p.is_file():
        continue
    if "analysis_work" in p.parts:
        continue
    name = p.name.lower()
    if "krs-ch" in name or "krs_cn" in name or "krs-cn" in name or "chord" in name or "connection vendor" in name:
        matches.append(p)

for p in sorted(matches):
    print(f"{p.relative_to(root)} | {p.suffix} | {p.stat().st_size:,} bytes")

print("\n" + "=" * 100)
print("2. EXTRACT STEEL SCHEDULE / CONNECTION DOCUMENT CONTENT")
print("=" * 100)

for p in sorted(matches):
    suffix = p.suffix.lower()
    print(f"\n--- FILE: {p.relative_to(root)} ---")
    try:
        if suffix == ".csv":
            with p.open("r", newline="", encoding="utf-8-sig") as f:
                rows = list(csv.reader(f))
            print("Rows:", len(rows))
            for row in rows[:100]:
                print(" | ".join(row))
        elif suffix in (".xlsx", ".xlsm"):
            from openpyxl import load_workbook
            wb = load_workbook(p, data_only=True, read_only=True)
            for ws in wb.worksheets:
                print(f"\nSHEET: {ws.title} | rows={ws.max_row} cols={ws.max_column}")
                for row in ws.iter_rows(values_only=True):
                    vals = ["" if v is None else str(v) for v in row]
                    if any(vals):
                        print(" | ".join(vals))
        elif suffix == ".pdf":
            from pypdf import PdfReader
            reader = PdfReader(str(p))
            for i, page in enumerate(reader.pages, 1):
                print(f"\nPAGE {i}")
                print((page.extract_text() or "")[:12000])
        elif suffix == ".docx":
            from docx import Document
            doc = Document(p)
            for para in doc.paragraphs:
                if para.text.strip():
                    print(para.text)
            for ti, table in enumerate(doc.tables, 1):
                print(f"\nTABLE {ti}")
                for row in table.rows:
                    print(" | ".join(cell.text.replace("\n", " / ") for cell in row.cells))
        elif suffix in (".txt", ".md"):
            print(p.read_text(encoding="utf-8", errors="replace")[:20000])
        else:
            print("Unsupported format for automatic extraction; file located.")
    except Exception as e:
        print("EXTRACTION ERROR:", repr(e))

print("\n" + "=" * 100)
print("3. LOAD-FACTOR AND MODEL BASIS METADATA")
print("=" * 100)

for p in sorted(trial.rglob("*")):
    if not p.is_file():
        continue
    if p.suffix.lower() not in (".json", ".csv", ".txt"):
        continue
    if any(term in p.name.lower() for term in ("metadata", "summary", "manifest", "config")):
        print(f"\nFILE: {p.relative_to(trial)}")
        content = p.read_text(encoding="utf-8-sig", errors="replace")
        print(content[:12000])

print("\n" + "=" * 100)
print("4. BAR FORCE FILE SCHEMA AND SIGN CONVENTION")
print("=" * 100)

force_files = sorted(trial.rglob("*bar*force*.csv"))
print("Files:", len(force_files))

for p in force_files[:3]:
    with p.open("r", newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    print(f"\nFILE: {p.relative_to(trial)}")
    print("Rows:", len(rows))
    if rows:
        print("Columns:", list(rows[0].keys()))
        for r in rows[:5]:
            print(r)

print("\nInspection complete. No original project files modified.")
