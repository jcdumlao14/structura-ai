import csv
import math
import json
import traceback
from pathlib import Path
from collections import defaultdict

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
MESH = PROJECT / "mesh"
LOADS = MESH / "loads"
DIRECT = LOADS / "candidate_roof_reactions_20261209"
TORSION = LOADS / "candidate_torsional_roof_reactions_20261210"
OUT = PROJECT / "analysis_work" / "A2_L1_D22_ASD_FACTOR1_CONVERGENCE_20261210"
ASD_W_FACTOR = 1.0

LEVEL = "L1"
TRIAL_SECTION = "PL6x1/2"
TRIAL_AREA_IN2 = 3.0
STEEL_E_KSI = 29000.0

def read_csv(path):
    if not path.exists():
        raise FileNotFoundError(path)
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

def num(row, key):
    return float(row[key])

def q4_B(xy, xi, eta):
    dN_nat = 0.25 * np.array([
        [-(1-eta), -(1-xi)],
        [ (1-eta), -(1+xi)],
        [ (1+eta),  (1+xi)],
        [-(1+eta),  (1-xi)]
    ], dtype=float)
    J = dN_nat.T @ xy
    detJ = float(np.linalg.det(J))
    if detJ <= 0:
        raise ValueError(f"Non-positive Q4 Jacobian determinant: {detJ}")
    dN_xy = dN_nat @ np.linalg.inv(J)
    B = np.zeros((3, 8), dtype=float)
    for a in range(4):
        dx, dy = dN_xy[a]
        B[0, 2*a] = dx
        B[1, 2*a+1] = dy
        B[2, 2*a] = dy
        B[2, 2*a+1] = dx
    return B, detJ

def add_element_matrix(rows, cols, vals, dofs, ke):
    for a, da in enumerate(dofs):
        for b, db in enumerate(dofs):
            value = ke[a, b]
            if value != 0.0:
                rows.append(int(da))
                cols.append(int(db))
                vals.append(float(value))

