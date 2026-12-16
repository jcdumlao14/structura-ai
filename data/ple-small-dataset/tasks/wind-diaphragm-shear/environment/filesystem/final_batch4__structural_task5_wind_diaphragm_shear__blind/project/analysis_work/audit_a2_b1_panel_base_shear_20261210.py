import csv
from pathlib import Path
from collections import defaultdict

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
ANALYSIS = PROJECT / "analysis_work"

WIND_FILE = PROJECT / "wind_panel_band_asd_W01-W08.csv"
E1_FILE = ANALYSIS / "A2_L2_E1_preliminary_embed_schedule_20261210.csv"

OUTPUT_DETAIL = ANALYSIS / "A2_L2_B1_panel_base_shear_audit_20261210.csv"
OUTPUT_ENVELOPE = ANALYSIS / "A2_L2_B1_panel_base_shear_envelope_20261210.csv"
OUTPUT_REPORT = ANALYSIS / "A2_L2_B1_panel_base_shear_audit_20261210.txt"

ROOF_HEIGHT_FT = 28.0
B1_ALLOWABLE_KIP_PER_FT = 1.40
AREA_TOL_SF = 0.02
TORSION_SCALE = 0.75

def read_csv(path):
    if not path.exists():
        raise FileNotFoundError(path)
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

for path in (OUTPUT_DETAIL, OUTPUT_ENVELOPE, OUTPUT_REPORT):
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite existing output: {path}")

wind_rows = read_csv(WIND_FILE)
e1_rows = read_csv(E1_FILE)

if len(wind_rows) != 2520:
    raise ValueError(f"Expected 2520 wind panel-band rows; found {len(wind_rows)}")

# Use current wind geometry panel station lengths.
panel_geometry = {}
for r in wind_rows:
    panel = r["panel"]
    item = {
        "line": r["line"],
        "start": float(r["station_start_ft"]),
        "end": float(r["station_end_ft"]),
    }
    if panel in panel_geometry and panel_geometry[panel] != item:
        raise ValueError(f"Inconsistent geometry for {panel}")
    panel_geometry[panel] = item

if len(panel_geometry) != 63:
    raise ValueError(f"Expected 63 panels; found {len(panel_geometry)}")

# Validate full gross patch areas and retain one pressure record per scenario/panel/band.
direct = {}
bands_by_panel = defaultdict(set)
for r in wind_rows:
    scenario = r["scenario"]
    panel = r["panel"]
    band = r["band"]
    key = (scenario, panel, band)
    if key in direct:
        raise ValueError(f"Duplicate wind patch: {key}")

    length = panel_geometry[panel]["end"] - panel_geometry[panel]["start"]
    bottom = float(r["band_bottom_ft"])
    top = float(r["band_top_ft"])
    area = float(r["exposed_area_sf"])
    expected_area = length * (top - bottom)

    if abs(area - expected_area) > AREA_TOL_SF:
        raise ValueError(
            f"Patch area does not match full panel length x band height: "
            f"{key}; supplied={area:.4f} sf; expected={expected_area:.4f} sf"
        )

    direct[key] = {
        "line": r["line"],
        "length": length,
        "band": band,
        "bottom": bottom,
        "top": top,
        "pressure": float(r["asd_pressure_psf"]),
        "area": area,
        "centroid": (bottom + top) / 2.0,
        "source_scenario": scenario,
    }
    bands_by_panel[panel].add(band)

expected_bands = {"B1", "B2", "B3", "B4", "P"}
for panel, bands in bands_by_panel.items():
    if bands != expected_bands:
        raise ValueError(f"Panel {panel} has unexpected bands: {sorted(bands)}")

direct_scenarios = sorted({r["scenario"] for r in wind_rows})
if direct_scenarios != [f"W{i:02d}" for i in range(1, 9)]:
    raise ValueError(f"Unexpected direct scenarios: {direct_scenarios}")

