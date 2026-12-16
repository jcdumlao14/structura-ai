import csv
from pathlib import Path

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
mesh = project / "mesh" / "supports"

for level in ("L1", "L2", "L3"):
    path = mesh / f"A2_{level}_pier_springs.csv"
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    print("\n" + "=" * 110)
    print(level, "— W-LINE PIER ATTACHMENTS")
    print("=" * 110)

    w_rows = [r for r in rows if r["line"].strip().upper() == "W"]
    print("Columns:", list(w_rows[0].keys()) if w_rows else "No W-line rows")

    for r in w_rows:
        if r["panel"] in ("W04", "W12") or r["pier_id"] in ("W04-L1", "W04-L2", "W12-L1", "W12-L2"):
            print(
                f"{r['pier_id']:10s} panel={r['panel']:5s} "
                f"node={r['node_id']:>5s} "
                f"node=({r.get('node_x_ft','?')},{r.get('node_y_ft','?')}) "
                f"axis={r['spring_axis']:>2s} "
                f"k={float(r['k_kip_per_in']):10.3f} "
                f"distance_ft={r.get('distance_ft','NOT PROVIDED')}"
            )

    print("\nAll W-line spring stiffnesses:")
    for r in w_rows:
        print(
            f"{r['pier_id']:10s} panel={r['panel']:5s} "
            f"k={float(r['k_kip_per_in']):10.3f} "
            f"distance_ft={r.get('distance_ft','NOT PROVIDED')}"
        )

print("\nREAD-ONLY ATTACHMENT INSPECTION COMPLETE. No files modified.")