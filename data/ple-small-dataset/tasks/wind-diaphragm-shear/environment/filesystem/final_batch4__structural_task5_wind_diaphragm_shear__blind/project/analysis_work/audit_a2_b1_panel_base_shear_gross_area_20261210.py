import csv
from pathlib import Path
from collections import defaultdict

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
ANALYSIS = PROJECT / "analysis_work"

WIND_FILE = PROJECT / "wind_panel_band_asd_W01-W08.csv"
E1_FILE = ANALYSIS / "A2_L2_E1_preliminary_embed_schedule_20261210.csv"

OUT_DETAIL = ANALYSIS / "A2_L2_B1_panel_base_shear_gross_area_detail_20261210.csv"
OUT_ENVELOPE = ANALYSIS / "A2_L2_B1_panel_base_shear_gross_area_envelope_20261210.csv"
OUT_REPORT = ANALYSIS / "A2_L2_B1_panel_base_shear_gross_area_audit_20261210.txt"

H_FT = 28.0
B1_ALLOWABLE_KIP_PER_FT = 1.40
TORSION_SCALE = 0.75
AREA_TOL = 0.02

def read_csv(path):
    if not path.exists():
        raise FileNotFoundError(path)
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

for path in (OUT_DETAIL, OUT_ENVELOPE, OUT_REPORT):
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite: {path}")

wind = read_csv(WIND_FILE)
e1 = read_csv(E1_FILE)

if len(wind) != 2520:
    raise ValueError(f"Expected 2520 source rows, got {len(wind)}")

# Establish current panel geometry.
geometry = {}
for r in wind:
    panel = r["panel"]
    g = {
        "line": r["line"],
        "start": float(r["station_start_ft"]),
        "end": float(r["station_end_ft"]),
    }
    if panel in geometry and geometry[panel] != g:
        raise ValueError(f"Inconsistent geometry for {panel}")
    geometry[panel] = g

if len(geometry) != 63:
    raise ValueError(f"Expected 63 panels, found {len(geometry)}")

if {r["panel"] for r in e1} != set(geometry):
    raise ValueError("E1 panel inventory does not match wind geometry.")

# Retain pressure/elevation data, but reconstruct gross patch areas.
patches = {}
reduced_area_records = []
bands_expected = {"B1", "B2", "B3", "B4", "P"}

for r in wind:
    scenario = r["scenario"]
    panel = r["panel"]
    band = r["band"]
    key = (scenario, panel, band)

    if key in patches:
        raise ValueError(f"Duplicate patch {key}")

    length = geometry[panel]["end"] - geometry[panel]["start"]
    bottom = float(r["band_bottom_ft"])
    top = float(r["band_top_ft"])
    height = top - bottom

    if height <= 0:
        raise ValueError(f"Invalid band height for {key}")

    gross_area = length * height
    source_area = float(r["exposed_area_sf"])
    removed_area = gross_area - source_area

    if source_area > gross_area + AREA_TOL:
        raise ValueError(
            f"Source area exceeds gross area for {key}: "
            f"{source_area} > {gross_area}"
        )

    if removed_area > AREA_TOL:
        reduced_area_records.append({
            "scenario": scenario,
            "panel": panel,
            "band": band,
            "source_area": source_area,
            "gross_area": gross_area,
            "removed_area": removed_area,
        })

    patches[key] = {
        "line": r["line"],
        "length": length,
        "bottom": bottom,
        "top": top,
        "centroid": (bottom + top) / 2.0,
        "pressure": float(r["asd_pressure_psf"]),
        "source_area": source_area,
        "gross_area": gross_area,
        "removed_area": removed_area,
    }

bands_by_panel_scenario = defaultdict(set)
for scenario, panel, band in patches:
    bands_by_panel_scenario[(scenario, panel)].add(band)

for key, bands in bands_by_panel_scenario.items():
    if bands != bands_expected:
        raise ValueError(f"Unexpected band set for {key}: {sorted(bands)}")

direct_scenarios = sorted({r["scenario"] for r in wind})
if direct_scenarios != [f"W{i:02d}" for i in range(1, 9)]:
    raise ValueError(f"Unexpected direct scenarios: {direct_scenarios}")

# EOR 6.6 torsional cases: principal-axis pressure pattern scaled by 0.75.
scenario_map = {
    **{f"W{i:02d}": (f"W{i:02d}", 1.0) for i in range(1, 9)},
    "W09": ("W01", TORSION_SCALE),
    "W10": ("W01", TORSION_SCALE),
    "W11": ("W03", TORSION_SCALE),
    "W12": ("W03", TORSION_SCALE),
}