def main():
    OUT.mkdir(parents=True, exist_ok=False)

    print("=" * 100)
    print("A2 PRELIMINARY FINITE-ELEMENT SOLVER")
    print("=" * 100)
    print("Mesh:", LEVEL)
    print("Trial steel:", TRIAL_SECTION, f"A={TRIAL_AREA_IN2:.3f} in^2")
    print("Trial deck: D22-36/4-2 in all 12 zones (preliminary only)")
    print("All original project inputs remain read-only.")

    # ------------------------------------------------------------
    # 1. Read mesh geometry and element properties
    # ------------------------------------------------------------
    node_rows = read_csv(MESH / f"A2_{LEVEL}_nodes.csv")
    q4_rows = read_csv(MESH / f"A2_{LEVEL}_q4_connectivity.csv")
    prop_rows = read_csv(MESH / f"A2_{LEVEL}_element_properties.csv")
    bar_rows = read_csv(MESH / "bars" / f"A2_{LEVEL}_bar_elements.csv")
    spring_rows = read_csv(MESH / "supports" / f"A2_{LEVEL}_combined_springs.csv")

    node_ids = np.array([int(r["node_id"]) for r in node_rows], dtype=int)
    coords_ft = np.array([[num(r, "x_ft"), num(r, "y_ft")] for r in node_rows])
    coords_in = coords_ft * 12.0
    id_to_index = {int(n): i for i, n in enumerate(node_ids)}

    if len(id_to_index) != len(node_ids):
        raise ValueError("Duplicate node IDs detected.")

    if len(q4_rows) != len(prop_rows):
        raise ValueError("Q4 connectivity/property row count mismatch.")

    prop_by_id = {int(r["element_id"]): r for r in prop_rows}
    if len(prop_by_id) != len(prop_rows):
        raise ValueError("Duplicate element property IDs.")

    print(f"Nodes: {len(node_rows)}")
    print(f"Q4 elements: {len(q4_rows)}")
    print(f"Bar elements: {len(bar_rows)}")
    print(f"Combined support springs: {len(spring_rows)}")

    # ------------------------------------------------------------
    # 2. Select trial deck properties: maximum Gprime per zone
    # ------------------------------------------------------------
    deck_candidates = read_csv(PROJECT / "deck_zone_candidates.csv")
    required_deck_cols = {
        "zone", "deck_type", "ASD_shear_allowable_plf",
        "Gprime_kip_per_in", "installed_cost_per_sf"
    }
    if not deck_candidates:
        raise ValueError("Deck candidate catalogue is empty.")
    if not required_deck_cols.issubset(deck_candidates[0].keys()):
        raise ValueError(
            f"Unexpected deck catalogue columns: {list(deck_candidates[0].keys())}"
        )

    by_zone = defaultdict(list)
    for r in deck_candidates:
        by_zone[r["zone"]].append(r)

    selected_deck = {}
    for zone, options in by_zone.items():
        selected = next(
            (r for r in options if r["deck_type"] == "D22-36/4-2"),
            None
        )
        if selected is None:
            raise ValueError(
                f"D22-36/4-2 is missing for zone {zone}"
            )
        selected_deck[zone] = selected

    zones_in_mesh = sorted(set(r["zone"] for r in q4_rows))
    missing_zones = sorted(set(zones_in_mesh) - set(selected_deck))
    if missing_zones:
        raise ValueError(f"No deck candidate for mesh zones: {missing_zones}")

    deck_log = []
    for zone in zones_in_mesh:
        r = selected_deck[zone]
        deck_log.append({
            "zone": zone,
            "trial_deck_code": r["deck_type"],
            "Gprime_kip_per_in": num(r, "Gprime_kip_per_in"),
            "ASD_shear_allowable_plf": num(r, "ASD_shear_allowable_plf"),
            "installed_cost_per_sf": num(r, "installed_cost_per_sf"),
            "selection_basis": "D22-36/4-2_uniform_trial_not_final_design"
        })
    write_csv(
        OUT / "trial_deck_by_zone.csv",
        deck_log,
        list(deck_log[0].keys())
    )

    print("\nTrial deck assignment:")
    for r in deck_log:
        print(
            f"  {r['zone']}: {r['trial_deck_code']} "
            f"G'={r['Gprime_kip_per_in']:.3f} kip/in"
        )

    # ------------------------------------------------------------
    # 3. Assemble Q4 membrane stiffness
    # ------------------------------------------------------------
    ndof = 2 * len(node_ids)
    K_rows, K_cols, K_vals = [], [], []
    g = 1.0 / math.sqrt(3.0)
    gauss = [(-g, -g), (g, -g), (g, g), (-g, g)]

    element_data = []
    for r in q4_rows:
        eid = int(r["element_id"])
        prop = prop_by_id[eid]
        ns_ids = [int(r[f"n{i}"]) for i in range(1, 5)]
        try:
            ns = [id_to_index[n] for n in ns_ids]
        except KeyError as exc:
            raise ValueError(f"Element {eid} references unknown node {exc}")

        xy = coords_in[ns]
        dofs = [d for n in ns for d in (2*n, 2*n+1)]
        EAx = num(prop, "EAx_kip_per_ft") / 12.0
        EAy = num(prop, "EAy_kip_per_ft") / 12.0
        zone = r["zone"]
        Gprime = num(selected_deck[zone], "Gprime_kip_per_in")
        D = np.diag([EAx, EAy, Gprime])

        ke = np.zeros((8, 8), dtype=float)
        for xi, eta in gauss:
            B, detJ = q4_B(xy, xi, eta)
            ke += B.T @ D @ B * detJ

        add_element_matrix(K_rows, K_cols, K_vals, dofs, ke)
        element_data.append({
            "element_id": eid,
            "node_indices": ns,
            "dofs": dofs,
            "xy": xy,
            "zone": zone,
            "Gprime": Gprime
        })

    # ------------------------------------------------------------
    # 4. Assemble two-node chord/collector bars
    # ------------------------------------------------------------
    bar_data = []
    for r in bar_rows:
        n1_id, n2_id = int(r["node_i"]), int(r["node_j"])
        if n1_id not in id_to_index or n2_id not in id_to_index:
            raise ValueError(f"Bar {r['bar_id']} references unknown node.")

        n1, n2 = id_to_index[n1_id], id_to_index[n2_id]
        delta = coords_in[n2] - coords_in[n1]
        length = float(np.linalg.norm(delta))
        if length <= 0:
            raise ValueError(f"Zero-length bar: {r['bar_id']}")
        c, s = delta / length
        area = TRIAL_AREA_IN2
        E = float(r.get("steel_E_ksi") or STEEL_E_KSI)
        k = E * area / length
        ke = k * np.array([
            [ c*c, c*s, -c*c, -c*s],
            [ c*s, s*s, -c*s, -s*s],
            [-c*c,-c*s,  c*c,  c*s],
            [-c*s,-s*s,  c*s,  s*s]
        ], dtype=float)
        dofs = [2*n1, 2*n1+1, 2*n2, 2*n2+1]
        add_element_matrix(K_rows, K_cols, K_vals, dofs, ke)
        bar_data.append({
            "bar_id": r["bar_id"],
            "line_id": r["line_id"],
            "bar_type": r["bar_type"],
            "n1": n1,
            "n2": n2,
            "dofs": dofs,
            "c": c,
            "s": s,
            "length_in": length,
            "area_in2": area,
            "E_ksi": E
        })

    # ------------------------------------------------------------
    # 5. Assemble combined pier springs (do not double count)
    # ------------------------------------------------------------
    springs = []
    for r in spring_rows:
        node_id = int(r["node_id"])
        if node_id not in id_to_index:
            raise ValueError(f"Spring references unknown node {node_id}")
        axis = r["spring_axis"].upper()
        direction = 0 if axis == "X" else 1 if axis == "Y" else None
        if direction is None:
            raise ValueError(f"Unknown spring axis: {axis}")
        node_index = id_to_index[node_id]
        dof = 2 * node_index + direction
        k = num(r, "combined_k_kip_per_in")
        if k <= 0:
            raise ValueError(f"Non-positive spring stiffness at node {node_id}")
        K_rows.append(dof)
        K_cols.append(dof)
        K_vals.append(k)
        springs.append({
            "node_id": node_id,
            "node_index": node_index,
            "axis": axis,
            "dof": dof,
            "k": k,
            "pier_count": int(r["pier_count"])
        })

    K = coo_matrix((K_vals, (K_rows, K_cols)), shape=(ndof, ndof)).tocsr()
    print(f"\nStiffness matrix: {K.shape[0]} x {K.shape[1]}")
    print(f"Nonzero entries: {K.nnz:,}")

    # ------------------------------------------------------------
    # 6. Solve all 12 candidate load cases
    # ------------------------------------------------------------
    scenario_summaries = []
    all_scenarios = [f"W{i:02d}" for i in range(1, 13)]

    for scenario in all_scenarios:
        if int(scenario[1:]) <= 8:
            load_path = DIRECT / f"A2_{LEVEL}_{scenario}_roof_reaction_candidate.csv"
        else:
            load_path = TORSION / f"A2_{LEVEL}_{scenario}_torsional_roof_reaction_candidate.csv"

        load_rows = read_csv(load_path)
        F = np.zeros(ndof, dtype=float)
        seen = set()

        for r in load_rows:
            node_id = int(r["node_id"])
            if node_id not in id_to_index:
                raise ValueError(f"{scenario}: load references unknown node {node_id}")
            if node_id in seen:
                raise ValueError(f"{scenario}: duplicate load node {node_id}")
            seen.add(node_id)

            ni = id_to_index[node_id]
            expected_xy = coords_ft[ni]
            supplied_xy = np.array([num(r, "x_ft"), num(r, "y_ft")])
            if np.linalg.norm(expected_xy - supplied_xy) > 1e-6:
                raise ValueError(
                    f"{scenario}: load coordinate mismatch at node {node_id}"
                )
            F[2*ni] += ASD_W_FACTOR * num(r, "Fx_kip")
            F[2*ni+1] += ASD_W_FACTOR * num(r, "Fy_kip")

        if not np.any(np.abs(F) > 0):
            raise ValueError(f"{scenario}: zero applied load vector.")

        u = spsolve(K, F)
        if not np.all(np.isfinite(u)):
            raise RuntimeError(f"{scenario}: solver returned non-finite displacement.")

        # Export the complete displacement vector for the EOR relative-deflection audit.
        nodal_displacements = []
        for i, node_id in enumerate(node_ids):
            nodal_displacements.append({
                "node_id": int(node_id),
                "x_ft": float(coords_ft[i, 0]),
                "y_ft": float(coords_ft[i, 1]),
                "Ux_in": float(u[2*i]),
                "Uy_in": float(u[2*i+1])
            })

        write_csv(
            OUT / f"{scenario}_nodal_displacements.csv",
            nodal_displacements,
            ["node_id", "x_ft", "y_ft", "Ux_in", "Uy_in"]
        )

        residual = np.linalg.norm(K @ u - F)
        relative_residual = residual / max(np.linalg.norm(F), 1e-12)

        # Spring reactions, sign is restoring force on the structure.
        spring_reactions = []
        rx = ry = 0.0
        for sp in springs:
            reaction = -sp["k"] * u[sp["dof"]]
            if sp["axis"] == "X":
                rx += reaction
            else:
                ry += reaction
            spring_reactions.append({
                "node_id": sp["node_id"],
                "axis": sp["axis"],
                "pier_count": sp["pier_count"],
                "spring_k_kip_per_in": sp["k"],
                "displacement_in": u[sp["dof"]],
                "reaction_kip": reaction
            })

        # Element-center engineering shear strain and unit shear.
        element_results = []
        max_shear = -1.0
        max_shear_eid = None
        for ed in element_data:
            B, _ = q4_B(ed["xy"], 0.0, 0.0)
            ue = u[ed["dofs"]]
            gamma = float((B @ ue)[2])
            shear_plf = abs(ed["Gprime"] * gamma) * 12000.0
            element_results.append({
                "element_id": ed["element_id"],
                "zone": ed["zone"],
                "Gprime_kip_per_in": ed["Gprime"],
                "engineering_shear_strain": gamma,
                "unit_shear_plf": shear_plf
            })
            if shear_plf > max_shear:
                max_shear = shear_plf
                max_shear_eid = ed["element_id"]

        # Bar axial forces, tension positive.
        bar_results = []
        max_bar_force = 0.0
        max_bar_id = None
        for bd in bar_data:
            ext = np.dot(
                np.array([-bd["c"], -bd["s"], bd["c"], bd["s"]]),
                u[bd["dofs"]]
            )
            force = bd["E_ksi"] * bd["area_in2"] / bd["length_in"] * ext
            bar_results.append({
                "bar_id": bd["bar_id"],
                "line_id": bd["line_id"],
                "bar_type": bd["bar_type"],
                "trial_section": TRIAL_SECTION,
                "trial_area_in2": bd["area_in2"],
                "axial_force_kip_tension_positive": force,
                "tension_kip": max(force, 0.0),
                "compression_kip": max(-force, 0.0)
            })
            if abs(force) > max_bar_force:
                max_bar_force = abs(force)
                max_bar_id = bd["bar_id"]

        max_ux = float(np.max(np.abs(u[0::2])))
        max_uy = float(np.max(np.abs(u[1::2])))
        max_u = float(np.max(np.sqrt(u[0::2]**2 + u[1::2]**2)))

        applied_fx = float(F[0::2].sum())
        applied_fy = float(F[1::2].sum())
        force_balance_x = applied_fx + rx
        force_balance_y = applied_fy + ry

        summary = {
            "scenario": scenario,
            "load_file": load_path.name,
            "asd_w_factor": ASD_W_FACTOR,
            "load_nodes": len(load_rows),
            "applied_Fx_kip": applied_fx,
            "applied_Fy_kip": applied_fy,
            "spring_reaction_Fx_kip": rx,
            "spring_reaction_Fy_kip": ry,
            "force_balance_error_Fx_kip": force_balance_x,
            "force_balance_error_Fy_kip": force_balance_y,
            "max_Ux_abs_in": max_ux,
            "max_Uy_abs_in": max_uy,
            "max_resultant_displacement_in": max_u,
            "max_element_center_unit_shear_plf": max_shear,
            "max_shear_element_id": max_shear_eid,
            "max_abs_bar_force_kip": max_bar_force,
            "max_force_bar_id": max_bar_id,
            "relative_solver_residual": relative_residual,
            "trial_section": TRIAL_SECTION,
            "trial_bar_area_in2": TRIAL_AREA_IN2,
            "deck_trial_basis": "D22-36/4-2_uniform_trial"
        }
        scenario_summaries.append(summary)

        write_csv(
            OUT / f"{scenario}_element_shear.csv",
            element_results,
            list(element_results[0].keys())
        )
        write_csv(
            OUT / f"{scenario}_bar_forces.csv",
            bar_results,
            list(bar_results[0].keys())
        )
        write_csv(
            OUT / f"{scenario}_spring_reactions.csv",
            spring_reactions,
            list(spring_reactions[0].keys())
        )

        print(
            f"{scenario}: max shear={max_shear:,.1f} plf "
            f"(E{max_shear_eid}), max |bar force|={max_bar_force:.2f} kip "
            f"({max_bar_id}), max |u|={max_u:.4f} in, "
            f"residual={relative_residual:.2e}"
        )

    write_csv(
        OUT / "scenario_summary.csv",
        scenario_summaries,
        list(scenario_summaries[0].keys())
    )

    # Save explicit trial assumptions and audit metadata.
    metadata = {
        "model": "Building A2 preliminary L2 Q4 membrane plus axial bars and pier springs",
        "mesh_level": LEVEL,
        "nodes": len(node_rows),
        "q4_elements": len(q4_rows),
        "bar_elements": len(bar_rows),
        "combined_springs": len(spring_rows),
        "trial_bar_section": TRIAL_SECTION,
        "trial_bar_area_in2": TRIAL_AREA_IN2,
        "steel_E_ksi": STEEL_E_KSI,
        "deck_trial_selection": "D22-36/4-2 in all 12 zones; zone-specific span-adjusted Gprime",
        "load_basis": "candidate direct W01-W08 and candidate torsional W09-W12 files",
        "status": "PRELIMINARY SOLVER DEVELOPMENT ONLY; NOT A FINAL DESIGN",
        "original_inputs_modified": False
    }
    (OUT / "run_metadata.json").write_text(
        json.dumps(metadata, indent=2),
        encoding="utf-8"
    )

    print("\n" + "=" * 100)
    print("RUN SUMMARY")
    print("=" * 100)
    print("Output folder:", OUT)
    print("Scenario count:", len(scenario_summaries))
    print("Maximum relative solver residual:",
          f"{max(r['relative_solver_residual'] for r in scenario_summaries):.3e}")
    print("Maximum absolute force-balance error Fx:",
          f"{max(abs(r['force_balance_error_Fx_kip']) for r in scenario_summaries):.6e} kip")
    print("Maximum absolute force-balance error Fy:",
          f"{max(abs(r['force_balance_error_Fy_kip']) for r in scenario_summaries):.6e} kip")
    print("\nPRELIMINARY RUN COMPLETE. RESULTS MUST NOT BE TREATED AS FINAL DESIGN.")

if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        raise
