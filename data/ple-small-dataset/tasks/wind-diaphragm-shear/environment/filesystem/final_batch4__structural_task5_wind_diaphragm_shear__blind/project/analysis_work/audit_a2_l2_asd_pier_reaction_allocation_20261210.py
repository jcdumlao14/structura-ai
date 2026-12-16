import csv
from pathlib import Path
from collections import defaultdict

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
ANALYSIS = PROJECT / "analysis_work"
RUN_DIR = ANALYSIS / "A2_L2_D22_ASD_06W_20261210"
PIER_FILE = PROJECT / "mesh" / "supports" / "A2_L2_pier_springs.csv"

DETAIL_OUT = ANALYSIS / "L2_ASD_pier_reaction_allocation_detail_20261210.csv"
PANEL_OUT = ANALYSIS / "L2_ASD_panel_roof_reaction_envelope_20261210.csv"
REPORT_OUT = ANALYSIS / "L2_ASD_pier_reaction_allocation_report_20261210.txt"

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def write_csv(path, rows, fields):
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite: {path}")
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)

for p in (DETAIL_OUT, PANEL_OUT, REPORT_OUT):
    if p.exists():
        raise FileExistsError(f"Refusing to overwrite: {p}")

piers = read_csv(PIER_FILE)
if not piers:
    raise RuntimeError("Pier input file is empty.")

# Group individual piers by the solver's combined spring key.
pier_groups = defaultdict(list)
for p in piers:
    key = (int(p["node_id"]), p["spring_axis"])
    pier_groups[key].append(p)

detail = []
panel_acc = defaultdict(lambda: {
    "signed_sum": 0.0,
    "absolute_sum": 0.0,
    "individual_max": 0.0,
    "pier_count": 0,
    "allocated_records": 0
})
stiffness_errors = []
reaction_errors = []
scenario_totals = []

for i in range(1, 13):
    scenario = f"W{i:02d}"
    reaction_file = RUN_DIR / f"{scenario}_spring_reactions.csv"
    reactions = read_csv(reaction_file)

    seen = set()
    solver_total_by_axis = defaultdict(float)
    allocated_total_by_axis = defaultdict(float)

    for r in reactions:
        node = int(r["node_id"])
        axis = r["axis"]
        key = (node, axis)

        if key in seen:
            raise RuntimeError(f"{scenario}: duplicate solver reaction key {key}")
        seen.add(key)

        if key not in pier_groups:
            raise RuntimeError(f"{scenario}: no pier mapping for {key}")

        members = pier_groups[key]
        total_k = sum(float(p["k_kip_per_in"]) for p in members)
        solver_k = float(r["spring_k_kip_per_in"])
        reaction = float(r["reaction_kip"])

        k_error = abs(total_k - solver_k)
        if k_error > max(0.002, 0.00002 * max(total_k, solver_k)):
            stiffness_errors.append((scenario, node, axis, total_k, solver_k, k_error))

        solver_total_by_axis[axis] += reaction
        allocated_sum = 0.0

        for p in members:
            k = float(p["k_kip_per_in"])
            share = k / total_k
            allocated = reaction * share
            allocated_sum += allocated

            row = {
                "scenario": scenario,
                "pier_id": p["pier_id"],
                "panel": p["panel"],
                "line": p["line"],
                "node_id": node,
                "axis": axis,
                "pier_k_kip_per_in": k,
                "node_total_k_kip_per_in": total_k,
                "solver_combined_k_kip_per_in": solver_k,
                "stiffness_share": share,
                "combined_node_reaction_kip": reaction,
                "allocated_pier_reaction_kip": allocated,
                "absolute_allocated_reaction_kip": abs(allocated),
                "displacement_in": float(r["displacement_in"]),
            }
            detail.append(row)

            a = panel_acc[(scenario, p["panel"], p["line"], axis)]
            a["signed_sum"] += allocated
            a["absolute_sum"] += abs(allocated)
            a["individual_max"] = max(a["individual_max"], abs(allocated))
            a["pier_count"] += 1
            a["allocated_records"] += 1

        allocated_total_by_axis[axis] += allocated_sum
        if abs(allocated_sum - reaction) > 1e-9:
            reaction_errors.append((scenario, node, axis, reaction, allocated_sum))

    if len(seen) != 72:
        raise RuntimeError(f"{scenario}: expected 72 combined reactions, found {len(seen)}")

    for axis in sorted(set(solver_total_by_axis) | set(allocated_total_by_axis)):
        scenario_totals.append({
            "scenario": scenario,
            "axis": axis,
            "solver_signed_reaction_sum_kip": solver_total_by_axis[axis],
            "allocated_signed_reaction_sum_kip": allocated_total_by_axis[axis],
            "difference_kip": allocated_total_by_axis[axis] - solver_total_by_axis[axis],
        })