# E1 schedule provides a separate cross-check of the 63 panel inventory.
e1_panels = {r["panel"] for r in e1_rows}
if e1_panels != set(panel_geometry):
    raise ValueError(
        f"E1/panel geometry mismatch: missing={sorted(set(panel_geometry)-e1_panels)}; "
        f"extra={sorted(e1_panels-set(panel_geometry))}"
    )

# Construct the twelve EOR wind scenarios.
# W09/W10: north principal-axis pressure pattern scaled by 0.75.
# W11/W12: east principal-axis pressure pattern scaled by 0.75.
scenario_source = {
    **{f"W{i:02d}": (f"W{i:02d}", 1.0) for i in range(1, 9)},
    "W09": ("W01", TORSION_SCALE),
    "W10": ("W01", TORSION_SCALE),
    "W11": ("W03", TORSION_SCALE),
    "W12": ("W03", TORSION_SCALE),
}

detail = []
envelopes = []

for panel in sorted(panel_geometry, key=lambda p: (panel_geometry[p]["line"], panel_geometry[p]["start"])):
    geom = panel_geometry[panel]
    length = geom["end"] - geom["start"]
    allowable = B1_ALLOWABLE_KIP_PER_FT * length

    panel_scenario_results = []

    for scenario in sorted(scenario_source):
        source_scenario, scale = scenario_source[scenario]
        patch_results = []

        for band in sorted(expected_bands):
            patch = direct[(source_scenario, panel, band)]
            pressure = patch["pressure"] * scale
            centroid = patch["centroid"]

            # EOR 6.4 simple-beam base reaction:
            # R_base = p * A * (1 - z/h)
            # psf * sf = lb; divide by 1000 for kip.
            base_reaction = (
                pressure * patch["area"] * (1.0 - centroid / ROOF_HEIGHT_FT) / 1000.0
            )

            patch_results.append({
                "band": band,
                "pressure": pressure,
                "area": patch["area"],
                "centroid": centroid,
                "base_reaction": base_reaction,
            })

        net_base_reaction = sum(x["base_reaction"] for x in patch_results)
        sum_absolute_patch_reactions = sum(abs(x["base_reaction"]) for x in patch_results)
        demand = abs(net_base_reaction)
        utilization = demand / allowable if allowable else float("inf")
        margin = allowable - demand
        status = "PASS" if demand <= allowable + 1e-9 else "FAIL"

        panel_scenario_results.append({
            "scenario": scenario,
            "source_pressure_scenario": source_scenario,
            "pressure_scale": scale,
            "net_base_reaction": net_base_reaction,
            "absolute_demand": demand,
            "sum_absolute_patch_reactions": sum_absolute_patch_reactions,
            "allowable": allowable,
            "utilization": utilization,
            "margin": margin,
            "status": status,
        })

        for x in patch_results:
            detail.append({
                "scenario": scenario,
                "pressure_source_scenario": source_scenario,
                "pressure_scale": scale,
                "panel": panel,
                "line": geom["line"],
                "band": x["band"],
                "panel_length_ft": round(length, 4),
                "band_bottom_ft": round(
                    direct[(source_scenario, panel, x["band"])]["bottom"], 4
                ),
                "band_top_ft": round(
                    direct[(source_scenario, panel, x["band"])]["top"], 4
                ),
                "band_centroid_z_ft": round(x["centroid"], 4),
                "asd_pressure_psf": round(x["pressure"], 6),
                "gross_patch_area_sf": round(x["area"], 4),
                "base_reaction_kip_signed": round(x["base_reaction"], 8),
                "base_reaction_equation": "p*A*(1-z/h)",
                "roof_height_ft": ROOF_HEIGHT_FT,
            })

    governing = max(panel_scenario_results, key=lambda x: x["absolute_demand"])
    envelopes.append({
        "panel": panel,
        "line": geom["line"],
        "panel_length_ft": round(length, 4),
        "governing_scenario": governing["scenario"],
        "pressure_source_scenario": governing["source_pressure_scenario"],
        "pressure_scale": governing["pressure_scale"],
        "governing_signed_base_reaction_kip": round(governing["net_base_reaction"], 8),
        "max_absolute_net_base_shear_kip": round(governing["absolute_demand"], 8),
        "sum_absolute_patch_reactions_kip_at_governing": round(
            governing["sum_absolute_patch_reactions"], 8
        ),
        "B1_allowable_kip_per_ft": B1_ALLOWABLE_KIP_PER_FT,
        "B1_allowable_kip": round(allowable, 6),
        "utilization_pct": round(governing["utilization"] * 100.0, 4),
        "margin_kip": round(governing["margin"], 8),
        "status": governing["status"],
    })

