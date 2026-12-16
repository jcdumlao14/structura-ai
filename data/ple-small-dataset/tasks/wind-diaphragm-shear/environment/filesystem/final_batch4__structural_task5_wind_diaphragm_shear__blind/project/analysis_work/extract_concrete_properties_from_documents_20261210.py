from pathlib import Path
import re

ROOT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")

terms = re.compile(
    r"concrete|compressive strength|modulus of elasticity|"
    r"elastic modulus|f.?c|psi|ksi|precast|wall panel|"
    r"reinforcement|material properties",
    re.I
)

skip = {".venv", ".git", "__pycache__", "node_modules"}
extensions = {".pdf", ".docx", ".xlsx"}

def extract_pdf(path):
    from pypdf import PdfReader
    reader = PdfReader(str(path))
    return [(f"PAGE {i+1}", page.extract_text() or "") for i, page in enumerate(reader.pages)]

def extract_docx(path):
    from docx import Document
    doc = Document(str(path))
    result = [("BODY", "\n".join(p.text for p in doc.paragraphs))]
    for ti, table in enumerate(doc.tables, 1):
        result.append((f"TABLE {ti}", "\n".join(
            " | ".join(cell.text for cell in row.cells)
            for row in table.rows
        )))
    return result

def extract_xlsx(path):
    from openpyxl import load_workbook
    wb = load_workbook(path, read_only=True, data_only=True)
    result = []
    for ws in wb.worksheets:
        for rownum, row in enumerate(ws.iter_rows(values_only=True), 1):
            values = [str(v) for v in row if v is not None]
            if values:
                result.append((f"SHEET {ws.title} ROW {rownum}", " | ".join(values)))
    wb.close()
    return result

print("=" * 100)
print("ENGINEERING DOCUMENT MATERIAL PROPERTY EXTRACTION")
print("=" * 100)

files = [
    p for p in ROOT.rglob("*")
    if p.is_file()
    and p.suffix.lower() in extensions
    and not any(part in skip for part in p.parts)
]

print("Documents found:", len(files))

for path in sorted(files):
    try:
        if path.suffix.lower() == ".pdf":
            sections = extract_pdf(path)
        elif path.suffix.lower() == ".docx":
            sections = extract_docx(path)
        else:
            sections = extract_xlsx(path)
    except Exception as e:
        print(f"\nUNREADABLE: {path}\n  {type(e).__name__}: {e}")
        continue

    matches = []
    for label, content in sections:
        lines = content.splitlines()
        for i, line in enumerate(lines):
            if terms.search(line):
                matches.append((label, i+1, line.strip()))

    if matches:
        print(f"\nFILE: {path.relative_to(ROOT)}")
        for label, lineno, line in matches[:45]:
            print(f"  [{label}, extracted line {lineno}] {line[:500]}")
        if len(matches) > 45:
            print(f"  ... {len(matches)-45} more matches omitted")

print("\nDOCUMENT EXTRACTION COMPLETE. NO FILES MODIFIED.")