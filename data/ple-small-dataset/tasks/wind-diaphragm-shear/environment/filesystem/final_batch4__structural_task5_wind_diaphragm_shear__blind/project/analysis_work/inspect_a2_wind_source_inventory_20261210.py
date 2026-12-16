import csv
import hashlib
from pathlib import Path

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def inspect_csv(path):
    print("\n" + "-" * 110)
    print("FILE:", path.relative_to(PROJECT))
    print("SIZE:", path.stat().st_size, "bytes")
    print("SHA256:", sha256(path))

    try:
        with path.open("r", newline="", encoding="utf-8-sig") as f:
            reader = csv.DictReader(f)
            print("COLUMNS:", reader.fieldnames)
            for i, row in enumerate(reader):
                if i >= 3:
                    break
                print(f"ROW {i+1}:", row)
    except Exception as exc:
        print("CSV READ ERROR:", repr(exc))

print("=" * 110)
print("A2 WIND SOURCE INVENTORY — READ ONLY")
print("=" * 110)

print("\n1. EXPECTED WIND FILES — SEARCH ENTIRE PROJECT")
expected_names = {
    "wind_panel_band_asd_W01-W08.csv",
    "wind_wall_line_asd_W01-W08.csv",
}

found_expected = []
for path in PROJECT.rglob("*.csv"):
    if path.name.lower() in {x.lower() for x in expected_names}:
        found_expected.append(path)

if not found_expected:
    print("Neither expected generated wind file was found anywhere under project.")
else:
    for path in sorted(found_expected):
        inspect_csv(path)

print("\n2. WIND / PRESSURE / COEFFICIENT CSV INVENTORY")
matches = []
for path in PROJECT.rglob("*.csv"):
    name = path.name.lower()
    if any(token in name for token in (
        "wind", "pressure", "cp_", "coefficient",
        "roof_reaction", "panel_band", "wall_line"
    )):
        matches.append(path)

for path in sorted(matches):
    print(f"{path.relative_to(PROJECT)} | {path.stat().st_size:,} bytes")

print("\n3. PRIMARY WIND COEFFICIENT SOURCE")
cp_path = PROJECT / "40_wind" / "WT-2026-07_Cp_by_azimuth.csv"
if cp_path.exists():
    inspect_csv(cp_path)
else:
    print("NOT FOUND:", cp_path)

print("\n4. WIND SOURCE DOCUMENTS")
for folder_name in ("40_wind", "30_structural", "00_admin"):
    folder = PROJECT / folder_name
    print(f"\n[{folder_name}]")
    if folder.exists():
        for path in sorted(folder.iterdir()):
            if path.is_file():
                print(f"{path.name} | {path.stat().st_size:,} bytes")

print("\n5. CANDIDATE LOAD FILES")
for folder_name in (
    "mesh/loads/candidate_roof_reactions_20261209",
    "mesh/loads/candidate_torsional_roof_reactions_20261210",
):
    folder = PROJECT / folder_name
    print(f"\n[{folder_name}]")
    if not folder.exists():
        print("FOLDER NOT FOUND")
        continue
    files = sorted(folder.glob("*.csv"))
    print("CSV COUNT:", len(files))
    for path in files:
        print(f"{path.name} | {path.stat().st_size:,} bytes")

print("\n" + "=" * 110)
print("READ-ONLY INVENTORY COMPLETE — NO PROJECT INPUTS MODIFIED")
print("=" * 110)