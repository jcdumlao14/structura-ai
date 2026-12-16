import csv
from pathlib import Path

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

print("=" * 100)
print("1. WIND PANEL BAND DATA — PROJECT ROOT")
print("=" * 100)

for name in ("wind_panel_band_asd_W01-W08.csv", "wind_wall_line_asd_W01-W08.csv"):
    path = PROJECT / name
    print("\nFILE:", path)
    if not path.exists():
        print("MISSING")
        continue

    rows = read_csv(path)
    print("Rows:", len(rows))
    print("Columns:", list(rows[0].keys()) if rows else [])

    if rows:
        for r in rows[:5]:
            print(r)

        panel_key = next(
            (k for k in rows[0] if k.lower() in ("panel", "panel_id", "panel_mark")),
            None
        )
        if panel_key:
            print("\nUnique panel count:", len({r[panel_key] for r in rows}))
            for target in ("S07", "N110", "N202", "E05", "W05", "E204"):
                matches = [r for r in rows if r[panel_key] == target]
                print(f"\n{target}: {len(matches)} records")
                for r in matches[:8]:
                    print(r)

print("\n" + "=" * 100)
print("2. PRECAST SCHEDULE WORKBOOK — SHEETS AND CONTENT")
print("=" * 100)

try:
    from openpyxl import load_workbook
except Exception as e:
    print("openpyxl unavailable:", repr(e))
else:
    path = PROJECT / "10_drawings" / "precast" / "PC-S01_Precast_Panel_Schedule_2024.xlsx"
    print("\nFILE:", path)
    if path.exists():
        wb = load_workbook(path, read_only=True, data_only=True)
        print("Sheets:", wb.sheetnames)
        for ws in wb.worksheets:
            print("\nSHEET:", ws.title, "dimensions:", ws.max_row, "x", ws.max_column)
            for row in ws.iter_rows(min_row=1, max_row=min(ws.max_row, 18), values_only=True):
                print(row)
    else:
        print("MISSING")

print("\n" + "=" * 100)
print("3. CURRENT PRECAST ELEVATION DRAWING — DXF ENTITY / TEXT INVENTORY")
print("=" * 100)

dxf = PROJECT / "10_drawings" / "precast" / "PC-S02_Precast_Panel_Elevations_Rev2.dxf"
print("FILE:", dxf)

if dxf.exists():
    try:
        import ezdxf
        doc = ezdxf.readfile(dxf)
        msp = doc.modelspace()
        print("DXF version:", doc.dxfversion)
        print("Entities:", len(msp))
        print("Layers:", sorted({e.dxf.layer for e in msp}))
        print("\nText entities:")
        count = 0
        for e in msp:
            if e.dxftype() in ("TEXT", "MTEXT"):
                if e.dxftype() == "TEXT":
                    value = e.dxf.text
                else:
                    value = e.text
                print(e.dxftype(), repr(value[:250]))
                count += 1
                if count >= 100:
                    print("Text output capped at 100 entities.")
                    break
    except Exception as e:
        print("DXF inspection unavailable:", repr(e))
else:
    print("MISSING")

print("\n" + "=" * 100)
print("4. OTHER CURRENT PANEL / PRECAST SOURCE FILES")
print("=" * 100)

for folder in (
    PROJECT / "10_drawings" / "precast",
    PROJECT / "10_drawings" / "architectural",
    PROJECT / "30_structural",
):
    if folder.exists():
        for p in sorted(folder.iterdir()):
            if p.is_file():
                print(p.relative_to(PROJECT), "|", p.stat().st_size, "bytes")

print("\nREAD-ONLY INSPECTION COMPLETE. NO FILES MODIFIED.")