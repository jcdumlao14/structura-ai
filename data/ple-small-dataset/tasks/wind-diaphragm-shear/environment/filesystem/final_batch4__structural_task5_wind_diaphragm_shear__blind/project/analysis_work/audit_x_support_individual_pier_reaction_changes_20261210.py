import csv
from pathlib import Path

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
analysis = project / "analysis_work"

folders = {
    "L1": analysis / "A2_L1_D22_ASD_06W_CONVERGENCE_20261210",
    "L2": analysis / "A2_L2_D22_ASD_06W_20261210",
    "L3": analysis / "A2_L3_D22_ASD_06W_CONVERGENCE_20261210",
}

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

results = {}

for level, folder in folders.items():
    support_path = project / "mesh" / "supports" / f"A2_{level}_pier_springs.csv"
    disp_path = folder / "W01_nodal_displacements.csv"

    supports = read_csv(support_path)
    disps = read_csv(disp_path)
    ux = {str(r["node_id"]): float(r["Ux_in"]) for r in disps}
    uy = {str(r["node_id"]): float(r["Uy_in"]) for r in disps}

    level_results = {}
    for s in supports:
        axis = str(s["spring_axis"]).upper()
        nid = str(s["node_id"])
        k = float(s["k_kip_per_in"])
        u = ux[nid] if axis == "X" else uy[nid]
        reaction = -k * u
        level_results[str(s["pier_id"])] = {
            "line": str(s["line"]),
            "axis": axis,
            "node": nid,
            "k": k,
            "distance": float(s["distance_ft"]),
            "reaction": reaction,
            "displacement": u,
        }
    results[level] = level_results

print("=" * 112)
print("INDIVIDUAL X-AXIS PIER REACTION CHANGE — W01 — READ ONLY")
print("=" * 112)

for line in ("W", "E", "E2"):
    common = sorted(
        pid for pid, r in results["L1"].items()
        if r["line"] == line and r["axis"] == "X"
    )
    print("\n" + "=" * 105)
    print(f"LINE {line} | {len(common)} PIERS")
    print("=" * 105)
    print(
        f"{'PIER':<12}{'k':>10}{'L1 reaction':>15}"
        f"{'L2 reaction':>15}{'L3 reaction':>15}"
        f"{'L2-L3 delta':>15}{'L2 dist':>10}{'L3 dist':>10}"
    )

    changes = []
    for pid in common:
        a = results["L1"][pid]
        b = results["L2"][pid]
        c = results["L3"][pid]
        delta = c["reaction"] - b["reaction"]
        changes.append((abs(delta), pid, a, b, c, delta))

    for _, pid, a, b, c, delta in sorted(changes, reverse=True):
        print(
            f"{pid:<12}{c['k']:>10.3f}"
            f"{a['reaction']:>15.6f}"
            f"{b['reaction']:>15.6f}"
            f"{c['reaction']:>15.6f}"
            f"{delta:>15.6f}"
            f"{b['distance']:>10.2f}"
            f"{c['distance']:>10.2f}"
        )

    print("\nLINE TOTALS:")
    for level in ("L1", "L2", "L3"):
        total = sum(
            r["reaction"] for r in results[level].values()
            if r["line"] == line and r["axis"] == "X"
        )
        print(f"{level}: {total:.9f} kip")

    print("SUM ABSOLUTE INDIVIDUAL L2-L3 CHANGES:",
          f"{sum(abs(x[5]) for x in changes):.9f} kip")

    print("NET L2-L3 LINE CHANGE:",
          f"{sum(x[5] for x in changes):.9f} kip")

print("\n" + "=" * 112)
print("SUPPORT GEOMETRY CONSISTENCY")
print("=" * 112)

for pid in sorted(results["L1"]):
    a = results["L1"][pid]
    b = results["L2"][pid]
    c = results["L3"][pid]
    if a["line"] in ("W", "E", "E2") and a["axis"] == "X":
        if abs(a["k"] - b["k"]) > 1e-9 or abs(a["k"] - c["k"]) > 1e-9:
            print("STIFFNESS CHANGE:", pid, a["k"], b["k"], c["k"])
        if a["line"] != b["line"] or a["line"] != c["line"]:
            print("LINE ASSIGNMENT CHANGE:", pid)
        if abs(a["distance"] - b["distance"]) > 1e-9 or abs(a["distance"] - c["distance"]) > 1e-9:
            print("ATTACHMENT DISTANCE CHANGES:", pid,
                  a["distance"], b["distance"], c["distance"])

print("\nAUDIT COMPLETE — NO FILES MODIFIED")