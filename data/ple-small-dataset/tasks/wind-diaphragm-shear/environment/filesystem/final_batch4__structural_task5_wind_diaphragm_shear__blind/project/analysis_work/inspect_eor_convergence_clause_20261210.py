from pathlib import Path
from pypdf import PdfReader

pdf = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\30_structural\EOR-NDDC-A2-S01_Structural_Design_Criteria_Rev2.pdf")

reader = PdfReader(str(pdf))
print(f"PDF: {pdf.name}")
print(f"Pages: {len(reader.pages)}")

terms = ("9.7", "convergence", "wall reaction", "mesh refinement")
hits = []

for page_no, page in enumerate(reader.pages, start=1):
    text = page.extract_text() or ""
    lower = text.lower()
    if any(term in lower for term in terms):
        hits.append((page_no, text))

for page_no, text in hits:
    print("\n" + "=" * 100)
    print(f"PAGE {page_no}")
    print("=" * 100)
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if any(term in line.lower() for term in terms):
            start = max(0, i - 8)
            end = min(len(lines), i + 14)
            for j in range(start, end):
                print(f"{j+1:4}: {lines[j]}")
            print("-" * 60)

if not hits:
    print("No matching text extracted. PDF may require page-image inspection.")