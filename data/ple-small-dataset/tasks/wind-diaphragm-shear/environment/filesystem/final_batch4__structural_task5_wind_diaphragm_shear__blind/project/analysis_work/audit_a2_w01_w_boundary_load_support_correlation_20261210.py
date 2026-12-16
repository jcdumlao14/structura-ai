from pathlib import Path
import csv

task = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")
mesh = task / "project" / "mesh"
analysis = task / "project" / "analysis_work"
candidate = mesh / "loads" / "candidate_roof_reactions_20261209"

levels = {
    "L1": (mesh / "supports" / "A2_L1_pier_springs.csv",
           mesh / "A2_L1_nodes.csv",
           analysis / "A2_L1_D22_ASD_06W_CONVERGENCE_20261210"),
    "L2": (mesh / "supports" / "A2_L2_pier_springs.csv",
           mesh / "A2_L2_nodes.csv",
           analysis / "A2_L2_D22_ASD_06W_20261210"),
    "L3": (mesh / "supports" / "A2_L3_pier_springs.csv",
           mesh / "A2_L3_nodes.csv",
           analysis / "A2_L3_D22_ASD_06W_CONVERGENCE_20261210"),
}

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def find_load_file(level):
    matches = list(candidate.glob(f"A2_{level}_W01_roof_reaction_candidate.csv"))
    if len(matches) != 1:
        raise FileNotFoundError(
            f"Expected one W01 candidate load file for {level}; found {len(matches)}"
        )
    return matches[0]

def pick_column(fields, candidates):
    low = {f.lower(): f for f in fields}
    for c in candidates:
        if c.lower() in low:
            return low[c.lower()]
    return None

print("=" * 145)
print("W01 W-BOUNDARY LOAD / SUPPORT / DISPLACEMENT CORRELATION")
print("READ ONLY — NO INPUTS OR OUTPUTS MODIFIED")
print("=" * 145)

for level, (spring_path, node_path, outdir) in levels.items():
    print(f"\n{'='*145}\n{level}\n{'='*145}")

    springs = [
        r for r in read_csv(spring_path)
        if r["line"].upper() == "W"
    ]
    nodes = read_csv(node_path)
    disp = read_csv(outdir / "W01_nodal_displacements.csv")
    load_path = find_load_file(level)
    loads = read_csv(load_path)

    print(f"Load file: {load_path}")
    print(f"Load columns: {list(loads[0].keys()) if loads else []}")

    # Identify load columns without assuming a particular schema.
    load_fields = list(loads[0].keys()) if loads else []
    node_col = pick_column(load_fields, ["node_id", "node"])
    fx_col = pick_column(load_fields, ["Fx_kip", "fx_kip", "Fx", "fx", "load_x_kip"])
    fy_col = pick_column(load_fields, ["Fy_kip", "fy_kip", "Fy", "fy", "load_y_kip"])

    if node_col is None:
        print("ERROR: Could not identify node ID column in candidate load file.")
        continue

    load_by_node = {}
    for r in loads:
        nid = str(r[node_col])
        load_by_node[nid] = r

    node_by_id = {str(r["node_id"]): r for r in nodes}
    disp_by_id = {str(r["node_id"]): r for r in disp}

    spring_by_node = {}
    for r in springs:
        nid = str(r["node_id"])
        spring_by_node.setdefault(nid, []).append(r)

    boundary = []
    for nid, n in node_by_id.items():
        x = float(n["x_ft"])
        y = float(n["y_ft"])
        if abs(x) < 1e-8 and nid in disp_by_id:
            boundary.append((y, nid))
    boundary.sort()

    print(f"Boundary nodes: {len(boundary)}")
    print(f"W-line physical piers: {len(springs)}")
    print(f"Load rows: {len(loads)}")
    print(f"Identified load columns: node={node_col}, Fx={fx_col}, Fy={fy_col}")

    print("\nBOUNDARY NODE DETAIL")
    print(
        f"{'Y ft':>7} {'Node':>7} {'Ux in':>13} {'Support':>8} "
        f"{'Pier IDs':<22} {'k kip/in':>11} {'Fx kip':>12} {'Fy kip':>12}"
    )

    sum_fx = 0.0
    sum_fy = 0.0
    loaded_boundary_nodes = 0
    unsupported_large = 0

    for y, nid in boundary:
        u = float(disp_by_id[nid]["Ux_in"])
        attached = spring_by_node.get(nid, [])
        pier_ids = ",".join(r["pier_id"] for r in attached) or "-"
        k = sum(float(r["k_kip_per_in"]) for r in attached)

        lr = load_by_node.get(nid)
        fx = float(lr[fx_col]) if lr and fx_col else 0.0
        fy = float(lr[fy_col]) if lr and fy_col else 0.0

        if abs(fx) + abs(fy) > 1e-12:
            loaded_boundary_nodes += 1
        if not attached and abs(u) > 0.005:
            unsupported_large += 1

        sum_fx += fx
        sum_fy += fy

        print(
            f"{y:7.2f} {nid:>7} {u:13.7f} "
            f"{'YES' if attached else 'NO':>8} "
            f"{pier_ids:<22} {k:11.3f} {fx:12.7f} {fy:12.7f}"
        )

    print("\nBOUNDARY SUMMARY")
    print(f"Boundary nodes carrying nonzero load: {loaded_boundary_nodes}")
    print(f"Unsupported boundary nodes with |Ux| > 0.005 in: {unsupported_large}")
    print(f"Sum of displayed boundary Fx: {sum_fx:.12f} kip")
    print(f"Sum of displayed boundary Fy: {sum_fy:.12f} kip")

    print("\nSPRING-ATTACHMENT SUMMARY")
    print(f"Unique W spring nodes: {len(spring_by_node)}")
    print(f"Total W physical piers: {len(springs)}")
    print(f"Combined spring-node groups: {sum(1 for v in spring_by_node.values() if len(v)>1)}")

print("\nAUDIT COMPLETE — NO FILES MODIFIED")