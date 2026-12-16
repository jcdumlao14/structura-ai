from pathlib import Path
import csv

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
analysis = project / "analysis_work"
disp_dir = analysis / "A2_L2_D22_ASD_06W_20261210"
pier_file = project / "mesh" / "supports" / "A2_L2_pier_springs.csv"

out_82 = analysis / "EOR_8_2_L2_D22_ASD_relative_deflection_20261210.csv"
out_83 = analysis / "EOR_8_3_L2_D22_ASD_pier_drift_20261210.csv"
out_summary = analysis / "EOR_8_2_8_3_L2_D22_ASD_summary_20261210.txt"

for path in (out_82, out_83, out_summary):
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite: {path}")

if not disp_dir.is_dir():
    raise FileNotFoundError(disp_dir)

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

piers = read_csv(pier_file)
if not piers:
    raise RuntimeError("Pier support file is empty.")

required_pier_fields = {
    "pier_id", "panel", "line", "node_id",
    "spring_axis", "k_kip_per_in"
}
if not required_pier_fields.issubset(piers[0]):
    raise RuntimeError(
        f"Missing pier columns: {required_pier_fields - set(piers[0])}"
    )

if len({r["pier_id"] for r in piers}) != len(piers):
    raise RuntimeError("Duplicate individual pier IDs.")

H_FT = 28.0
H_IN = H_FT * 12.0
DRIFT_LIMIT_IN = H_IN / 400.0
DEFLECTION_LIMIT_IN = 0.55

audit_82 = []
audit_83 = []
scenario_summary = []

