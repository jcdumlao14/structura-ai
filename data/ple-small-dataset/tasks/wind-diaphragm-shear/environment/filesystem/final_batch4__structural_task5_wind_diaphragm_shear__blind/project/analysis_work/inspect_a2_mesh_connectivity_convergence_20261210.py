from pathlib import Path
import csv
import math

mesh = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\mesh")

print("=" * 110)
print("A2 MESH FILE INVENTORY — READ ONLY")
print("=" * 110)

for level in ("L1", "L2", "L3"):
    print("\n" + "=" * 100)
    print(level)
    print("=" * 100)

    candidates = sorted(
        p for p in mesh.rglob("*.csv")
        if f"A2_{level}_" in p.name
        and "load" not in str(p).lower()
        and "reaction" not in p.name.lower()
    )

    for path in candidates:
        try:
            with path.open("r", newline="", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                headers = reader.fieldnames or []
                rows = list(reader)

            print(f"\nFILE: {path.relative_to(mesh)}")
            print(f"Rows: {len(rows)}")
            print("Columns:", ", ".join(headers))

            if not rows:
                continue

            print("First row:", rows[0])

            lower = {h.lower(): h for h in headers}

            # Report common connectivity and geometry fields.
            node_fields = [
                h for h in headers
                if "node" in h.lower()
            ]
            coordinate_fields = [
                h for h in headers
                if any(s in h.lower() for s in ("x_ft", "y_ft", "xi_ft", "yi_ft", "xj_ft", "yj_ft"))
            ]

            if node_fields:
                print("Connectivity fields:", node_fields)

            if coordinate_fields:
                print("Coordinate fields:", coordinate_fields)

            # Numeric element area/length statistics, where available.
            for h in headers:
                hl = h.lower()
                if any(s in hl for s in ("area", "length", "size", "h_ft")):
                    vals = []
                    for row in rows:
                        try:
                            v = float(row[h])
                            if math.isfinite(v):
                                vals.append(v)
                        except (ValueError, TypeError):
                            pass
                    if vals:
                        print(
                            f"{h}: min={min(vals):.8g}, "
                            f"max={max(vals):.8g}, "
                            f"unique={len(set(vals))}"
                        )

        except Exception as e:
            print(f"\nREAD ERROR: {path}: {type(e).__name__}: {e}")

print("\n" + "=" * 110)
print("MESH INVENTORY COMPLETE — NO SOURCE FILES MODIFIED")
print("=" * 110)