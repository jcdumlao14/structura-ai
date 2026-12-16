from pathlib import Path
from pypdf import PdfReader

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")

print("=" * 100)
print("COMPLETE WIND PRESSURE BASIS EXTRACTION")
print("READ ONLY — NO PROJECT FILES MODIFIED")
print("=" * 100)

pdfs = sorted(PROJECT.rglob("*.pdf"))
print("\nPDF inventory:")
for p in pdfs:
    print(p.relative_to(PROJECT))

targets = []
for p in pdfs:
    name = p.name.lower()
    if any(term in name for term in ("wt-2026-07", "ahj", "wind", "structural_criteria")):
        targets.append(p)

for path in targets:
    print("\n" + "=" * 100)
    print("DOCUMENT:", path.relative_to(PROJECT))
    print("=" * 100)

    try:
        reader = PdfReader(str(path))
        print("Pages:", len(reader.pages))
        for i, page in enumerate(reader.pages, 1):
            print(f"\n--- PAGE {i} ---")
            print(page.extract_text() or "[NO EXTRACTABLE TEXT]")
    except Exception as e:
        print("EXTRACTION ERROR:", repr(e))

print("\nEXTRACTION COMPLETE — NO FILES MODIFIED")