# Write patch-level detail.
with OUTPUT_DETAIL.open("w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=list(detail[0].keys()))
    writer.writeheader()
    writer.writerows(detail)

# Write panel envelope.
with OUTPUT_ENVELOPE.open("w", newline="", encoding="utf-8-sig") as f:
    writer = csv.DictWriter(f, fieldnames=list(envelopes[0].keys()))
    writer.writeheader()
    writer.writerows(envelopes)

# Reconstruct all panel/scenario checks from detail rows for report counts.
scenario_checks = []
for panel in panel_geometry:
    length = panel_geometry[panel]["end"] - panel_geometry[panel]["start"]
    allowable = B1_ALLOWABLE_KIP_PER_FT * length
    for scenario in sorted(scenario_source):
        rows = [
            r for r in detail
            if r["panel"] == panel and r["scenario"] == scenario
        ]
        net = sum(float(r["base_reaction_kip_signed"]) for r in rows)
        sum_abs = sum(abs(float(r["base_reaction_kip_signed"])) for r in rows)
        demand = abs(net)
        scenario_checks.append({
            "panel": panel,
            "scenario": scenario,
            "net": net,
            "sum_abs": sum_abs,
            "demand": demand,
            "allowable": allowable,
            "utilization": demand / allowable,
            "status": "PASS" if demand <= allowable + 1e-8 else "FAIL",
        })

failures = [x for x in scenario_checks if x["status"] == "FAIL"]
governing_check = max(scenario_checks, key=lambda x: x["utilization"])
max_sum_abs = max(scenario_checks, key=lambda x: x["sum_abs"])

# Verify torsion-scaled pressure patterns exactly match their prescribed direct source.
torsion_checks = []
for torsion_case, source_case in [
    ("W09", "W01"), ("W10", "W01"), ("W11", "W03"), ("W12", "W03")
]:
    for panel in panel_geometry:
        for band in expected_bands:
            actual = direct[(source_case, panel, band)]["pressure"] * TORSION_SCALE
            torsion_checks.append((torsion_case, panel, band, actual))

report = [
    "A2 L2 B1 PANEL BASE SHEAR AUDIT",
    "=" * 78,
    "Basis: EOR Section 6.4 simple-beam wall-panel reaction; ASD wind pressures.",
    f"Roof deck support elevation h = {ROOF_HEIGHT_FT:.2f} ft.",
    f"B1 vendor allowable = {B1_ALLOWABLE_KIP_PER_FT:.2f} kip/ft of panel length.",
    "",
    "METHOD",
    "- For each wind pressure patch, calculate signed base reaction:",
    "    R_base = p_ASD * A_gross * (1 - z_centroid / h)",
    "- Sum signed patch reactions over all five bands for each panel/scenario.",
    "- Compare absolute net panel base shear with 1.40 kip/ft x panel length.",
    "- Also report sum of absolute patch reactions to expose cancellation.",
    "- Parapet band centroid is above roof deck elevation; its base reaction",
    "  therefore reverses sign under the EOR simple-beam equation.",
    "- Gross patch area is checked against panel length x band height.",
    "",
    "SCENARIO TREATMENT",
    "- W01-W08 use their supplied direct ASD panel pressure patches.",
    "- W09/W10 use W01 panel pressures scaled by 0.75.",
    "- W11/W12 use W03 panel pressures scaled by 0.75.",
    "- Torsional diaphragm nodal forces are not added to local wall pressure",
    "  patches; they are a separate diaphragm action under EOR Section 6.6.",
    "",
    "INPUT VALIDATION",
    f"- Wind patch rows: {len(wind_rows)}.",
    f"- Unique panels: {len(panel_geometry)}.",
    f"- Bands per panel/direct scenario: {len(expected_bands)}.",
    "- All patch areas match full panel length x band height within 0.02 sf: PASS.",
    "- No opening-area deductions are made in this audit.",
    f"- E1 schedule panel inventory matches wind geometry: {len(e1_panels)} panels, PASS.",
    f"- Torsion pressure mappings constructed: {len(torsion_checks)} patch records.",
    "",
    "RESULTS",
    f"- Panels checked: {len(panel_geometry)}.",
    f"- Scenarios checked per panel: 12.",
    f"- Panel/scenario B1 checks: {len(scenario_checks)}.",
    f"- Patch-level base reaction records: {len(detail)}.",
    f"- PASS checks: {len(scenario_checks)-len(failures)}.",
    f"- FAIL checks: {len(failures)}.",
    f"- Governing panel/scenario: {governing_check['panel']} / {governing_check['scenario']}.",
    f"- Governing signed base reaction: {governing_check['net']:.6f} kip.",
    f"- Governing absolute net base shear: {governing_check['demand']:.6f} kip.",
    f"- B1 allowable: {governing_check['allowable']:.6f} kip.",
    f"- Governing utilization: {governing_check['utilization']*100:.4f}%.",
    f"- Governing margin: {governing_check['allowable']-governing_check['demand']:.6f} kip.",
    f"- Maximum sum of absolute patch reactions: {max_sum_abs['sum_abs']:.6f} kip "
      f"({max_sum_abs['panel']} / {max_sum_abs['scenario']}).",
    "",
    "INTERPRETATION",
    "- B1 comparison uses the signed resultant of the panel's simple-beam base",
    "  reactions, not diaphragm spring reactions.",
    "- The sum of absolute patch reactions is a supplementary diagnostic and",
    "  is not substituted for the signed resultant in the B1 capacity check.",
    "- If any B1 check fails, the vendor source states panel redesign is outside",
    "  the present scope; do not silently increase connection capacity.",
    "",
    "LIMITATIONS",
    "- This checks the stated B1 panel-base shear allowable only.",
    "- It does not check foundation anchorage, local concrete, reinforcement,",
    "  panel flexure, out-of-plane panel design, or T1 tie-down uplift.",
    "- It assumes the supplied ASD pressures and patch areas are the governing",
    "  wall pressure basis and that h=28 ft is the EOR simple-beam support height.",
    "- It does not treat diaphragm E1 roof reactions as wall base shear.",
    "",
    "STATUS: " + ("PASS - all panel/scenario B1 checks within stated allowable." if not failures
                   else "FAIL - one or more panel/scenario B1 checks exceed stated allowable.")
]

OUTPUT_REPORT.write_text("\n".join(report) + "\n", encoding="utf-8")

print("\n".join(report))
if failures:
    print("\nFIRST 20 B1 FAILURES")
    for x in failures[:20]:
        print(
            f"{x['panel']} {x['scenario']}: demand={x['demand']:.6f} kip, "
            f"allowable={x['allowable']:.6f} kip, "
            f"utilization={x['utilization']*100:.2f}%"
        )

print("\nOUTPUT FILES")
print(OUTPUT_DETAIL)
print(OUTPUT_ENVELOPE)
print(OUTPUT_REPORT)
print("\nB1 BASE SHEAR AUDIT COMPLETE. SOURCE FILES WERE NOT MODIFIED.")