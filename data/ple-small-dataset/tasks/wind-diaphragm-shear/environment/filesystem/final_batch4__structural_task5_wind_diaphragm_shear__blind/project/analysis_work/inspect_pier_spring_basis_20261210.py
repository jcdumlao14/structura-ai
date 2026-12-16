from pathlib import Path
import csv

from pypdf import PdfReader

task_root = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")
project = task_root / "project"
analysis = project / "analysis_work"

print("=" * 100)
print("PIER SPRING BASIS — SOURCE DOCUMENT REVIEW")
print("=" * 100)

pdf = project / "30_structural" / "EOR-NDDC-A2-S01_Structural_Design_Criteria_Rev2.pdf"
reader = PdfReader(str(pdf))

print("\n" + "=" * 100)
print("1. EOR REVISION 2 — COMPLETE PAGE 2")
print("=" * 100)
print(reader.pages[1].extract_text() or "[No extractable text]")

print("\n" + "=" * 100)
print("2. EOR REVISION 2 — PAGE 3 WALL / DIAPHRAGM REFERENCES")
print("=" * 100)
print(reader.pages[2].extract_text() or "[No extractable text]")

print("\n" + "=" * 100)
print("3. TASK INSTRUCTIONS — SPRING AND PIER REQUIREMENTS")
print("=" * 100)
task_file = task_root / "task.md"
lines = task_file.read_text(encoding="utf-8", errors="replace").splitlines()
terms = ("pier", "spring", "stiffness", "k_kip", "nearest node", "wall panel", "foundation")
matches = []
for i, line in enumerate(lines):
    if any(term.lower() in line.lower() for term in terms):
        start = max(0, i - 2)
        end = min(len(lines), i + 3)
        matches.append((start, end))

seen = set()
for start, end in matches:
    for i in range(start, end):
        if i not in seen:
            print(f"L{i+1}: {lines[i]}")
            seen.add(i)

print("\n" + "=" * 100)
print("4. PIER INVENTORY — ALL CURRENT ASSIGNED SPRING VALUES")
print("=" * 100)
inventory = project / "mesh" / "pier_inventory.csv"
if not inventory.exists():
    print(f"NOT FOUND: {inventory}")
else:
    with inventory.open("r", newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    print(f"File: {inventory}")
    print(f"Rows: {len(rows)}")
    if rows:
        print("Columns:", list(rows[0].keys()))
        for row in rows:
            print(
                " | ".join(
                    f"{key}={row.get(key, '')}"
                    for key in (
                        "pier_id", "panel", "line", "s0_ft", "s1_ft",
                        "width_ft", "thickness_in", "top_z_ft",
                        "k_kip_per_in", "embeds", "tiedown"
                    )
                    if key in row
                )
            )

print("\n" + "=" * 100)
print("5. OTHER PROJECT FILES THAT MAY DEFINE PIER OR SPRING STIFFNESS")
print("=" * 100)
for folder in (project / "30_structural", project / "mesh", analysis):
    if folder.exists():
        for path in sorted(folder.rglob("*")):
            if path.is_file() and any(word in path.name.lower() for word in ("pier", "spring", "panel", "wall")):
                print(path.relative_to(project))

print("\nREVIEW COMPLETE. NO FILES MODIFIED.")