import csv
import math
from pathlib import Path
from collections import defaultdict

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
ANALYSIS = PROJECT / "analysis_work"

GEOMETRY_FILE = PROJECT / "wind_panel_band_asd_W01-W08.csv"
REACTION_FILE = ANALYSIS / "L2_ASD_panel_roof_reaction_envelope_20261210.csv"
DETAIL_FILE = ANALYSIS / "L2_ASD_pier_reaction_allocation_detail_20261210.csv"

OUTPUT_CSV = ANALYSIS / "A2_L2_E1_preliminary_embed_schedule_20261210.csv"
OUTPUT_REPORT = ANALYSIS / "A2_L2_E1_preliminary_embed_schedule_audit_20261210.txt"

EMBED_ALLOWABLE_KIP = 4.20
MAX_SPACING_FT = 8.0
MIN_EMBEDS = 2
UNIT_COST_USD = 185.0

def read_csv(path):
    if not path.exists():
        raise FileNotFoundError(path)
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

for path in (OUTPUT_CSV, OUTPUT_REPORT):
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {path}")

geometry_rows = read_csv(GEOMETRY_FILE)
reaction_rows = read_csv(REACTION_FILE)
detail_rows = read_csv(DETAIL_FILE)

# Establish one invariant geometry record per panel.
geometry = {}
for r in geometry_rows:
    panel = r["panel"]
    item = {
        "line": r["line"],
        "start": float(r["station_start_ft"]),
        "end": float(r["station_end_ft"]),
    }
    if panel in geometry:
        old = geometry[panel]
        if old != item:
            raise ValueError(f"Inconsistent geometry for panel {panel}: {old} vs {item}")
    geometry[panel] = item

# Require one envelope record per panel.
envelopes = {}
for r in reaction_rows:
    panel = r["panel"]
    if panel in envelopes:
        raise ValueError(f"Duplicate reaction envelope for panel {panel}")
    envelopes[panel] = r

if len(geometry) != 63:
    raise ValueError(f"Expected 63 geometry panels; found {len(geometry)}")
if len(envelopes) != 63:
    raise ValueError(f"Expected 63 reaction envelope panels; found {len(envelopes)}")
if set(geometry) != set(envelopes):
    raise ValueError(
        f"Panel mismatch. Geometry-only={sorted(set(geometry)-set(envelopes))}; "
        f"reaction-only={sorted(set(envelopes)-set(geometry))}"
    )

# Confirm reaction detail covers all 12 scenarios.
scenarios = sorted({r["scenario"] for r in detail_rows})
if len(scenarios) != 12:
    raise ValueError(f"Expected 12 scenarios in reaction detail; found {len(scenarios)}: {scenarios}")

detail_panels = {r["panel"] for r in detail_rows}
if detail_panels != set(geometry):
    raise ValueError(
        f"Pier detail panel mismatch. Missing={sorted(set(geometry)-detail_panels)}; "
        f"unexpected={sorted(detail_panels-set(geometry))}"
    )

# Check each envelope reaction against detailed allocated pier reactions.
detail_max = defaultdict(float)
for r in detail_rows:
    panel = r["panel"]
    value = abs(float(r["allocated_pier_reaction_kip"]))
    detail_max[panel] += 0.0  # ensure panel key exists

# Sum absolute pier reactions by panel and scenario, then envelope those sums.
scenario_panel_abs = defaultdict(float)
for r in detail_rows:
    key = (r["scenario"], r["panel"])
    scenario_panel_abs[key] += abs(float(r["allocated_pier_reaction_kip"]))

for panel in geometry:
    detail_max[panel] = max(
        scenario_panel_abs[(scenario, panel)] for scenario in scenarios
    )
    envelope_value = float(envelopes[panel]["max_absolute_panel_reaction_kip"])
    if abs(detail_max[panel] - envelope_value) > 1e-6:
        raise ValueError(
            f"Envelope mismatch for {panel}: detail={detail_max[panel]:.9f} "
            f"vs envelope={envelope_value:.9f} kip"
        )

output_rows = []
total_embeds = 0
total_cost = 0.0
max_utilization = 0.0
max_spacing = 0.0
max_reaction = 0.0
governing = None

