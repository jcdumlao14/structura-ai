import csv
import json
import subprocess
import sys
from pathlib import Path

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
ANALYSIS = PROJECT / "analysis_work"
SOURCE = ANALYSIS / "solve_a2_l2_d22_asd_06w_20261210.py"

LEVELS = {
    "L1": {
        "mesh_size_ft": 10.0,
        "elements": 396,
        "output": ANALYSIS / "A2_L1_D22_ASD_06W_CONVERGENCE_20261210",
    },
    "L2": {
        "mesh_size_ft": 5.0,
        "elements": 1584,
        "output": ANALYSIS / "A2_L2_D22_ASD_06W_20261210",
    },
    "L3": {
        "mesh_size_ft": 2.5,
        "elements": 6336,
        "output": ANALYSIS / "A2_L3_D22_ASD_06W_CONVERGENCE_20261210",
    },
}

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

def run_refined_level(level):
    cfg = LEVELS[level]
    output = cfg["output"]
    if output.exists():
        raise FileExistsError(f"Refusing to overwrite {output}")

    source_text = SOURCE.read_text(encoding="utf-8")
    old_level = 'LEVEL = "L2"'
    old_output = 'OUT = PROJECT / "analysis_work" / "A2_L2_D22_ASD_06W_20261210"'

    if source_text.count(old_level) != 1:
        raise RuntimeError("Could not uniquely identify L2 level setting.")
    if source_text.count(old_output) != 1:
        raise RuntimeError("Could not uniquely identify L2 output setting.")

    new_text = source_text.replace(old_level, f'LEVEL = "{level}"')
    new_text = new_text.replace(
        old_output,
        f'OUT = PROJECT / "analysis_work" / "{output.name}"'
    )

    solver_copy = ANALYSIS / f"solve_a2_{level.lower()}_d22_asd_06w_convergence_20261210.py"
    if solver_copy.exists():
        raise FileExistsError(f"Refusing to overwrite solver copy: {solver_copy}")

    solver_copy.write_text(new_text, encoding="utf-8")
    print(f"\nRunning {level} using {solver_copy.name}", flush=True)
    subprocess.run([sys.executable, str(solver_copy)], check=True)

def wall_w_reaction(level):
    cfg = LEVELS[level]
    output = cfg["output"]
    mesh = PROJECT / "mesh"

    displacement_path = output / "W01_nodal_displacements.csv"
    pier_path = mesh / "supports" / f"A2_{level}_pier_springs.csv"

    displacements = {
        int(r["node_id"]): r
        for r in read_csv(displacement_path)
    }

    piers = read_csv(pier_path)
    selected = [p for p in piers if p["line"].strip().upper() == "W"]

    if not selected:
        raise RuntimeError(f"{level}: no individual W-line piers found.")

    reaction = 0.0
    details = []

    for p in selected:
        if p["spring_axis"].strip().upper() != "Y":
            raise RuntimeError(
                f"{level}: W-line pier {p['pier_id']} is not a Y-axis spring."
            )

        node_id = int(p["node_id"])
        if node_id not in displacements:
            raise RuntimeError(
                f"{level}: W-line pier node {node_id} missing from displacement file."
            )

        uy = float(displacements[node_id]["Uy_in"])
        k = float(p["k_kip_per_in"])
        individual_reaction = -k * uy
        reaction += individual_reaction

        details.append({
            "level": level,
            "scenario": "W01",
            "pier_id": p["pier_id"],
            "panel": p["panel"],
            "line": p["line"],
            "node_id": node_id,
            "spring_axis": p["spring_axis"],
            "spring_k_kip_per_in": k,
            "Uy_in": uy,
            "reaction_kip": individual_reaction,
        })

    return reaction, details

def level_max_shear(level):
    summary_path = LEVELS[level]["output"] / "scenario_summary.csv"
    rows = read_csv(summary_path)
    if len(rows) != 12:
        raise RuntimeError(f"{level}: expected 12 scenarios, got {len(rows)}")
    return max(float(r["max_element_center_unit_shear_plf"]) for r in rows)

