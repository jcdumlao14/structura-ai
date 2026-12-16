import csv
from pathlib import Path

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
ANALYSIS = PROJECT / "analysis_work"

targets = {
    "S07", "N110", "N202", "E05", "W05", "E204"
}

files = [
    ANALYSIS / "wind_panel_band_asd_W01-W08.csv",
    ANALYSIS / "wind_wall_line_asd_W01-W08.csv",
]

def read(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

for path in files:
    print("\n" + "=" * 100)
    print("FILE:", path)
    print("=" * 100)

    if not path.exists():
        print("MISSING")
        continue

    rows = read(path)
    print("Rows:", len(rows))
    print("Columns:", list(rows[0].keys()) if rows else [])

    if not rows:
        continue

    panel_key = next((k for k in rows[0] if k.lower() in ("panel", "panel_id", "panel_mark")), None)

    if panel_key:
        print("\nTarget panel records:")
        for r in rows:
            if r[panel_key] in targets:
                print(r)

        print("\nTarget panel column value summary:")
        for panel in sorted(targets):
            matches = [r for r in rows if r[panel_key] == panel]
            print(panel, "records=", len(matches))
            if matches:
                for k in matches[0]:
                    vals = sorted({r[k] for r in matches})
                    if len(vals) <= 12:
                        print(" ", k, vals)
    else:
        print("\nNo obvious panel identifier column found.")

print("\n" + "=" * 100)
print("2. PIER RECORDS FOR GOVERNING PANELS")
print("=" * 100)

pier_file = PROJECT / "mesh" / "supports" / "A2_L2_pier_springs.csv"
piers = read(pier_file)

for panel in sorted(targets):
    matches = [r for r in piers if r["panel"] == panel]
    print("\nPANEL:", panel, "pier rows:", len(matches))
    for r in matches:
        print(r)

print("\n" + "=" * 100)
print("3. PROJECT FILES WITH PANEL / ELEVATION / WALL GEOMETRY NAMES")
print("=" * 100)

for p in sorted(PROJECT.rglob("*")):
    if not p.is_file():
        continue
    name = p.name.lower()
    if any(t in name for t in ("panel", "elevation", "wall_geometry", "wall_schedule")):
        print(p.relative_to(PROJECT), "|", p.stat().st_size, "bytes")

print("\nREAD-ONLY INSPECTION COMPLETE.")