for panel in sorted(geometry, key=lambda p: (geometry[p]["line"], geometry[p]["start"])):
    g = geometry[panel]
    e = envelopes[panel]

    length = g["end"] - g["start"]
    if length <= 0:
        raise ValueError(f"Nonpositive panel length for {panel}: {length}")

    reaction = float(e["max_absolute_panel_reaction_kip"])
    scenario = e["governing_scenario"]

    capacity_count = math.ceil(reaction / EMBED_ALLOWABLE_KIP)
    spacing_count = math.ceil(length / MAX_SPACING_FT) + 1
    embed_count = max(MIN_EMBEDS, capacity_count, spacing_count)

    actual_spacing = length / (embed_count - 1)
    per_embed_demand = reaction / embed_count
    utilization = per_embed_demand / EMBED_ALLOWABLE_KIP

    if embed_count < MIN_EMBEDS:
        raise AssertionError(f"Minimum embed count violated for {panel}")
    if actual_spacing > MAX_SPACING_FT + 1e-9:
        raise AssertionError(f"Spacing violated for {panel}")
    if per_embed_demand > EMBED_ALLOWABLE_KIP + 1e-9:
        raise AssertionError(f"Embed capacity violated for {panel}")

    # Even spacing from the panel start to its end is an assumed layout.
    positions = [
        g["start"] + i * actual_spacing
        for i in range(embed_count)
    ]

    cost = embed_count * UNIT_COST_USD
    total_embeds += embed_count
    total_cost += cost
    max_utilization = max(max_utilization, utilization)
    max_spacing = max(max_spacing, actual_spacing)
    max_reaction = max(max_reaction, reaction)

    if governing is None or utilization > governing["utilization"]:
        governing = {
            "panel": panel,
            "scenario": scenario,
            "reaction": reaction,
            "utilization": utilization,
            "count": embed_count,
        }

    output_rows.append({
        "panel": panel,
        "line": g["line"],
        "station_start_ft": round(g["start"], 4),
        "station_end_ft": round(g["end"], 4),
        "panel_length_ft": round(length, 4),
        "governing_scenario": scenario,
        "max_absolute_roof_reaction_kip": round(reaction, 6),
        "embed_allowable_kip_each": EMBED_ALLOWABLE_KIP,
        "capacity_required_count": capacity_count,
        "spacing_required_count": spacing_count,
        "minimum_required_count": MIN_EMBEDS,
        "scheduled_embed_count": embed_count,
        "embed_demand_kip_each": round(per_embed_demand, 6),
        "embed_utilization_pct": round(utilization * 100, 4),
        "embed_spacing_ft": round(actual_spacing, 4),
        "embed_positions_station_ft": ";".join(f"{x:.3f}" for x in positions),
        "max_spacing_ft": MAX_SPACING_FT,
        "unit_cost_usd": UNIT_COST_USD,
        "total_embed_cost_usd": round(cost, 2),
        "capacity_check": "PASS",
        "spacing_check": "PASS",
        "minimum_count_check": "PASS",
        "basis": "L2 0.6W ASD diaphragm roof reaction; stiffness-allocated pier reactions",
    })

fieldnames = list(output_rows[0].keys())
with OUTPUT_CSV.open("w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    writer.writerows(output_rows)

lines = [
    "A2 L2 E1 PRELIMINARY EMBED SCHEDULE AUDIT",
    "=" * 78,
    "Basis: L2 diaphragm analysis, 0.6W ASD, all 12 wind scenarios.",
    "Demand: maximum absolute panel roof reaction, formed by summing absolute",
    "stiffness-allocated pier reactions within each panel and scenario.",
    "",
    "PRELIMINARY SCHEDULING RULES",
    f"- E1 allowable shear per embed: {EMBED_ALLOWABLE_KIP:.2f} kip.",
    f"- Maximum assumed embed spacing: {MAX_SPACING_FT:.2f} ft.",
    f"- Minimum embeds per panel: {MIN_EMBEDS}.",
    "- Capacity count = ceil(panel reaction / 4.20 kip).",
    "- Spacing count = ceil(panel length / 8.00 ft) + 1.",
    "- Scheduled count = maximum of capacity, spacing, and minimum counts.",
    "- Layout assumes equal spacing with embeds at both panel ends.",
    "- Edge distances, embed type, anchorage development, and panel reinforcement",
    "  are not established by this calculation and require vendor/detail confirmation.",
    "",
    "INPUT VALIDATION",
    f"- Current wind geometry panels: {len(geometry)}.",
    f"- Panel reaction envelope records: {len(envelopes)}.",
    f"- Reaction detail records: {len(detail_rows)}.",
    f"- Scenarios in reaction detail: {len(scenarios)} ({', '.join(scenarios)}).",
    "- Every panel envelope independently reconciled to detailed allocated reactions: PASS.",
    "",
    "RESULTS",
    f"- Panels scheduled: {len(output_rows)}.",
    f"- Total preliminary E1 embeds: {total_embeds}.",
    f"- Installed unit cost used: ${UNIT_COST_USD:,.2f} per embed.",
    f"- Preliminary total E1 embed cost: ${total_cost:,.2f}.",
    f"- Maximum panel roof reaction: {max_reaction:.6f} kip.",
    f"- Maximum embed spacing: {max_spacing:.4f} ft.",
    f"- Maximum individual embed utilization: {max_utilization*100:.4f}%.",
    f"- Governing embed-capacity panel: {governing['panel']} / {governing['scenario']}.",
    f"- Governing panel reaction: {governing['reaction']:.6f} kip.",
    f"- Governing scheduled embed count: {governing['count']}.",
    "",
    "LIMITATIONS",
    "- This is the diaphragm-to-precast-panel E1 connection only.",
    "- It does not check B1 panel base shear capacity.",
    "- It does not calculate T1 tie-down uplift or wall overturning.",
    "- It does not establish concrete breakout, embed steel, weld, edge-distance,",
    "  reinforcement, or local panel capacity.",
    "- The 8-ft spacing rule is interpreted as maximum center-to-center spacing",
    "  with the first and last embeds at the panel ends. Confirm vendor detailing.",
    "- The source precast schedule is a 2024 fabrication issue and is not treated",
    "  as current geometry; panel lengths are taken from the current wind panel geometry.",
    "",
    "CHECKS",
    "- Panel count and geometry matching: PASS.",
    "- Reaction envelope vs detailed allocation: PASS.",
    "- E1 embed shear capacity: PASS for preliminary scheduled count.",
    "- Maximum spacing: PASS under stated endpoint layout assumption.",
    "- Minimum embed count: PASS.",
    "",
    "This report is a preliminary connection schedule, not a construction release."
]

OUTPUT_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

print("\n".join(lines))
print("\nOUTPUT FILES")
print(OUTPUT_CSV)
print(OUTPUT_REPORT)
print("\nPRELIMINARY E1 SCHEDULE CREATED. SOURCE FILES WERE NOT MODIFIED.")