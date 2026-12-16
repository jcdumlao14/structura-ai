from pathlib import Path
import re

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
analysis = project / "analysis_work"
pdf_path = project / "30_structural" / "EOR-NDDC-A2-S01_Structural_Design_Criteria_Rev2.pdf"
solver_path = analysis / "solve_a2_l2_d22_trial_20261210.py"
task_path = project.parent / "task.md"

print("=" * 100)
print("1. EXACT EOR PDF TEXT: SECTIONS 8.2 AND 8.3")
print("=" * 100)

try:
    from pypdf import PdfReader
except Exception as exc:
    raise SystemExit(f"Cannot import existing pypdf dependency: {exc}")

reader = PdfReader(str(pdf_path))
print(f"PDF: {pdf_path.name}")
print(f"Pages: {len(reader.pages)}")

matches = []
for page_num, page in enumerate(reader.pages, start=1):
    text = page.extract_text() or ""
    if re.search(r"\b8\.2\b|\b8\.3\b", text):
        matches.append((page_num, text))

if not matches:
    print("No direct 8.2/8.3 heading match in extracted text.")
    for page_num, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        if re.search(r"relative diaphragm|pier drift|h\s*/\s*400|0\.55", text, re.I):
            matches.append((page_num, text))

for page_num, text in matches:
    print(f"\n--- PDF PAGE {page_num} ---")
    lines = text.splitlines()
    for i, line in enumerate(lines):
        if re.search(r"\b8\.2\b|\b8\.3\b|relative diaphragm|pier drift|h\s*/\s*400|0\.55", line, re.I):
            lo = max(0, i - 3)
            hi = min(len(lines), i + 7)
            for j in range(lo, hi):
                print(f"{j+1:4}: {lines[j]}")
            print()

print("\n" + "=" * 100)
print("2. TASK REQUIREMENTS AROUND DRIFT AND DEFLECTION")
print("=" * 100)

if task_path.exists():
    lines = task_path.read_text(encoding="utf-8", errors="replace").splitlines()
    for i, line in enumerate(lines):
        if re.search(r"drift|deflection|relative|0\.55|400", line, re.I):
            lo = max(0, i - 3)
            hi = min(len(lines), i + 5)
            print(f"\nTask.md lines {lo+1}-{hi}:")
            for j in range(lo, hi):
                print(f"{j+1:4}: {lines[j]}")
else:
    print("task.md not found.")

print("\n" + "=" * 100)
print("3. SOLVER INPUT, NODE MAPPING, SUPPORT AND DISPLACEMENT SECTIONS")
print("=" * 100)

src = solver_path.read_text(encoding="utf-8").splitlines()
terms = (
    "coords_ft", "id_to_index", "node_id", "spring_axis",
    "combined_k", "dofs", "u =", "spring_reactions",
    "element_data", "bar_data", "write_csv"
)

selected = set()
for i, line in enumerate(src):
    if any(term in line for term in terms):
        for j in range(max(0, i-2), min(len(src), i+4)):
            selected.add(j)

last = -2
for j in sorted(selected):
    if j > last + 1:
        print("...")
    print(f"{j+1:5}: {src[j]}")
    last = j

print("\nInspection complete. No project or solver files modified.")