detail = []
envelope = []
all_checks = []

for panel in sorted(geometry, key=lambda p: (geometry[p]["line"], geometry[p]["start"])):
    g = geometry[panel]
    length = g["end"] - g["start"]
    allowable = B1_ALLOWABLE_KIP_PER_FT * length
    panel_results = []

    for scenario, (source_scenario, scale) in sorted(scenario_map.items()):
        band_reactions = []

        for band in sorted(bands_expected):
            p = patches[(source_scenario, panel, band)]
            pressure = p["pressure"] * scale

            # EOR 6.4:
            # R_base = p * A_gross * (1 - z_centroid / h)
            # psf * sf -> lb; divide by 1000 -> kip.
            base_reaction = (
                pressure * p["gross_area"] *
                (1.0 - p["centroid"] / H_FT) / 1000.0
            )

            band_reactions.append(base_reaction)

            detail.append({
                "scenario": scenario,
                "pressure_source_scenario": source_scenario,
                "pressure_scale": scale,
                "panel": panel,
                "line": g["line"],
                "band": band,
                "panel_length_ft": round(length, 4),
                "band_bottom_ft": round(p["bottom"], 4),
                "band_top_ft": round(p["top"], 4),
                "band_centroid_z_ft": round(p["centroid"], 4),
                "asd_pressure_psf": round(pressure, 6),
                "source_exposed_area_sf": round(p["source_area"], 4),
                "reconstructed_gross_area_sf": round(p["gross_area"], 4),
                "source_area_reduction_sf": round(p["removed_area"], 4),
                "area_used_for_B1_sf": round(p["gross_area"], 4),
                "base_reaction_kip_signed": round(base_reaction, 8),
                "equation": "p_ASD*A_gross*(1-z_centroid/h)",
                "roof_height_ft": H_FT,
            })

        net = sum(band_reactions)
        sum_abs = sum(abs(x) for x in band_reactions)
        demand = abs(net)
        utilization = demand / allowable
        status = "PASS" if demand <= allowable + 1e-9 else "FAIL"

        result = {
            "scenario": scenario,
            "source_scenario": source_scenario,
            "scale": scale,
            "net": net,
            "sum_abs": sum_abs,
            "demand": demand,
            "allowable": allowable,
            "utilization": utilization,
            "status": status,
        }
        panel_results.append(result)
        all_checks.append((panel, result))

    gov = max(panel_results, key=lambda x: x["demand"])
    envelope.append({
        "panel": panel,
        "line": g["line"],
        "panel_length_ft": round(length, 4),
        "governing_scenario": gov["scenario"],
        "pressure_source_scenario": gov["source_scenario"],
        "pressure_scale": gov["scale"],
        "governing_signed_base_reaction_kip": round(gov["net"], 8),
        "max_absolute_net_base_shear_kip": round(gov["demand"], 8),
        "sum_absolute_patch_reactions_kip": round(gov["sum_abs"], 8),
        "B1_allowable_kip_per_ft": B1_ALLOWABLE_KIP_PER_FT,
        "B1_allowable_kip": round(allowable, 6),
        "utilization_pct": round(gov["utilization"] * 100, 4),
        "margin_kip": round(allowable - gov["demand"], 8),
        "status": gov["status"],
    })