def main():
    if not (SOURCE.exists()):
        raise FileNotFoundError(SOURCE)

    # Reuse L2; run only L1 and L3.
    run_refined_level("L1")
    run_refined_level("L3")

    results = {}
    all_pier_details = []

    for level in ("L1", "L2", "L3"):
        reaction, details = wall_w_reaction(level)
        results[level] = {
            "wall_W_W01_reaction_kip": reaction,
            "max_unit_shear_all_scenarios_plf": level_max_shear(level),
        }
        all_pier_details.extend(details)

    r2 = results["L2"]["wall_W_W01_reaction_kip"]
    r3 = results["L3"]["wall_W_W01_reaction_kip"]

    if abs(r3) < 1e-12:
        raise ZeroDivisionError("L3 W-line W01 reaction is effectively zero.")

    difference = abs(r3 - r2)
    pct_l3_reference = difference / abs(r3) * 100.0
    pct_l2_reference = difference / abs(r2) * 100.0 if abs(r2) > 1e-12 else None

    convergence_pass = pct_l3_reference <= 5.0

    out_rows = []
    for level in ("L1", "L2", "L3"):
        cfg = LEVELS[level]
        out_rows.append({
            "level": level,
            "mesh_size_ft": cfg["mesh_size_ft"],
            "elements": cfg["elements"],
            "max_unit_shear_plf": results[level]["max_unit_shear_all_scenarios_plf"],
            "key_reaction_kips": results[level]["wall_W_W01_reaction_kip"],
        })

    write_csv(
        ANALYSIS / "A2_three_level_ASD_convergence_schedule_20261210.csv",
        out_rows,
        ["level", "mesh_size_ft", "elements", "max_unit_shear_plf", "key_reaction_kips"],
    )

    write_csv(
        ANALYSIS / "A2_three_level_ASD_W_line_W01_pier_reactions_20261210.csv",
        all_pier_details,
        [
            "level", "scenario", "pier_id", "panel", "line", "node_id",
            "spring_axis", "spring_k_kip_per_in", "Uy_in", "reaction_kip",
        ],
    )

    comparison = {
        "criterion": "EOR 9.7: relative change between L2 and L3 in W-line reaction under W01 <= 5%",
        "primary_denominator": "absolute L3 reaction (refined mesh)",
        "L1_W_reaction_kip": results["L1"]["wall_W_W01_reaction_kip"],
        "L2_W_reaction_kip": r2,
        "L3_W_reaction_kip": r3,
        "absolute_L2_L3_difference_kip": difference,
        "relative_change_using_L3_denominator_percent": pct_l3_reference,
        "relative_change_using_L2_denominator_percent": pct_l2_reference,
        "limit_percent": 5.0,
        "convergence_pass_using_L3_denominator": convergence_pass,
        "max_unit_shear_plf": {
            level: results[level]["max_unit_shear_all_scenarios_plf"]
            for level in ("L1", "L2", "L3")
        },
        "load_factor": 0.6,
        "trial_steel_section": "PL6x1/2",
        "trial_steel_area_in2": 3.0,
        "deck_trial": "D22-36/4-2 with zone-specific properties",
        "status": "PRELIMINARY CONVERGENCE STUDY; NOT A FINAL DESIGN",
    }

    (ANALYSIS / "A2_three_level_ASD_convergence_comparison_20261210.json").write_text(
        json.dumps(comparison, indent=2),
        encoding="utf-8",
    )

    print("\n" + "=" * 100)
    print("THREE-LEVEL ASD CONVERGENCE RESULTS")
    print("=" * 100)
    for row in out_rows:
        print(
            f"{row['level']}: H={row['mesh_size_ft']:.1f} ft, "
            f"elements={row['elements']}, "
            f"max unit shear={row['max_unit_shear_plf']:.3f} plf, "
            f"W-line W01 reaction={row['key_reaction_kips']:.6f} kip"
        )

    print("\nEOR 9.7 L2-to-L3 comparison:")
    print(f"L2 reaction: {r2:.9f} kip")
    print(f"L3 reaction: {r3:.9f} kip")
    print(f"Absolute difference: {difference:.9f} kip")
    print(f"Relative change / |L3|: {pct_l3_reference:.4f}%")
    print(f"Relative change / |L2|: {pct_l2_reference:.4f}%")
    print(f"Limit: 5.0000%")
    print("RESULT:", "PASS" if convergence_pass else "FAIL")

    print("\nOutputs:")
    print(ANALYSIS / "A2_three_level_ASD_convergence_schedule_20261210.csv")
    print(ANALYSIS / "A2_three_level_ASD_W_line_W01_pier_reactions_20261210.csv")
    print(ANALYSIS / "A2_three_level_ASD_convergence_comparison_20261210.json")
    print("\nThree-level study completed. Results remain preliminary.")

if __name__ == "__main__":
    main()