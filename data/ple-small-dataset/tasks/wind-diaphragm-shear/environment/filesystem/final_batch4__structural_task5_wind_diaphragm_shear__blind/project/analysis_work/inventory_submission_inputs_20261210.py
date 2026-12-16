from pathlib import Path
from openpyxl import load_workbook

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")

print("=" * 100)
print("SUBMISSION INPUT INVENTORY — READ ONLY")
print("=" * 100)

roots = [
    PROJECT / "analysis_work",
    PROJECT / "mesh",
    PROJECT / "70_procurement",
]

keywords = (
    "l1", "l2", "l3", "asd", "convergence", "reaction",
    "shear", "chord", "pier", "spring", "deck", "cost",
    "candidate", "displacement", "drift", "bar", "element"
)

for root in roots:
    print(f"\n--- {root.relative_to(PROJECT)} ---")
    if not root.exists():
        print("NOT FOUND")
        continue

    files = [
        p for p in root.rglob("*")
        if p.is_file()
        and p.suffix.lower() in (".csv", ".xlsx", ".json", ".txt", ".md", ".pdf")
        and any(k in p.name.lower() for k in keywords)
    ]

    for p in sorted(files):
        print(f"{p.relative_to(PROJECT)} | {p.stat().st_size:,} bytes")

manual = PROJECT / "70_procurement" / "CDS-B36_Diaphragm_Design_Manual.xlsx"
if manual.exists():
    print("\n" + "=" * 100)
    print("DIAPHRAGM DESIGN MANUAL — SHEETS AND HEADERS")
    print("=" * 100)
    wb = load_workbook(manual, read_only=True, data_only=True)
    for ws in wb.worksheets:
        print(f"\nSHEET: {ws.title} | rows={ws.max_row} cols={ws.max_column}")
        for row in ws.iter_rows(min_row=1, max_row=min(ws.max_row, 8), values_only=True):
            print(" | ".join("" if v is None else str(v) for v in row))
    wb.close()

print("\nINVENTORY COMPLETE — NO FILES MODIFIED")