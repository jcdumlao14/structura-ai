import csv
from pathlib import Path

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
analysis = project / "analysis_work"
levels = {
    "L1": analysis / "A2_L1_D22_ASD_06W_CONVERGENCE_20261210",
    "L2": analysis / "A2_L2_D22_ASD_06W_20261210",
    "L3": analysis / "A2_L3_D22_ASD_06W_CONVERGENCE_20261210",
}

for level, output in levels.items():
    print("\n" + "=" * 90)
    print(level)
    print("=" * 90)

    disp_path = output / "W01_nodal_displacements.csv"
    pier_path = project / "mesh" / "supports" / f"A2_{level}_pier_springs.csv"

    if not disp_path.exists():
        print("MISSING:", disp_path)
        continue
    if not pier_path.exists():
        print("MISSING:", pier_path)
        continue

    with disp_path.open(newline="", encoding="utf-8-sig") as f:
        dr = csv.DictReader(f)
        print("Displacement columns:", dr.fieldnames)
        first_disp = next(dr, None)
        print("First displacement row:", first_disp)

    with pier_path.open(newline="", encoding="utf-8-sig") as f:
        pr = list(csv.DictReader(f))

    w_piers = [p for p in pr if p["line"].strip().upper() == "W"]
    print("Total pier rows:", len(pr))
    print("W-line pier count:", len(w_piers))
    print("W-line spring axes:", sorted(set(p["spring_axis"] for p in w_piers)))
    for p in w_piers[:5]:
        print({
            "pier_id": p.get("pier_id"),
            "panel": p.get("panel"),
            "line": p.get("line"),
            "node_id": p.get("node_id"),
            "axis": p.get("spring_axis"),
            "k": p.get("k_kip_per_in"),
        })

print("\nINSPECTION ONLY. No files modified.")