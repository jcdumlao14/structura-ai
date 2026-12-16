from pathlib import Path
import re

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")

TERMS = (
    "33.1513", "33.8693", "34.9525",
    "velocity pressure", "qh", "qp",
    "kz", "kzt", "exposure c",
    "115 mph", "115mph", "0.00256",
    "900 ft", "900 feet",
)

print("=" * 108)
print("WIND-STUDY PRESSURE BASIS SOURCE INSPECTION")
print("READ ONLY — NO PROJECT INPUTS MODIFIED")
print("=" * 108)

files = []
for p in PROJECT.rglob("*"):
    if not p.is_file():
        continue
    name = p.name.lower()
    if "wind" in name or "wt-2026-07" in name or "topographic" in name:
        if p.suffix.lower() in (".pdf", ".txt", ".md", ".csv", ".xlsx"):
            files.append(p)

print("\nRelevant named documents:", len(files))
for p in files:
    print(" ", p.relative_to(PROJECT))

try:
    from pypdf import PdfReader
except Exception as e:
    PdfReader = None
    print("\nPDF reader unavailable:", repr(e))

try:
    import openpyxl
except Exception as e:
    openpyxl = None
    print("\nExcel reader unavailable:", repr(e))

for path in files:
    suffix = path.suffix.lower()
    print("\n" + "-" * 108)
    print("FILE:", path.relative_to(PROJECT))

    if suffix == ".pdf":
        if PdfReader is None:
            print("Skipped: pypdf unavailable.")
            continue
        try:
            reader = PdfReader(str(path))
            print("Pages:", len(reader.pages))
            hits = 0
            for page_no, page in enumerate(reader.pages, 1):
                text = page.extract_text() or ""
                lines = text.splitlines()
                for i, line in enumerate(lines):
                    low = line.lower()
                    if any(term in low for term in TERMS):
                        lo = max(0, i-2)
                        hi = min(len(lines), i+3)
                        print(f"\n[PAGE {page_no}]")
                        for j in range(lo, hi):
                            print(" ", lines[j][:300])
                        hits += 1
            print("Matching text locations:", hits)
        except Exception as e:
            print("PDF extraction error:", repr(e))

    elif suffix == ".xlsx":
        if openpyxl is None:
            print("Skipped: openpyxl unavailable.")
            continue
        try:
            wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
            hits = 0
            for ws in wb.worksheets:
                for row in ws.iter_rows():
                    values = [c.value for c in row]
                    joined = " | ".join(str(v) for v in values if v is not None)
                    if joined and any(t in joined.lower() for t in TERMS):
                        print(f"[SHEET {ws.title}] {joined[:500]}")
                        hits += 1
            print("Matching rows:", hits)
            wb.close()
        except Exception as e:
            print("Workbook extraction error:", repr(e))

    else:
        try:
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            hits = 0
            for i, line in enumerate(text.splitlines(), 1):
                if any(t in line.lower() for t in TERMS):
                    print(f"[LINE {i}] {line[:500]}")
                    hits += 1
            print("Matching lines:", hits)
        except Exception as e:
            print("Text extraction error:", repr(e))

print("\nSOURCE INSPECTION COMPLETE — NO FILES MODIFIED")