from pathlib import Path
import csv
import re

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
mesh = project / "mesh"
analysis = project / "analysis_work"

print("=" * 100)
print("1. SUPPORT DIRECTORY FILE INVENTORY")
print("=" * 100)

support_dir = mesh / "supports"
for p in sorted(support_dir.glob("*")):
    if p.is_file():
        print(f"{p.name:55} {p.stat().st_size:>10,} bytes")

print("\n" + "=" * 100)
print("2. PIER / WALL / SUPPORT RELATED CSV INPUTS")
print("=" * 100)

terms = ("pier", "support", "wall", "spring", "panel")
files = []
for p in project.rglob("*.csv"):
    if "analysis_work" in p.parts:
        continue
    if any(t in p.name.lower() for t in terms):
        files.append(p)

for p in sorted(files):
    print(f"\nFILE: {p.relative_to(project)}")
    try:
        with p.open("r", newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            print("COLUMNS:", reader.fieldnames)
            for i, row in enumerate(reader):
                if i >= 5:
                    break
                print(row)
    except Exception as exc:
        print("READ ERROR:", exc)

print("\n" + "=" * 100)
print("3. PROJECT DOCUMENTATION: PIER HEIGHT / DRIFT / SPRING DEFINITIONS")
print("=" * 100)

patterns = re.compile(
    r"pier drift|h\s*/\s*400|spring stiffness|spring constant|"
    r"pier height|wall height|top elevation|embed|tiedown|"
    r"lateral stiffness|k_kip_per_in",
    re.I
)

for p in sorted(project.rglob("*")):
    if not p.is_file() or p.suffix.lower() not in (".md", ".txt", ".csv", ".json"):
        continue
    if "analysis_work" in p.parts:
        continue
    try:
        if p.stat().st_size > 5_000_000:
            continue
        lines = p.read_text(encoding="utf-8-sig", errors="replace").splitlines()
    except Exception:
        continue

    found = []
    for i, line in enumerate(lines):
        if patterns.search(line):
            found.append((i, line))

    if found:
        print(f"\nDOCUMENT: {p.relative_to(project)}")
        for i, line in found[:12]:
            print(f"L{i+1}: {line[:300]}")

print("\n" + "=" * 100)
print("4. EOR PDF: SECTION 8.3 AND ADJACENT TEXT")
print("=" * 100)

pdfs = list((project / "30_structural").glob("*Design*Criteria*.pdf"))
if pdfs:
    from pypdf import PdfReader
    reader = PdfReader(str(pdfs[0]))
    for page_num, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        lines = text.splitlines()
        for i, line in enumerate(lines):
            if re.search(r"8\.3|pier drift", line, re.I):
                print(f"\nPDF PAGE {page_num}")
                for j in range(max(0, i-4), min(len(lines), i+9)):
                    print(lines[j])
else:
    print("Design criteria PDF not found.")

print("\nInspection complete. No files modified.")
