import csv
import json
from pathlib import Path

analysis = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\analysis_work")
project = analysis.parent

levels = {
    "L1": analysis / "A2_L1_D22_ASD_06W_CONVERGENCE_20261210",
    "L2": analysis / "A2_L2_D22_ASD_06W_20261210",
    "L3": analysis / "A2_L3_D22_ASD_06W_CONVERGENCE_20261210",
}

out_csv = analysis / "A2_three_level_ASD_convergence_schedule_20261210.csv"
out_detail = analysis / "A2_three_level_ASD_W_line_W01_pier_reactions_20261210.csv"
out_json = analysis / "A2_three_level_ASD_convergence_comparison_20261210.json"

for p in (out_csv, out_detail, out_json):
    if p.exists():
        raise FileExistsError(f"Refusing to overwrite existing report: {p}")

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def write_csv(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

def find_max_shear(level):
    path = levels[level] / "scenario_summary.csv"
    rows = read_csv(path)
    if len(rows) != 12:
        raise RuntimeError(f"{level}: expected 12 scenario rows, found {len(rows)}")

    fields = list(rows[0].keys())
    candidates = [
        f for f in fields
        if "shear" in f.lower() and "plf" in f.lower()
    ]
    if not candidates:
        candidates = [
            f for f in fields
            if "shear" in f.lower()
        ]
    if not candidates:
        raise RuntimeError(
            f"{level}: no unit-shear field found in scenario_summary.csv. "
            f"Available fields: {fields}"
        )

    preferred = [f for f in candidates if "max" in f.lower()]
    field = preferred[0] if preferred else candidates[0]
    values = [float(r[field]) for r in rows]
    return max(abs(v) for v in values), field

def recover_w_reaction(level):
    displacement_path = levels[level] / "W01_nodal_displacements.csv"
    pier_path = project / "mesh" / "supports" / f"A2_{level}_pier_springs.csv"

    displacements = {
        int(r["node_id"]): r
        for r in read_csv(displacement_path)
    }
    piers = read_csv(pier_path)
    w_piers = [p for p in piers if p["line"].strip().upper() == "W"]

    if len(w_piers) != 17:
        raise RuntimeError(
            f"{level}: expected 17 W-line piers, found {len(w_piers)}"
        )

    details = []
    total = 0.0

    for p in w_piers:
        axis = p["spring_axis"].strip().upper()
        if axis != "X":
            raise RuntimeError(
                f"{level}: unexpected W-line spring axis {axis} at {p['pier_id']}"
            )

        node = int(p["node_id"])
        if node not in displacements:
            raise RuntimeError(
                f"{level}: displacement missing for W-line pier node {node}"
            )

        ux = float(displacements[node]["Ux_in"])
        k = float(p["k_kip_per_in"])
        force = -k * ux
        total += force

        details.append({
            "level": level,
            "scenario": "W01",
            "pier_id": p["pier_id"],
            "panel": p["panel"],
            "line": p["line"],
            "node_id": node,
            "spring_axis": axis,
            "spring_k_kip_per_in": k,
            "Ux_in": ux,
            "signed_spring_reaction_kip": force,
        })

    return total, details

results = {}
detail_rows = []

for level in ("L1", "L2", "L3"):
    reaction, details = recover_w_reaction(level)
    max_shear, shear_field = find_max_shear(level)
    detail_rows.extend(details)
    results[level] = {
        "mesh_size_ft": {"L1": 10.0, "L2": 5.0, "L3": 2.5}[level],
        "elements": {"L1": 396, "L2": 1584, "L3": 6336}[level],
        "W_line_W01_signed_reaction_kip": reaction,
        "max_unit_shear_all_12_scenarios_plf": max_shear,
        "shear_source_field": shear_field,
    }

r2 = results["L2"]["W_line_W01_signed_reaction_kip"]
r3 = results["L3"]["W_line_W01_signed_reaction_kip"]
difference = abs(r3 - r2)

if abs(r2) < 1e-12 or abs(r3) < 1e-12:
    raise ZeroDivisionError("L2 or L3 W-line reaction is effectively zero.")

pct_l3 = difference / abs(r3) * 100.0
pct_l2 = difference / abs(r2) * 100.0

# EOR 9.7 states a 5% limit but does not specify the denominator.
# Report both conventions; claim an unambiguous PASS only if both pass.
pass_l3 = pct_l3 <= 5.0
pass_l2 = pct_l2 <= 5.0
unambiguous_pass = pass_l3 and pass_l2

schedule = []
for level in ("L1", "L2", "L3"):
    r = results[level]
    schedule.append({
        "level": level,
        "mesh_size_ft": r["mesh_size_ft"],
        "elements": r["elements"],
        "max_unit_shear_plf": r["max_unit_shear_all_12_scenarios_plf"],
        "key_reaction_kips": r["W_line_W01_signed_reaction_kip"],
    })

write_csv(
    out_csv,
    schedule,
    ["level", "mesh_size_ft", "elements", "max_unit_shear_plf", "key_reaction_kips"],
)

write_csv(
    out_detail,
    detail_rows,
    [
        "level", "scenario", "pier_id", "panel", "line", "node_id",
        "spring_axis", "spring_k_kip_per_in", "Ux_in",
        "signed_spring_reaction_kip",
    ],
)

comparison = {
    "eor_clause": "9.7",
    "criterion": "Relative change between L2 and L3 in wall line W reaction under W01 must not exceed 5%.",
    "recovery_method": "Sum of signed individual W-line pier spring forces, reaction_i = -k_i * Ux_i.",
    "wall_line": "W",
    "scenario": "W01",
    "spring_axis": "X",
    "L1": results["L1"],
    "L2": results["L2"],
    "L3": results["L3"],
    "absolute_L2_L3_difference_kip": difference,
    "relative_change_using_L3_denominator_percent": pct_l3,
    "relative_change_using_L2_denominator_percent": pct_l2,
    "limit_percent": 5.0,
    "pass_using_L3_denominator": pass_l3,
    "pass_using_L2_denominator": pass_l2,
    "unambiguous_pass_under_both_denominators": unambiguous_pass,
    "load_factor": 0.6,
    "trial_steel": "PL6x1/2, A=3.00 in^2",
    "design_status": "Preliminary trial-model convergence result; not final design approval.",
}

out_json.write_text(json.dumps(comparison, indent=2), encoding="utf-8")

print("\n" + "=" * 100)
print("THREE-LEVEL ASD RESULTS — EOR 9.7")
print("=" * 100)

for level in ("L1", "L2", "L3"):
    r = results[level]
    print(
        f"{level}: H={r['mesh_size_ft']:.1f} ft | "
        f"elements={r['elements']} | "
        f"max unit shear={r['max_unit_shear_all_12_scenarios_plf']:.4f} plf | "
        f"W-line W01 reaction={r['W_line_W01_signed_reaction_kip']:.9f} kip"
    )

print("\nL2-to-L3 convergence:")
print(f"L2 signed reaction: {r2:.9f} kip")
print(f"L3 signed reaction: {r3:.9f} kip")
print(f"Absolute difference: {difference:.9f} kip")
print(f"Relative change using |L3|: {pct_l3:.5f}% -> {'PASS' if pass_l3 else 'FAIL'}")
print(f"Relative change using |L2|: {pct_l2:.5f}% -> {'PASS' if pass_l2 else 'FAIL'}")
print(f"EOR limit: 5.00000%")
print(
    "Conservative interpretation:",
    "PASS under both denominator conventions"
    if unambiguous_pass
    else "NOT A PASS under both denominator conventions"
)

print("\nCreated reports:")
print(out_csv)
print(out_detail)
print(out_json)
print("\nNo solver runs performed. Existing mesh outputs were read only.")