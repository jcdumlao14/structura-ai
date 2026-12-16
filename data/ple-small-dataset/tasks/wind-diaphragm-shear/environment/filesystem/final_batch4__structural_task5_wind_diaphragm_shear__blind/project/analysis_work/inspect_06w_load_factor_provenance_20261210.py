from pathlib import Path
import csv
import re

task = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")
project = task / "project"
analysis = project / "analysis_work"
loads = project / "mesh" / "loads"

print("=" * 100)
print("1. SEARCH LOAD-GENERATION AND AUDIT SCRIPTS")
print("=" * 100)

patterns = [
    re.compile(r"candidate_roof_reactions", re.I),
    re.compile(r"0\.6\s*\*?\s*W|0\.6W|0\.60", re.I),
    re.compile(r"strength.level|ASD|load.factor|factored", re.I),
]

for base in [analysis, project / "mesh"]:
    for p in sorted(base.rglob("*.py")):
        if "backups" in p.parts:
            continue
        try:
            lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception:
            continue
        hits = []
        for i, line in enumerate(lines):
            if patterns[0].search(line) or patterns[1].search(line):
                hits.append(i)
        if hits:
            print(f"\nFILE: {p.relative_to(project)}")
            shown = set()
            for i in hits[:18]:
                for j in range(max(0, i-2), min(len(lines), i+3)):
                    if j not in shown:
                        print(f"{j+1:5}: {lines[j]}")
                        shown.add(j)
                print("  ...")

print("\n" + "=" * 100)
print("2. CANDIDATE LOAD FILE SCHEMA AND SAMPLE ROWS")
print("=" * 100)

folders = [
    loads / "candidate_roof_reactions_20261209",
    loads / "candidate_torsional_roof_reactions_20261210",
]

for folder in folders:
    print(f"\nFOLDER: {folder}")
    if not folder.exists():
        print("NOT FOUND")
        continue
    files = sorted(folder.glob("*.csv"))
    print("CSV count:", len(files))
    for p in files[:4]:
        with p.open("r", newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            rows = [next(reader, None) for _ in range(3)]
            print(f"\nFILE: {p.name}")
            print("Columns:", reader.fieldnames)
            for r in rows:
                if r:
                    print(r)

print("\n" + "=" * 100)
print("3. SEARCH CANDIDATE LOAD AUDIT / MANIFEST FILES")
print("=" * 100)

for p in sorted(analysis.rglob("*")):
    if not p.is_file() or p.suffix.lower() not in (".csv", ".json", ".txt", ".md"):
        continue
    name = p.name.lower()
    if not any(s in name for s in ("candidate", "wind_load", "load_audit", "gross_area", "global_resultant")):
        continue
    try:
        content = p.read_text(encoding="utf-8-sig", errors="replace")
    except Exception:
        continue
    matches = []
    for i, line in enumerate(content.splitlines()):
        if re.search(r"0\.6|0\.60|factor|strength|ASD|load basis|load_basis|qh|pressure", line, re.I):
            matches.append((i+1, line))
    if matches:
        print(f"\nFILE: {p.relative_to(project)}")
        for lineno, line in matches[:30]:
            print(f"{lineno}: {line[:400]}")

print("\n" + "=" * 100)
print("4. EOR SECTION 3.3 EXACT TEXT")
print("=" * 100)

pdf = project / "30_structural" / "EOR-NDDC-A2-S01_Structural_Design_Criteria_Rev2.pdf"
if pdf.exists():
    from pypdf import PdfReader
    reader = PdfReader(str(pdf))
    for i, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        if "3.3" in text or "0.6W" in text:
            print(f"\nPAGE {i}")
            lines = text.splitlines()
            for j, line in enumerate(lines):
                if "3.3" in line or "0.6W" in line:
                    for k in range(max(0, j-2), min(len(lines), j+4)):
                        print(lines[k])

print("\nInspection complete. No project inputs modified.")
