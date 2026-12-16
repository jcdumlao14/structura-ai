from pathlib import Path
import csv
from collections import defaultdict

path = Path(r"C:\Users\kambar\Documents\structura-ai-workspace\structura-ai\pier_inventory.csv")

with path.open("r", encoding="utf-8-sig", newline="") as f:
    rows = list(csv.DictReader(f))

standard = 557.643

print("=" * 110)
print("ALL NONSTANDARD PIER GEOMETRIES")
print("=" * 110)
print("Columns: pier, panel, line, extent, width, thickness, top, k, midpoint")

for r in rows:
    k = float(r["k_kip_per_in"])
    if abs(k - standard) > 0.001:
        print(
            f'{r["pier_id"]:12s} | {r["panel"]:5s} | {r["line"]:3s} | '
            f'{float(r["s0_ft"]):7.2f} to {float(r["s1_ft"]):7.2f} ft | '
            f'width={float(r["width_ft"]):6.2f} ft | '
            f't={float(r["thickness_in"]):5.2f} in | '
            f'top={float(r["top_z_ft"]):5.2f} ft | '
            f'k={k:10.3f} kip/in | '
            f'mid=({float(r["mid_x_ft"]):7.2f},{float(r["mid_y_ft"]):7.2f})'
        )

print("\n" + "=" * 110)
print("GROUPED GEOMETRY / STIFFNESS")
print("=" * 110)

groups = defaultdict(list)
for r in rows:
    key = (
        float(r["width_ft"]),
        float(r["thickness_in"]),
        float(r["top_z_ft"]),
        float(r["k_kip_per_in"])
    )
    groups[key].append(r["pier_id"])

for (width, thickness, top, k), ids in sorted(groups.items()):
    print(
        f"width={width:6.2f} ft | thickness={thickness:5.2f} in | "
        f"top={top:5.2f} ft | k={k:10.3f} kip/in | "
        f"count={len(ids):2d} | {', '.join(ids)}"
    )

print("\nREAD-ONLY INSPECTION COMPLETE. NO FILES MODIFIED.")