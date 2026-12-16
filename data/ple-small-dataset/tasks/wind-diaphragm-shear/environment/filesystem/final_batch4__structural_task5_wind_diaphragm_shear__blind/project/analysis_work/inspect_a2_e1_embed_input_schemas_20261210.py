import csv
from pathlib import Path
from collections import defaultdict

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
ANALYSIS = PROJECT / "analysis_work"

FILES = [
    ANALYSIS / "L2_ASD_pier_reaction_allocation_detail_20261210.csv",
    ANALYSIS / "L2_ASD_panel_roof_reaction_envelope_20261210.csv",
    ANALYSIS / "L2_ASD_pier_reaction_allocation_report_20261210.txt",
    ANALYSIS / "A2_L2_D22_ASD_06W_20261210" / "A2_L2_pier_springs.csv",
    PROJECT / "wind_panel_band_asd_W01-W08.csv",
]

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

for path in FILES:
    print("\n" + "=" * 100)
    print("FILE:", path)
    print("=" * 100)
    if not path.exists():
        print("MISSING")
        continue

    if path.suffix.lower() == ".txt":
        print(path.read_text(encoding="utf-8", errors="replace")[:10000])
        continue

    rows = read_csv(path)
    print("Rows:", len(rows))
    print("Columns:", list(rows[0].keys()) if rows else [])
    for r in rows[:4]:
        print(r)

print("\n" + "=" * 100)
print("CURRENT PANEL LENGTH INVENTORY")
print("=" * 100)

wind_path = PROJECT / "wind_panel_band_asd_W01-W08.csv"
wind_rows = read_csv(wind_path)
panels = {}

for r in wind_rows:
    p = r["panel"]
    a = float(r["station_start_ft"])
    b = float(r["station_end_ft"])
    item = (r["line"], a, b)
    if p in panels and panels[p] != item:
        raise ValueError(f"Inconsistent geometry for {p}: {panels[p]} vs {item}")
    panels[p] = item

print("Unique panels:", len(panels))
for line in sorted({v[0] for v in panels.values()}):
    line_panels = [(p, v[1], v[2], v[2]-v[1]) for p, v in panels.items() if v[0] == line]
    line_panels.sort(key=lambda x: x[1])
    print("\nLINE", line, "panels", len(line_panels))
    for p, a, b, length in line_panels:
        print(f"{p:8s} {a:8.2f} to {b:8.2f} ft | length {length:6.2f} ft")

print("\nREAD-ONLY SCHEMA AND GEOMETRY INSPECTION COMPLETE.")