for i in range(1, 13):
    scenario = f"W{i:02d}"
    path = disp_dir / f"{scenario}_nodal_displacements.csv"

    if not path.exists():
        raise FileNotFoundError(path)

    rows = read_csv(path)
    if not rows:
        raise RuntimeError(f"{scenario}: empty displacement file.")

    required_node_fields = {"node_id", "x_ft", "y_ft", "Ux_in", "Uy_in"}
    if not required_node_fields.issubset(rows[0]):
        raise RuntimeError(
            f"{scenario}: missing displacement columns "
            f"{required_node_fields - set(rows[0])}"
        )

    nodes = {int(r["node_id"]): r for r in rows}

    if len(nodes) != len(rows):
        raise RuntimeError(f"{scenario}: duplicate displacement node IDs.")

    if len(nodes) != 1682:
        raise RuntimeError(
            f"{scenario}: expected 1682 mesh nodes, found {len(nodes)}."
        )

    missing = [
        p["pier_id"] for p in piers
        if int(p["node_id"]) not in nodes
    ]
    if missing:
        raise RuntimeError(f"{scenario}: missing pier nodes: {missing}")

    # EOR 8.2: stiffness-weighted mean support displacement,
    # calculated separately for each resisting axis.
    axis_reference = {}

    for axis, displacement_key in (("X", "Ux_in"), ("Y", "Uy_in")):
        axis_piers = [
            p for p in piers
            if p["spring_axis"].strip().upper() == axis
        ]

        if not axis_piers:
            raise RuntimeError(f"No supporting piers for axis {axis}.")

        total_k = sum(float(p["k_kip_per_in"]) for p in axis_piers)

        if total_k <= 0:
            raise RuntimeError(f"Invalid total support stiffness for {axis}.")

        weighted_sum = sum(
            float(p["k_kip_per_in"]) *
            float(nodes[int(p["node_id"])][displacement_key])
            for p in axis_piers
        )

        mean_u = weighted_sum / total_k

        axis_reference[axis] = {
            "mean_support_displacement_in": mean_u,
            "total_stiffness_kip_per_in": total_k,
            "individual_pier_count": len(axis_piers),
            "unique_support_nodes": len({
                int(p["node_id"]) for p in axis_piers
            })
        }

        # Measure every mesh node relative to the appropriate
        # stiffness-weighted support displacement.
        for node_id, node in nodes.items():
            displacement = float(node[displacement_key])
            relative = displacement - mean_u

            audit_82.append({
                "scenario": scenario,
                "axis": axis,
                "node_id": node_id,
                "x_ft": float(node["x_ft"]),
                "y_ft": float(node["y_ft"]),
                "nodal_displacement_in": displacement,
                "weighted_mean_support_displacement_in": mean_u,
                "relative_displacement_in": relative,
                "absolute_relative_deflection_in": abs(relative),
                "allowable_deflection_in": DEFLECTION_LIMIT_IN,
                "utilization": abs(relative) / DEFLECTION_LIMIT_IN,
                "status": (
                    "PASS"
                    if abs(relative) <= DEFLECTION_LIMIT_IN
                    else "FAIL"
                )
            })

    # EOR 8.3: individual pier spring-node displacement relative
    # to its fixed foundation, using the pier's resisting axis.
    for p in piers:
        node_id = int(p["node_id"])
        axis = p["spring_axis"].strip().upper()

        if axis not in ("X", "Y"):
            raise RuntimeError(
                f"Invalid axis {axis} for pier {p['pier_id']}."
            )

        key = "Ux_in" if axis == "X" else "Uy_in"
        displacement = float(nodes[node_id][key])
        drift = abs(displacement)

        audit_83.append({
            "scenario": scenario,
            "pier_id": p["pier_id"],
            "panel": p["panel"],
            "line": p["line"],
            "node_id": node_id,
            "axis": axis,
            "spring_k_kip_per_in": float(p["k_kip_per_in"]),
            "height_ft": H_FT,
            "height_in": H_IN,
            "drift_limit_in": DRIFT_LIMIT_IN,
            "signed_top_displacement_in": displacement,
            "absolute_pier_drift_in": drift,
            "utilization": drift / DRIFT_LIMIT_IN,
            "status": (
                "PASS" if drift <= DRIFT_LIMIT_IN else "FAIL"
            )
        })

    # Scenario-level governing values.
    s82 = [
        r for r in audit_82
        if r["scenario"] == scenario
    ]
    s83 = [
        r for r in audit_83
        if r["scenario"] == scenario
    ]

    worst_82 = max(
        s82, key=lambda r: r["absolute_relative_deflection_in"]
    )
    worst_83 = max(
        s83, key=lambda r: r["absolute_pier_drift_in"]
    )

    scenario_summary.append({
        "scenario": scenario,
        "mesh_nodes": len(nodes),
        "individual_piers_checked": len(s83),
        "X_weighted_support_mean_in":
            axis_reference["X"]["mean_support_displacement_in"],
        "Y_weighted_support_mean_in":
            axis_reference["Y"]["mean_support_displacement_in"],
        "X_support_total_kip_per_in":
            axis_reference["X"]["total_stiffness_kip_per_in"],
        "Y_support_total_kip_per_in":
            axis_reference["Y"]["total_stiffness_kip_per_in"],
        "max_relative_deflection_in":
            worst_82["absolute_relative_deflection_in"],
        "deflection_governing_axis": worst_82["axis"],
        "deflection_governing_node": worst_82["node_id"],
        "max_pier_drift_in": worst_83["absolute_pier_drift_in"],
        "drift_governing_pier": worst_83["pier_id"],
        "drift_governing_axis": worst_83["axis"],
        "drift_governing_node": worst_83["node_id"]
    })

# Completeness checks.
expected_82 = 12 * 2 * 1682
expected_83 = 12 * len(piers)

if len(audit_82) != expected_82:
    raise RuntimeError(
        f"EOR 8.2 expected {expected_82} checks, found {len(audit_82)}."
    )

if len(audit_83) != expected_83:
    raise RuntimeError(
        f"EOR 8.3 expected {expected_83} checks, found {len(audit_83)}."
    )

def write_csv(path, records):
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)

write_csv(out_82, audit_82)
write_csv(out_83, audit_83)
write_csv(analysis / "EOR_8_2_8_3_L2_D22_ASD_scenario_summary_20261210.csv",
          scenario_summary)

