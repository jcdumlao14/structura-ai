from pathlib import Path
import csv

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
analysis = project / "analysis_work"
pier_file = project / "mesh" / "supports" / "A2_L2_pier_springs.csv"
disp_dir = analysis / "A2_L2_D22_DISPLACEMENT_EXPORT_20261210"

out_csv = analysis / "EOR_8_3_L2_D22_pier_drift_audit_20261210.csv"
out_summary = analysis / "EOR_8_3_L2_D22_pier_drift_summary_20261210.txt"

H_FT = 28.0
H_IN = H_FT * 12.0
LIMIT_IN = H_IN / 400.0

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

piers = read_csv(pier_file)
audit = []

for i in range(1, 13):
    scenario = f"W{i:02d}"
    path = disp_dir / f"{scenario}_nodal_displacements.csv"

    if not path.exists():
        raise FileNotFoundError(path)

    rows = read_csv(path)
    nodes = {int(r["node_id"]): r for r in rows}

    for p in piers:
        node = int(p["node_id"])
        if node not in nodes:
            raise ValueError(f"{scenario}: missing node {node} for {p['pier_id']}")

        axis = p["spring_axis"].upper()
        displacement_key = "Ux_in" if axis == "X" else "Uy_in"
        displacement = float(nodes[node][displacement_key])
        drift = abs(displacement)
        utilization = drift / LIMIT_IN

        audit.append({
            "scenario": scenario,
            "pier_id": p["pier_id"],
            "panel": p["panel"],
            "line": p["line"],
            "node_id": node,
            "axis": axis,
            "spring_k_kip_per_in": float(p["k_kip_per_in"]),
            "height_ft": H_FT,
            "height_in": H_IN,
            "drift_limit_in": LIMIT_IN,
            "signed_top_displacement_in": displacement,
            "absolute_pier_drift_in": drift,
            "utilization": utilization,
            "status": "PASS" if drift <= LIMIT_IN else "FAIL"
        })

if len(audit) != 12 * len(piers):
    raise RuntimeError(f"Unexpected check count: {len(audit)}")

worst = max(audit, key=lambda r: r["absolute_pier_drift_in"])
failures = [r for r in audit if r["status"] != "PASS"]

fields = list(audit[0].keys())
with out_csv.open("w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(audit)

summary = [
    "EOR SECTION 8.3 — PIER DRIFT AUDIT",
    "=================================",
    f"Model: L2 D22-36/4-2 preliminary diaphragm trial",
    f"Scenarios: 12",
    f"Individual piers: {len(piers)}",
    f"Total checks: {len(audit)}",
    f"Pier height h: {H_FT:.3f} ft",
    f"Pier height: {H_IN:.3f} in",
    f"Allowable drift h/400: {LIMIT_IN:.6f} in",
    "",
    f"Passing checks: {len(audit)-len(failures)}",
    f"Failing checks: {len(failures)}",
    f"Governing scenario: {worst['scenario']}",
    f"Governing pier: {worst['pier_id']}",
    f"Governing panel: {worst['panel']}",
    f"Governing line: {worst['line']}",
    f"Governing axis: {worst['axis']}",
    f"Governing node: {worst['node_id']}",
    f"Signed displacement: {worst['signed_top_displacement_in']:.9f} in",
    f"Maximum absolute drift: {worst['absolute_pier_drift_in']:.9f} in",
    f"Drift utilization: {worst['utilization']*100:.4f}%",
    f"Remaining margin: {LIMIT_IN-worst['absolute_pier_drift_in']:.9f} in",
    "",
    "Interpretation:",
    "The spring-node displacement is used as the pier-top lateral displacement",
    "relative to the fixed foundation, consistent with the cantilever-pier model",
    "in EOR Section 5.5 and spring representation in Section 9.4.",
    "The parapet above the roof deck is excluded from pier height and stiffness.",
    "",
    "This is a preliminary L2 D22 model check, not final design certification.",
    f"Detailed audit: {out_csv}"
]

out_summary.write_text("\n".join(summary) + "\n", encoding="utf-8")

print("\n".join(summary))
print("\nScenario maximum drift:")
for i in range(1, 13):
    scenario = f"W{i:02d}"
    group = [r for r in audit if r["scenario"] == scenario]
    w = max(group, key=lambda r: r["absolute_pier_drift_in"])
    print(
        f"{scenario}: {w['absolute_pier_drift_in']:.6f} in | "
        f"{w['pier_id']} | {w['axis']} | "
        f"{w['utilization']*100:.2f}%"
    )

print("\nCreated:")
print(out_csv)
print(out_summary)
