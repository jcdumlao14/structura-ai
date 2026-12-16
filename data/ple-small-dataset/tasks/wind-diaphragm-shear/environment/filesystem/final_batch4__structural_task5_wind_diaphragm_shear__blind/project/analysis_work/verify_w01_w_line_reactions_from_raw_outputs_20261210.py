import csv
from pathlib import Path
from collections import defaultdict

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

def find_file(folder, exact_name):
    hits = list(folder.rglob(exact_name))
    return hits[0] if hits else None

print("=" * 112)
print("RAW W01 REACTION RECONSTRUCTION — READ ONLY")
print("=" * 112)

for level, folder in folders.items():
    print("\n" + "=" * 105)
    print(level)
    print("=" * 105)

    spring_path = find_file(folder, "W01_spring_reactions.csv")
    disp_path = find_file(folder, "W01_nodal_displacements.csv")
    support_path = project / "mesh" / "supports" / f"A2_{level}_pier_springs.csv"
    node_path = project / "mesh" / f"A2_{level}_nodes.csv"

    print("SPRING REACTION FILE:", spring_path)
    print("DISPLACEMENT FILE:", disp_path)
    print("SUPPORT FILE:", support_path)

    if not spring_path or not support_path or not node_path:
        print("Required file missing; skipping level.")
        continue

    agg_rows = read_csv(spring_path)
    support_rows = read_csv(support_path)
    node_rows = read_csv(node_path)

    print("\nAGGREGATED REACTION COLUMNS:", list(agg_rows[0].keys()) if agg_rows else [])
    print("SUPPORT COLUMNS:", list(support_rows[0].keys()) if support_rows else [])
    print("NODE COLUMNS:", list(node_rows[0].keys()) if node_rows else [])

    # Print all X-axis aggregate rows, which should represent W/E normal springs.
    xrows = [r for r in agg_rows if str(r.get("axis", "")).upper() == "X"]
    print("\nAGGREGATED X-AXIS REACTION ROWS:", len(xrows))
    for r in xrows:
        print(r)

    agg_sum = 0.0
    for r in xrows:
        try:
            agg_sum += float(r["reaction_kip"])
        except (KeyError, ValueError, TypeError):
            pass
    print("SUM OF ALL X-AXIS AGGREGATE REACTIONS:", f"{agg_sum:.12f} kip")

    # Filter original support records to the W line.
    w_supports = [
        r for r in support_rows
        if str(r.get("pier_id", "")).startswith("W")
    ]
    print("\nW-LINE SUPPORT RECORDS:", len(w_supports))
    for r in w_supports:
        print(r)

    if not disp_path:
        print("\nNodal displacement file not found by expected name.")
        print("Available displacement-like files:")
        for p in sorted(folder.rglob("*.csv")):
            if "displacement" in p.name.lower():
                print(" ", p.relative_to(folder))
        continue

    disp_rows = read_csv(disp_path)
    print("\nDISPLACEMENT COLUMNS:", list(disp_rows[0].keys()) if disp_rows else [])
    if disp_rows:
        print("FIRST DISPLACEMENT ROW:", disp_rows[0])

    # Find node id and X displacement columns without assuming exact capitalization.
    disp_fields = list(disp_rows[0].keys()) if disp_rows else []
    node_key = next((k for k in disp_fields if k.lower() == "node_id"), None)
    ux_key = next((k for k in disp_fields if k.lower() in ("ux_in", "ux", "u_x_in")), None)

    if not node_key or not ux_key:
        print("Could not identify node_id and Ux displacement columns.")
        continue

    ux_by_node = {str(r[node_key]): float(r[ux_key]) for r in disp_rows}

    # Reconstruct each W pier force as -k*Ux at its assigned mesh node.
    reconstructed = []
    missing_ux = []
    for s in w_supports:
        nid = str(s["node_id"])
        if nid not in ux_by_node:
            missing_ux.append((s["pier_id"], nid))
            continue
        k = float(s["k_kip_per_in"])
        ux = ux_by_node[nid]
        reaction = -k * ux
        reconstructed.append((s["pier_id"], nid, k, ux, reaction))

    print("\nINDIVIDUAL W-PIER RECONSTRUCTION:")
    for pid, nid, k, ux, reaction in reconstructed:
        print(
            f"{pid:10s} node={nid:>5s} k={k:10.6f} "
            f"Ux={ux: .12f} in reaction={reaction: .12f} kip"
        )

    reconstructed_sum = sum(v[4] for v in reconstructed)
    print("RECONSTRUCTED W-PIER COUNT:", len(reconstructed))
    print("MISSING DISPLACEMENTS:", missing_ux)
    print("SIGNED W-PIER REACTION SUM:", f"{reconstructed_sum:.12f} kip")
    print("ABSOLUTE W-PIER REACTION SUM:", f"{sum(abs(v[4]) for v in reconstructed):.12f} kip")
    print("X-AGGREGATE MIN/MAX:", 
          f"{min((float(r['reaction_kip']) for r in xrows), default=0):.12f}",
          f"{max((float(r['reaction_kip']) for r in xrows), default=0):.12f}")

    # Match W pier support nodes to the aggregated rows.
    agg_by_node = {
        (str(r["node_id"]), str(r["axis"]).upper()): float(r["reaction_kip"])
        for r in agg_rows
    }
    grouped = defaultdict(float)
    for pid, nid, k, ux, reaction in reconstructed:
        grouped[nid] += reaction

    print("\nW-LINE NODE GROUP RECONCILIATION:")
    for nid, calc in sorted(grouped.items(), key=lambda x: int(x[0])):
        exported = agg_by_node.get((nid, "X"))
        print(
            f"node={nid:>5s} reconstructed={calc: .12f} "
            f"exported={exported if exported is not None else 'MISSING'}"
        )

    print("\nREACTION SUM COMPARISON:")
    print("W-line individual signed sum:", f"{reconstructed_sum:.12f}")
    print("All X-axis aggregate signed sum:", f"{agg_sum:.12f}")
    print("Difference:", f"{reconstructed_sum - agg_sum:.12f}")

print("\nAUDIT COMPLETE — NO FILES MODIFIED")