worst_82 = max(
    audit_82, key=lambda r: r["absolute_relative_deflection_in"]
)
worst_83 = max(
    audit_83, key=lambda r: r["absolute_pier_drift_in"]
)

fail_82 = [r for r in audit_82 if r["status"] != "PASS"]
fail_83 = [r for r in audit_83 if r["status"] != "PASS"]

summary = [
    "EOR SECTIONS 8.2 AND 8.3 — ASD AUDIT",
    "====================================",
    "Model: L2 D22-36/4-2 preliminary diaphragm trial",
    "Load basis: 0.6W ASD",
    "Scenarios: 12",
    f"Mesh nodes per scenario: 1682",
    f"Individual piers: {len(piers)}",
    "",
    "EOR 8.2 — RELATIVE DIAPHRAGM DEFLECTION",
    f"Total checks: {len(audit_82)}",
    f"Passing: {len(audit_82) - len(fail_82)}",
    f"Failing: {len(fail_82)}",
    f"Limit: {DEFLECTION_LIMIT_IN:.6f} in",
    f"Governing scenario: {worst_82['scenario']}",
    f"Governing axis: {worst_82['axis']}",
    f"Governing node: {worst_82['node_id']}",
    f"Weighted support mean: {worst_82['weighted_mean_support_displacement_in']:.9f} in",
    f"Signed relative displacement: {worst_82['relative_displacement_in']:.9f} in",
    f"Maximum absolute relative deflection: {worst_82['absolute_relative_deflection_in']:.9f} in",
    f"Utilization: {worst_82['utilization']*100:.4f}%",
    f"Margin: {DEFLECTION_LIMIT_IN - worst_82['absolute_relative_deflection_in']:.9f} in",
    "",
    "EOR 8.3 — PIER DRIFT",
    f"Total checks: {len(audit_83)}",
    f"Passing: {len(audit_83) - len(fail_83)}",
    f"Failing: {len(fail_83)}",
    f"Pier height: {H_FT:.3f} ft",
    f"Limit h/400: {DRIFT_LIMIT_IN:.6f} in",
    f"Governing scenario: {worst_83['scenario']}",
    f"Governing pier: {worst_83['pier_id']}",
    f"Governing panel: {worst_83['panel']}",
    f"Governing axis: {worst_83['axis']}",
    f"Governing node: {worst_83['node_id']}",
    f"Signed displacement: {worst_83['signed_top_displacement_in']:.9f} in",
    f"Maximum absolute pier drift: {worst_83['absolute_pier_drift_in']:.9f} in",
    f"Utilization: {worst_83['utilization']*100:.4f}%",
    f"Margin: {DRIFT_LIMIT_IN - worst_83['absolute_pier_drift_in']:.9f} in",
    "",
    "Method:",
    "Section 8.2 subtracts the stiffness-weighted mean displacement",
    "of piers resisting the corresponding axis from every mesh-node",
    "displacement in that axis.",
    "Section 8.3 uses each individual pier spring-node displacement",
    "relative to its fixed foundation, with nominal roof deck height",
    "of 28 ft. Parapet height is excluded.",
    "",
    "These are preliminary L2 model checks, not final certification.",
    f"Detailed EOR 8.2 audit: {out_82}",
    f"Detailed EOR 8.3 audit: {out_83}"
]

out_summary.write_text("\n".join(summary) + "\n", encoding="utf-8")

print("\n".join(summary))

print("\nSCENARIO-BY-SCENARIO ASD RESULTS")
print("--------------------------------")
for r in scenario_summary:
    print(
        f"{r['scenario']}: "
        f"relative deflection={r['max_relative_deflection_in']:.6f} in "
        f"({r['deflection_governing_axis']}, node {r['deflection_governing_node']}); "
        f"pier drift={r['max_pier_drift_in']:.6f} in "
        f"({r['drift_governing_pier']}, {r['drift_governing_axis']})"
    )

print("\nCreated:")
print(out_82)
print(out_83)
print(analysis / "EOR_8_2_8_3_L2_D22_ASD_scenario_summary_20261210.csv")
print(out_summary)