with OUT_DETAIL.open("w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(detail[0].keys()))
    w.writeheader()
    w.writerows(detail)

with OUT_ENVELOPE.open("w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(envelope[0].keys()))
    w.writeheader()
    w.writerows(envelope)

failures = [(p, r) for p, r in all_checks if r["status"] == "FAIL"]
governing = max(all_checks, key=lambda x: x[1]["utilization"])
max_abs_patch = max(all_checks, key=lambda x: x[1]["sum_abs"])
max_removed = max(reduced_area_records, key=lambda x: x["removed_area"]) if reduced_area_records else None

# Verify direct and torsion pressure sources are available for every panel/band.
torsion_mapping_count = 0
for scenario, (source, scale) in scenario_map.items():
    if scenario in ("W09", "W10", "W11", "W12"):
        for panel in geometry:
            for band in bands_expected:
                _ = patches[(source, panel, band)]["pressure"] * scale
                torsion_mapping_count += 1

lines = [
    "A2 L2 B1 PANEL BASE SHEAR AUDIT - GROSS WALL AREA",
    "=" * 78,
    "Basis: EOR Section 6.4 simple-beam panel reaction; ASD wind pressure.",
    f"Roof deck support height h = {H_FT:.2f} ft.",
    f"B1 vendor allowable = {B1_ALLOWABLE_KIP_PER_FT:.2f} kip/ft of panel length.",
    "",
    "CORRECTED AREA METHOD",
    "- Use the source CSV ASD pressure and band elevation limits.",
    "- Reconstruct gross patch area as panel length x full band height.",
    "- Do not use source exposed_area_sf as the B1 force area where it is reduced.",
    "- This retains pressure on opening areas as required by EOR Section 6.3.",
    "- Source exposed_area_sf is retained only as an audit diagnostic.",
    "",
    "BASE REACTION METHOD",
    "- R_base = p_ASD * A_gross * (1 - z_centroid/h).",
    "- Sum signed patch reactions for each panel and scenario.",
    "- Compare absolute net base reaction with 1.40 kip/ft x panel length.",
    "- Also report sum of absolute patch reactions to show cancellation.",
    "- A parapet patch with centroid above h produces a reverse-sign base reaction.",
    "",
    "SCENARIO MAPPING",
    "- W01-W08: supplied direct ASD pressure patterns.",
    "- W09/W10: W01 pressures scaled by 0.75.",
    "- W11/W12: W03 pressures scaled by 0.75.",
    "- Torsional diaphragm nodal forces are not local wall pressure patches.",
    "",
    "AREA DIAGNOSTIC",
    f"- Source wind rows: {len(wind)}.",
    f"- Unique panels: {len(geometry)}.",
    f"- Patch records with source area below gross area: {len(reduced_area_records)}.",
    f"- Maximum source area reduction: "
    + (f"{max_removed['removed_area']:.3f} sf at {max_removed['panel']} {max_removed['band']} {max_removed['scenario']}."
       if max_removed else "0 sf."),
    "- All B1 forces in this audit use reconstructed gross area.",
    "",
    "CHECK RESULTS",
    f"- Panels checked: {len(geometry)}.",
    f"- Scenarios per panel: 12.",
    f"- Panel/scenario checks: {len(all_checks)}.",
    f"- Patch-level reaction records: {len(detail)}.",
    f"- PASS: {len(all_checks)-len(failures)}.",
    f"- FAIL: {len(failures)}.",
    f"- Torsion-scaled patch mappings: {torsion_mapping_count}.",
    f"- Governing panel/scenario: {governing[0]} / {governing[1]['scenario']}.",
    f"- Governing signed base reaction: {governing[1]['net']:.6f} kip.",
    f"- Governing absolute net base shear: {governing[1]['demand']:.6f} kip.",
    f"- B1 allowable: {governing[1]['allowable']:.6f} kip.",
    f"- Governing utilization: {governing[1]['utilization']*100:.4f}%.",
    f"- Governing margin: {governing[1]['allowable']-governing[1]['demand']:.6f} kip.",
    f"- Largest sum of absolute patch reactions: {max_abs_patch[1]['sum_abs']:.6f} kip "
    f"at {max_abs_patch[0]} / {max_abs_patch[1]['scenario']}.",
    "",
    "LIMITATIONS",
    "- This audits the stated B1 base shear allowable only.",
    "- It does not check foundation anchorage, local concrete, panel reinforcement,",
    "  panel flexure, out-of-plane design, or T1 tie-down uplift.",
    "- The source pressure values themselves are not independently re-derived here.",
    "- The 0.75 pressure scaling for torsional scenarios follows the stated EOR",
    "  principal-axis torsion procedure; torsional diaphragm forces are separate.",
    "",
    "STATUS: " + (
        "PASS - all panel/scenario checks within stated B1 allowable."
        if not failures else
        "FAIL - one or more panel/scenario checks exceed stated B1 allowable."
    ),
]

OUT_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

print("\n".join(lines))

if failures:
    print("\nFIRST 25 B1 FAILURES")
    for panel, r in failures[:25]:
        print(
            f"{panel} {r['scenario']}: demand={r['demand']:.6f} kip, "
            f"allowable={r['allowable']:.6f} kip, "
            f"utilization={r['utilization']*100:.2f}%"
        )

print("\nGOVERNING PANEL ENVELOPES")
for r in sorted(envelope, key=lambda x: x["utilization_pct"], reverse=True)[:12]:
    print(
        f"{r['panel']:5s} {r['governing_scenario']} "
        f"V={r['max_absolute_net_base_shear_kip']:.4f} kip "
        f"allow={r['B1_allowable_kip']:.4f} kip "
        f"util={r['utilization_pct']:.2f}% {r['status']}"
    )

print("\nOUTPUT FILES")
print(OUT_DETAIL)
print(OUT_ENVELOPE)
print(OUT_REPORT)
print("\nGROSS-AREA B1 AUDIT COMPLETE. SOURCE FILES WERE NOT MODIFIED.")