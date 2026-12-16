from pathlib import Path
import csv
import subprocess
import sys
import json

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
analysis = project / "analysis_work"

source_solver = analysis / "solve_a2_l2_d22_trial_20261210.py"
new_solver = analysis / "solve_a2_l2_d22_displacement_export_20261210.py"
output = analysis / "A2_L2_D22_DISPLACEMENT_EXPORT_20261210"

if not source_solver.is_file():
    raise FileNotFoundError(source_solver)
if new_solver.exists() or output.exists():
    raise FileExistsError("New solver or output folder already exists. No overwrite permitted.")

source = source_solver.read_text(encoding="utf-8")

old_out = 'OUT = PROJECT / "analysis_work" / "A2_L2_D22_36_4_2_trial_20261210"'
new_out = 'OUT = PROJECT / "analysis_work" / "A2_L2_D22_DISPLACEMENT_EXPORT_20261210"'

if source.count(old_out) != 1:
    raise RuntimeError("Could not uniquely identify original output directory setting.")

source = source.replace(old_out, new_out, 1)

anchor = '''        if not np.all(np.isfinite(u)):
            raise RuntimeError(f"{scenario}: solver returned non-finite displacement.")
'''

addition = '''        if not np.all(np.isfinite(u)):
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
'''

if source.count(anchor) != 1:
    raise RuntimeError("Could not uniquely locate displacement-solution insertion point.")

source = source.replace(anchor, addition, 1)
new_solver.write_text(source, encoding="utf-8")

print("=" * 95)
print("SEPARATE DISPLACEMENT-EXPORT SOLVER CREATED")
print("=" * 95)
print("Source solver:", source_solver)
print("New solver:", new_solver)
print("New output:", output)
print("Original solver unchanged.")
print()
print("Running all 12 scenarios...")

result = subprocess.run(
    [sys.executable, str(new_solver)],
    cwd=str(project),
    check=False
)

if result.returncode != 0:
    raise SystemExit(f"Solver failed with return code {result.returncode}")

if not output.is_dir():
    raise RuntimeError("Solver completed but output folder was not created.")

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

audit = []
scenarios = [f"W{i:02d}" for i in range(1, 13)]

for scenario in scenarios:
    node_file = output / f"{scenario}_nodal_displacements.csv"
    spring_file = output / f"{scenario}_spring_reactions.csv"

    if not node_file.is_file() or not spring_file.is_file():
        raise FileNotFoundError(f"Missing displacement or spring file for {scenario}")

    nodes = read_csv(node_file)
    springs = read_csv(spring_file)

    if len(nodes) != 1682:
        raise RuntimeError(f"{scenario}: expected 1682 nodal rows, found {len(nodes)}")

    for axis, displacement_field in [
        ("X", "Ux_in"),
        ("Y", "Uy_in")
    ]:
        axis_springs = [r for r in springs if r["axis"].upper() == axis]

        if not axis_springs:
            raise RuntimeError(f"{scenario}: no {axis}-resisting support springs.")

        total_k = sum(float(r["spring_k_kip_per_in"]) for r in axis_springs)

        if total_k <= 0:
            raise RuntimeError(f"{scenario}: non-positive total {axis} support stiffness.")

        weighted_mean = sum(
            float(r["spring_k_kip_per_in"]) * float(r["displacement_in"])
            for r in axis_springs
        ) / total_k

        maximum = None

        for node in nodes:
            displacement = float(node[displacement_field])
            relative = displacement - weighted_mean

            candidate = {
                "node_id": int(node["node_id"]),
                "x_ft": float(node["x_ft"]),
                "y_ft": float(node["y_ft"]),
                "absolute_relative_deflection_in": abs(relative),
                "signed_relative_deflection_in": relative,
                "absolute_nodal_displacement_in": abs(displacement)
            }

            if maximum is None or candidate["absolute_relative_deflection_in"] > maximum["absolute_relative_deflection_in"]:
                maximum = candidate

        limit = 0.55
        value = maximum["absolute_relative_deflection_in"]

        audit.append({
            "scenario": scenario,
            "direction": axis,
            "support_spring_count": len(axis_springs),
            "support_pier_count_sum": sum(int(r["pier_count"]) for r in axis_springs),
            "total_support_stiffness_kip_per_in": total_k,
            "stiffness_weighted_mean_support_displacement_in": weighted_mean,
            "governing_node_id": maximum["node_id"],
            "governing_node_x_ft": maximum["x_ft"],
            "governing_node_y_ft": maximum["y_ft"],
            "governing_signed_relative_deflection_in": maximum["signed_relative_deflection_in"],
            "max_relative_deflection_in": value,
            "EOR_limit_in": limit,
            "utilization": value / limit,
            "status": "PASS" if value <= limit else "FAIL"
        })

audit_path = output / "relative_diaphragm_deflection_audit.csv"

with audit_path.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(audit[0].keys()))
    writer.writeheader()
    writer.writerows(audit)

if len(audit) != 24:
    raise RuntimeError(f"Expected 24 scenario-axis results; found {len(audit)}")

print()
print("=" * 120)
print("EOR 8.2 — RELATIVE DIAPHRAGM DEFLECTION")
print("=" * 120)
print(
    f"{'Scenario':<10} {'Axis':<6} {'Mean support (in)':>18} "
    f"{'Max relative (in)':>19} {'Limit (in)':>12} {'Utilization':>13} {'Status':>8}"
)

for r in audit:
    print(
        f"{r['scenario']:<10} {r['direction']:<6} "
        f"{r['stiffness_weighted_mean_support_displacement_in']:>18.6f} "
        f"{r['max_relative_deflection_in']:>19.6f} "
        f"{r['EOR_limit_in']:>12.3f} "
        f"{r['utilization']:>12.1%} "
        f"{r['status']:>8}"
    )

governing = max(audit, key=lambda r: r["max_relative_deflection_in"])
failures = [r for r in audit if r["status"] != "PASS"]

print()
print("Governing result:")
print(json.dumps(governing, indent=2))
print("Total checks:", len(audit))
print("Failures:", len(failures))
print("Audit CSV:", audit_path)
print("Full nodal displacement files:", 12)
print("Output folder:", output)

print()
print("IMPORTANT: This is the EOR 8.2 diaphragm-relative-deflection check.")
print("It does not establish EOR 8.3 pier drift compliance.")
