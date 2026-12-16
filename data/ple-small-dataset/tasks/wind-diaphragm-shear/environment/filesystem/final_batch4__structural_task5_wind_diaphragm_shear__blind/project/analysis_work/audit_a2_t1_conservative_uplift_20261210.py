import csv
import math
from pathlib import Path

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
ANALYSIS = PROJECT / "analysis_work"

REACTION_FILE = ANALYSIS / "L2_ASD_panel_roof_reaction_envelope_20261210.csv"
GEOMETRY_FILE = PROJECT / "wind_panel_band_asd_W01-W08.csv"
DETAIL_FILE = ANALYSIS / "L2_ASD_pier_reaction_allocation_detail_20261210.csv"

OUT_CSV = ANALYSIS / "A2_L2_T1_conservative_uplift_screen_20261210.csv"
OUT_REPORT = ANALYSIS / "A2_L2_T1_conservative_uplift_screen_20261210.txt"

ROOF_HEIGHT_FT = 28.0
T1_ALLOWABLE_KIP_PER_END = 88.0
PAIR_COST_USD = 2450.0

def read_csv(path):
    if not path.exists():
        raise FileNotFoundError(path)
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

for p in (OUT_CSV, OUT_REPORT):
    if p.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {p}")

reactions = read_csv(REACTION_FILE)
geometry_rows = read_csv(GEOMETRY_FILE)
detail = read_csv(DETAIL_FILE)

# Establish panel geometry.
geometry = {}
for r in geometry_rows:
    panel = r["panel"]
    item = {
        "line": r["line"],
        "start": float(r["station_start_ft"]),
        "end": float(r["station_end_ft"]),
    }
    if panel in geometry and geometry[panel] != item:
        raise ValueError(f"Inconsistent geometry for {panel}")
    geometry[panel] = item

if len(geometry) != 63:
    raise ValueError(f"Expected 63 panels; found {len(geometry)}")

# One panel reaction envelope per panel.
reaction_map = {}
for r in reactions:
    panel = r["panel"]
    if panel in reaction_map:
        raise ValueError(f"Duplicate panel reaction envelope: {panel}")
    reaction_map[panel] = r

if set(geometry) != set(reaction_map):
    raise ValueError(
        f"Panel mismatch: geometry-only={sorted(set(geometry)-set(reaction_map))}; "
        f"reaction-only={sorted(set(reaction_map)-set(geometry))}"
    )

# Independently verify envelope reaction against detailed pier allocations.
scenarios = sorted({r["scenario"] for r in detail})
if len(scenarios) != 12:
    raise ValueError(f"Expected 12 scenarios; found {len(scenarios)}")

sum_abs_by_scenario_panel = {}
for r in detail:
    key = (r["scenario"], r["panel"])
    sum_abs_by_scenario_panel[key] = (
        sum_abs_by_scenario_panel.get(key, 0.0)
        + abs(float(r["allocated_pier_reaction_kip"]))
    )

for panel, r in reaction_map.items():
    detail_envelope = max(
        sum_abs_by_scenario_panel.get((scenario, panel), 0.0)
        for scenario in scenarios
    )
    stated_envelope = float(r["max_absolute_panel_reaction_kip"])
    if abs(detail_envelope - stated_envelope) > 1e-6:
        raise ValueError(
            f"Reaction envelope mismatch for {panel}: "
            f"detail={detail_envelope:.8f}, stated={stated_envelope:.8f}"
        )

rows = []
for panel in sorted(geometry, key=lambda p: (geometry[p]["line"], geometry[p]["start"])):
    g = geometry[panel]
    r = reaction_map[panel]

    length = g["end"] - g["start"]
    roof_reaction = float(r["max_absolute_panel_reaction_kip"])
    scenario = r["governing_scenario"]

    if length <= 0:
        raise ValueError(f"Invalid length for {panel}")

    # Conservative no-self-weight uplift screen:
    # M_OT = V_roof * h
    # T_end = M_OT / panel length
    overturning_moment = roof_reaction * ROOF_HEIGHT_FT
    uplift_per_end = overturning_moment / length
    utilization = uplift_per_end / T1_ALLOWABLE_KIP_PER_END
    margin = T1_ALLOWABLE_KIP_PER_END - uplift_per_end

    # Vendor specifies a pair: one assembly at each end.
    # This is a preliminary screening quantity, not a final requirement.
    pair_cost = PAIR_COST_USD
    status = "PASS" if uplift_per_end <= T1_ALLOWABLE_KIP_PER_END else "FAIL"

    rows.append({
        "panel": panel,
        "line": g["line"],
        "panel_station_start_ft": round(g["start"], 4),
        "panel_station_end_ft": round(g["end"], 4),
        "panel_length_ft": round(length, 4),
        "governing_scenario": scenario,
        "max_absolute_L2_ASD_roof_reaction_kip": round(roof_reaction, 8),
        "assumed_load_height_ft": ROOF_HEIGHT_FT,
        "conservative_overturning_moment_kip_ft": round(overturning_moment, 8),
        "T1_lever_arm_panel_length_ft": round(length, 4),
        "calculated_uplift_per_end_kip": round(uplift_per_end, 8),
        "T1_allowable_per_end_kip": T1_ALLOWABLE_KIP_PER_END,
        "T1_utilization_pct": round(utilization * 100.0, 4),
        "T1_margin_per_end_kip": round(margin, 8),
        "T1_pair_cost_usd": pair_cost,
        "self_weight_credit_kip": 0.0,
        "status_no_self_weight_credit": status,
        "basis": "L2 0.6W ASD; conservative roof reaction x 28ft / panel length",
    })

