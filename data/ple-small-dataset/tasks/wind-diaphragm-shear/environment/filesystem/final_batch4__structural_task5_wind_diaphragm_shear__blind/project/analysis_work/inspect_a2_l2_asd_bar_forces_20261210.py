import csv
from pathlib import Path
from collections import Counter

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
ANALYSIS = PROJECT / "analysis_work"
RUN_DIR = ANALYSIS / "A2_L2_D22_ASD_06W_20261210"
BAR_GEOMETRY = PROJECT / "mesh" / "bars" / "A2_L2_bar_elements.csv"

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        return reader.fieldnames, list(reader)

print("=" * 100)
print("1. L2 BAR GEOMETRY")
print("=" * 100)

if not BAR_GEOMETRY.is_file():
    raise FileNotFoundError(BAR_GEOMETRY)

geometry_fields, geometry_rows = read_csv(BAR_GEOMETRY)
print("File:", BAR_GEOMETRY)
print("Rows:", len(geometry_rows))
print("Columns:", geometry_fields)

if geometry_rows:
    for row in geometry_rows[:12]:
        print(row)

print("\nBar type counts:")
if "bar_type" in geometry_fields:
    print(Counter(r["bar_type"] for r in geometry_rows))

print("\nLine/type geometry summary:")
if all(k in geometry_fields for k in ("line_id", "bar_type", "length_ft")):
    groups = {}
    for r in geometry_rows:
        key = (r["line_id"], r["bar_type"])
        groups.setdefault(key, []).append(r)

    for (line, typ), rows in sorted(groups.items()):
        lengths = [float(r["length_ft"]) for r in rows]
        areas = sorted(set(r.get("area_in2", "") for r in rows))
        print(
            f"{line} | {typ} | count={len(rows)} | "
            f"length={min(lengths):.4f}..{max(lengths):.4f} ft | "
            f"areas={areas}"
        )

print("\n" + "=" * 100)
print("2. ASD BAR FORCE OUTPUT — ALL 12 SCENARIOS")
print("=" * 100)

scenarios = [f"W{i:02d}" for i in range(1, 13)]
all_force_rows = 0
first_fields = None

for scenario in scenarios:
    path = RUN_DIR / f"{scenario}_bar_forces.csv"
    if not path.is_file():
        raise FileNotFoundError(path)

    fields, rows = read_csv(path)
    if first_fields is None:
        first_fields = fields

    print(f"\n{scenario}: {len(rows)} force records")
    print("Columns:", fields)

    if scenario == "W01":
        print("First 12 records:")
        for row in rows[:12]:
            print(row)

    all_force_rows += len(rows)

    numeric_columns = []
    for field in fields:
        try:
            values = [float(r[field]) for r in rows if r.get(field, "") != ""]
            if values and len(values) == len(rows):
                numeric_columns.append((field, values))
        except (ValueError, TypeError):
            pass

    for field, values in numeric_columns:
        if any(token in field.lower() for token in ("force", "axial", "stress")):
            i_max = max(range(len(values)), key=lambda i: abs(values[i]))
            print(
                f"  {field}: min={min(values):.9f}, max={max(values):.9f}, "
                f"max_abs={abs(values[i_max]):.9f}, "
                f"record={rows[i_max]}"
            )

print("\n" + "=" * 100)
print("3. BAR ID / GEOMETRY MAPPING")
print("=" * 100)

if first_fields is None:
    raise RuntimeError("No force files were read.")

possible_ids = ("bar_id", "element_id", "member_id", "id")
geometry_id = next((x for x in possible_ids if x in geometry_fields), None)
force_id = next((x for x in possible_ids if x in first_fields), None)

print("Geometry ID field:", geometry_id)
print("Force ID field:", force_id)

if geometry_id and force_id:
    geometry_ids = {r[geometry_id] for r in geometry_rows}
    force_ids = set()

    for scenario in scenarios:
        _, rows = read_csv(RUN_DIR / f"{scenario}_bar_forces.csv")
        force_ids.update(r[force_id] for r in rows)

    print("Unique geometry IDs:", len(geometry_ids))
    print("Unique force IDs across scenarios:", len(force_ids))
    print("Force IDs absent from geometry:", len(force_ids - geometry_ids))
    print("Geometry IDs absent from force outputs:", len(geometry_ids - force_ids))

    if force_ids - geometry_ids:
        print("Unmatched force IDs:", sorted(force_ids - geometry_ids)[:30])
    if geometry_ids - force_ids:
        print("Unmatched geometry IDs:", sorted(geometry_ids - force_ids)[:30])
else:
    print("ID field names differ or are not obvious; use the printed headers and samples.")

print("\nTotal ASD bar force records across scenarios:", all_force_rows)
print("Inspection complete. No project files modified.")