panel_rows = []
for (scenario, panel, line, axis), a in sorted(panel_acc.items()):
    panel_rows.append({
        "scenario": scenario,
        "panel": panel,
        "line": line,
        "axis": axis,
        "pier_records": a["pier_count"],
        "signed_panel_reaction_kip": a["signed_sum"],
        "absolute_panel_reaction_kip": abs(a["signed_sum"]),
        "sum_absolute_pier_reactions_kip": a["absolute_sum"],
        "max_individual_pier_reaction_kip": a["individual_max"],
    })

# Envelope per panel/line/axis over all scenarios.
envelopes = defaultdict(list)
for r in panel_rows:
    envelopes[(r["panel"], r["line"], r["axis"])].append(r)

envelope_rows = []
for (panel, line, axis), rows in sorted(envelopes.items()):
    governing = max(rows, key=lambda x: x["absolute_panel_reaction_kip"])
    max_individual = max(rows, key=lambda x: x["max_individual_pier_reaction_kip"])
    envelope_rows.append({
        "panel": panel,
        "line": line,
        "axis": axis,
        "governing_scenario": governing["scenario"],
        "governing_signed_panel_reaction_kip": governing["signed_panel_reaction_kip"],
        "max_absolute_panel_reaction_kip": governing["absolute_panel_reaction_kip"],
        "sum_absolute_pier_reactions_at_governing_kip": governing["sum_absolute_pier_reactions_kip"],
        "max_individual_pier_reaction_kip": max_individual["max_individual_pier_reaction_kip"],
        "individual_pier_governing_scenario": max_individual["scenario"],
    })

detail_fields = list(detail[0].keys())
panel_fields = list(envelope_rows[0].keys())

write_csv(DETAIL_OUT, detail, detail_fields)
write_csv(PANEL_OUT, envelope_rows, panel_fields)

lines = []
lines.append("L2 ASD PIER REACTION ALLOCATION AUDIT")
lines.append("=" * 72)
lines.append("Basis: 0.6W ASD; spring reactions allocated by individual pier stiffness.")
lines.append(f"Individual pier input rows: {len(piers)}")
lines.append(f"Unique solver node/axis groups: {len(pier_groups)}")
lines.append(f"Scenario count: 12")
lines.append(f"Combined reaction rows: {12 * 72}")
lines.append(f"Allocated pier-scenario records: {len(detail)}")
lines.append(f"Stiffness mapping discrepancies: {len(stiffness_errors)}")
lines.append(f"Reaction allocation discrepancies: {len(reaction_errors)}")
lines.append("")
lines.append("GOVERNING PANEL REACTION ENVELOPES")
lines.append("-" * 72)

for line in sorted({r["line"] for r in envelope_rows}):
    candidates = [r for r in envelope_rows if r["line"] == line]
    if not candidates:
        continue
    gov = max(candidates, key=lambda x: x["max_absolute_panel_reaction_kip"])
    lines.append(
        f"{line}: panel={gov['panel']} scenario={gov['governing_scenario']} "
        f"axis={gov['axis']} absolute panel reaction="
        f"{gov['max_absolute_panel_reaction_kip']:.6f} kip"
    )

lines.append("")
lines.append("NOTE:")
lines.append(
    "These are diaphragm spring reactions allocated to pier records. "
    "They are not, by themselves, wall wind base shear, overturning moment, "
    "tie-down uplift, or a complete connection design."
)
lines.append("")

if stiffness_errors:
    lines.append("STIFFNESS MAPPING DISCREPANCIES (first 20)")
    for x in stiffness_errors[:20]:
        lines.append(str(x))

if reaction_errors:
    lines.append("REACTION ALLOCATION DISCREPANCIES (first 20)")
    for x in reaction_errors[:20]:
        lines.append(str(x))

REPORT_OUT.write_text("\n".join(lines), encoding="utf-8")

print("\n".join(lines))
print("\nDETAIL:", DETAIL_OUT)
print("PANEL ENVELOPE:", PANEL_OUT)
print("REPORT:", REPORT_OUT)