with OUT_CSV.open("w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)

failures = [r for r in rows if r["status_no_self_weight_credit"] == "FAIL"]
governing = max(rows, key=lambda r: r["T1_utilization_pct"])
max_uplift = max(rows, key=lambda r: r["calculated_uplift_per_end_kip"])

# Count hypothetical pair provision and cost if every panel required T1.
hypothetical_pairs = len(rows)
hypothetical_total_cost = hypothetical_pairs * PAIR_COST_USD

report = [
    "A2 L2 T1 CONSERVATIVE PANEL UPLIFT SCREEN",
    "=" * 78,
    "Vendor: KRS-CN Connection Vendor Data, Section 4.2-4.3.",
    f"T1 ASD allowable per end assembly = {T1_ALLOWABLE_KIP_PER_END:.2f} kip.",
    "One assembly is installed at each panel end; pair cost is $2,450 per panel.",
    "",
    "SCREENING METHOD",
    "- Use maximum absolute panel roof reaction from the L2 ASD envelope.",
    "- Independently reconcile each panel envelope to detailed allocated pier reactions.",
    f"- Assume roof reaction acts at {ROOF_HEIGHT_FT:.2f} ft above base.",
    "- M_OT = absolute roof reaction x 28 ft.",
    "- Uplift per end = M_OT / panel length.",
    "- No panel self-weight or other stabilizing gravity load is credited.",
    "- Compare calculated uplift at each end with 88 kip per assembly.",
    "",
    "IMPORTANT INTERPRETATION",
    "- This is a conservative no-self-weight screening calculation.",
    "- It is not a final net-uplift stability check.",
    "- Actual T1 need depends on panel self-weight, supported gravity loads,",
    "  load path, foundation conditions, and the governing stability combination.",
    "- Do not schedule T1 assemblies for every panel solely from this screen.",
    "- No self-weight credit makes the calculated uplift an upper-bound estimate",
    "  only if the assumed roof reaction, height, and load path are appropriate.",
    "",
    "INPUT VALIDATION",
    f"- Geometry panels: {len(geometry)}.",
    f"- Panel reaction envelopes: {len(reaction_map)}.",
    f"- Detailed reaction records: {len(detail)}.",
    f"- Wind scenarios reconciled: {len(scenarios)}.",
    "- All panel reaction envelopes match detailed allocations: PASS.",
    "",
    "RESULTS",
    f"- Panels screened: {len(rows)}.",
    f"- Checks above 88 kip per end: {len(failures)}.",
    f"- Governing panel/scenario: {governing['panel']} / {governing['governing_scenario']}.",
    f"- Governing panel length: {governing['panel_length_ft']:.3f} ft.",
    f"- Governing roof reaction: {governing['max_absolute_L2_ASD_roof_reaction_kip']:.6f} kip.",
    f"- Governing conservative overturning moment: {governing['conservative_overturning_moment_kip_ft']:.6f} kip-ft.",
    f"- Governing uplift per end: {governing['calculated_uplift_per_end_kip']:.6f} kip.",
    f"- T1 allowable per end: {T1_ALLOWABLE_KIP_PER_END:.3f} kip.",
    f"- Governing utilization: {governing['T1_utilization_pct']:.4f}%.",
    f"- Governing margin: {governing['T1_margin_per_end_kip']:.6f} kip.",
    f"- Maximum calculated uplift per end: {max_uplift['calculated_uplift_per_end_kip']:.6f} kip "
      f"({max_uplift['panel']} / {max_uplift['governing_scenario']}).",
    "",
    "COST CONTEXT - NOT A FINAL PROCUREMENT QUANTITY",
    f"- If all {hypothetical_pairs} panels received a T1 pair: ${hypothetical_total_cost:,.2f}.",
    "- Actual T1 pair count and cost cannot be established until net uplift",
    "  is checked with verified panel self-weight and supported gravity loads.",
    "",
    "LIMITATIONS",
    "- No panel self-weight is credited.",
    "- No supported roof/floor gravity load is credited.",
    "- No foundation or anchor group interaction is checked.",
    "- The reaction is an allocated diaphragm roof-level support reaction.",
    "- Confirm the 28-ft load height and the panel-level force/lever-arm model",
    "  against the structural details before treating this as a design check.",
    "",
    "STATUS: " + (
        "PASS - no panel exceeds 88 kip per end under the conservative screen."
        if not failures else
        "FAIL - one or more panels exceed 88 kip per end under the conservative screen."
    ),
]

OUT_REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")

print("\n".join(report))
print("\nGOVERNING PANEL SCREEN RESULTS")
for r in sorted(rows, key=lambda x: x["T1_utilization_pct"], reverse=True)[:12]:
    print(
        f"{r['panel']:5s} {r['governing_scenario']} "
        f"L={r['panel_length_ft']:.1f}ft "
        f"Vroof={r['max_absolute_L2_ASD_roof_reaction_kip']:.4f}kip "
        f"T/end={r['calculated_uplift_per_end_kip']:.4f}kip "
        f"util={r['T1_utilization_pct']:.2f}% {r['status_no_self_weight_credit']}"
    )

print("\nOUTPUT FILES")
print(OUT_CSV)
print(OUT_REPORT)
print("\nT1 CONSERVATIVE UPLIFT SCREEN COMPLETE. SOURCE FILES WERE NOT MODIFIED.")