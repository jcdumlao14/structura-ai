import csv
from pathlib import Path
from collections import defaultdict

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
ANALYSIS = PROJECT / "analysis_work"
RUN_DIR = ANALYSIS / "A2_L2_D22_ASD_06W_20261210"
MESH_FILE = PROJECT / "mesh" / "bars" / "A2_L2_bar_elements.csv"

DETAIL_OUT = ANALYSIS / "L2_ASD_PL6_bar_capacity_detail_20261210.csv"
SUMMARY_OUT = ANALYSIS / "L2_ASD_PL6_bar_capacity_summary_20261210.csv"
TEXT_OUT = ANALYSIS / "L2_ASD_PL6_bar_capacity_report_20261210.txt"

SCENARIOS = [f"W{i:02d}" for i in range(1, 13)]
EXPECTED_BARS = 260
EXPECTED_RECORDS = 3120
EXPECTED_SECTION = "PL6x1/2"
EXPECTED_AREA = 3.0
ALLOW_TENSION = 90.0
ALLOW_COMPRESSION = 54.0

for p in (DETAIL_OUT, SUMMARY_OUT, TEXT_OUT):
    if p.exists():
        raise FileExistsError(f"Refusing to overwrite: {p}")

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

geometry = read_csv(MESH_FILE)
geometry_by_id = {r["bar_id"]: r for r in geometry}

if len(geometry) != EXPECTED_BARS or len(geometry_by_id) != EXPECTED_BARS:
    raise RuntimeError("L2 bar geometry count or unique ID count is not 260.")

detail = []
bar_envelope = {}
scenario_summary = {}
type_summary = defaultdict(lambda: {
    "max_tension": 0.0, "max_compression": 0.0,
    "tension_case": None, "compression_case": None, "count": 0
})

for scenario in SCENARIOS:
    path = RUN_DIR / f"{scenario}_bar_forces.csv"
    if not path.is_file():
        raise FileNotFoundError(path)

    rows = read_csv(path)
    if len(rows) != EXPECTED_BARS:
        raise RuntimeError(f"{scenario}: expected 260 force rows, found {len(rows)}")

    seen = set()
    max_t = None
    max_c = None

    for r in rows:
        bid = r["bar_id"]
        if bid in seen:
            raise RuntimeError(f"{scenario}: duplicate bar ID {bid}")
        seen.add(bid)

        if bid not in geometry_by_id:
            raise RuntimeError(f"{scenario}: force bar missing from geometry: {bid}")

        if r["trial_section"] != EXPECTED_SECTION:
            raise RuntimeError(f"{scenario}/{bid}: unexpected trial section {r['trial_section']}")

        area = float(r["trial_area_in2"])
        if abs(area - EXPECTED_AREA) > 1e-9:
            raise RuntimeError(f"{scenario}/{bid}: unexpected trial area {area}")

        g = geometry_by_id[bid]
        if r["line_id"] != g["line_id"] or r["bar_type"] != g["bar_type"]:
            raise RuntimeError(f"{scenario}/{bid}: line/type mismatch with mesh geometry")

        tension = float(r["tension_kip"])
        compression = float(r["compression_kip"])
        signed = float(r["axial_force_kip_tension_positive"])

        if tension < -1e-9 or compression < -1e-9:
            raise RuntimeError(f"{scenario}/{bid}: negative separated force")
        if abs(signed - (tension - compression)) > 1e-7:
            raise RuntimeError(f"{scenario}/{bid}: signed force does not reconcile")

        t_util = tension / ALLOW_TENSION
        c_util = compression / ALLOW_COMPRESSION
        t_status = "PASS" if tension <= ALLOW_TENSION + 1e-9 else "FAIL"
        c_status = "PASS" if compression <= ALLOW_COMPRESSION + 1e-9 else "FAIL"

        record = {
            "scenario": scenario,
            "bar_id": bid,
            "line_id": r["line_id"],
            "bar_type": r["bar_type"],
            "trial_section": r["trial_section"],
            "trial_area_in2": f"{area:.3f}",
            "length_ft": g["length_ft"],
            "signed_axial_force_kip": f"{signed:.9f}",
            "tension_kip": f"{tension:.9f}",
            "tension_allowable_kip": f"{ALLOW_TENSION:.3f}",
            "tension_utilization": f"{t_util:.9f}",
            "tension_status": t_status,
            "compression_kip": f"{compression:.9f}",
            "compression_allowable_kip": f"{ALLOW_COMPRESSION:.3f}",
            "compression_utilization": f"{c_util:.9f}",
            "compression_status": c_status,
        }
        detail.append(record)

        typ = r["bar_type"]
        ts = type_summary[typ]
        ts["count"] += 1
        if tension > ts["max_tension"]:
            ts["max_tension"] = tension
            ts["tension_case"] = (scenario, bid, r["line_id"])
        if compression > ts["max_compression"]:
            ts["max_compression"] = compression
            ts["compression_case"] = (scenario, bid, r["line_id"])

        if max_t is None or tension > max_t["force"]:
            max_t = {"force": tension, "bar": bid, "line": r["line_id"], "type": typ}
        if max_c is None or compression > max_c["force"]:
            max_c = {"force": compression, "bar": bid, "line": r["line_id"], "type": typ}

        current = bar_envelope.get(bid)
        if current is None:
            bar_envelope[bid] = {
                "bar_id": bid, "line_id": r["line_id"], "bar_type": typ,
                "max_tension": tension, "tension_scenario": scenario,
                "max_compression": compression, "compression_scenario": scenario
            }
        else:
            if tension > current["max_tension"]:
                current["max_tension"] = tension
                current["tension_scenario"] = scenario
            if compression > current["max_compression"]:
                current["max_compression"] = compression
                current["compression_scenario"] = scenario

    if len(seen) != EXPECTED_BARS:
        raise RuntimeError(f"{scenario}: incomplete unique bar coverage")

    scenario_summary[scenario] = (max_t, max_c)

if len(detail) != EXPECTED_RECORDS:
    raise RuntimeError(f"Expected {EXPECTED_RECORDS} records, got {len(detail)}")

with DETAIL_OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(detail[0].keys()))
    w.writeheader()
    w.writerows(detail)

bar_rows = []
for bid in sorted(bar_envelope):
    r = bar_envelope[bid]
    bar_rows.append({
        "bar_id": bid,
        "line_id": r["line_id"],
        "bar_type": r["bar_type"],
        "max_tension_kip": f"{r['max_tension']:.9f}",
        "tension_scenario": r["tension_scenario"],
        "tension_allowable_kip": f"{ALLOW_TENSION:.3f}",
        "max_compression_kip": f"{r['max_compression']:.9f}",
        "compression_scenario": r["compression_scenario"],
        "compression_allowable_kip": f"{ALLOW_COMPRESSION:.3f}",
        "status": "PASS" if r["max_tension"] <= ALLOW_TENSION and r["max_compression"] <= ALLOW_COMPRESSION else "FAIL"
    })

with SUMMARY_OUT.open("w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(bar_rows[0].keys()))
    w.writeheader()
    w.writerows(bar_rows)

worst_t = max(detail, key=lambda r: float(r["tension_utilization"]))
worst_c = max(detail, key=lambda r: float(r["compression_utilization"]))
failures = sum(
    r["tension_status"] == "FAIL" or r["compression_status"] == "FAIL"
    for r in detail
)

lines = [
    "L2 ASD PL6x1/2 CHORD / COLLECTOR CAPACITY AUDIT",
    "=" * 55,
    "Load basis: 0.6W ASD",
    "Trial section: PL6x1/2, area 3.00 in2",
    f"Allowable tension: {ALLOW_TENSION:.2f} kip",
    f"Allowable compression: {ALLOW_COMPRESSION:.2f} kip",
    f"Scenarios: {len(SCENARIOS)}",
    f"Bars per scenario: {EXPECTED_BARS}",
    f"Force records checked: {len(detail)}",
    f"Unique bar IDs: {len(bar_envelope)}",
    f"Failing bar-scenario records: {failures}",
    "",
    "GOVERNING TENSION",
    f"Scenario: {worst_t['scenario']}",
    f"Bar: {worst_t['bar_id']} ({worst_t['line_id']}, {worst_t['bar_type']})",
    f"Demand: {float(worst_t['tension_kip']):.6f} kip",
    f"Allowable: {ALLOW_TENSION:.2f} kip",
    f"Utilization: {float(worst_t['tension_utilization'])*100:.4f}%",
    "",
    "GOVERNING COMPRESSION",
    f"Scenario: {worst_c['scenario']}",
    f"Bar: {worst_c['bar_id']} ({worst_c['line_id']}, {worst_c['bar_type']})",
    f"Demand: {float(worst_c['compression_kip']):.6f} kip",
    f"Allowable: {ALLOW_COMPRESSION:.2f} kip",
    f"Utilization: {float(worst_c['compression_utilization'])*100:.4f}%",
    "",
    "BAR-TYPE ENVELOPES",
]

for typ in sorted(type_summary):
    r = type_summary[typ]
    lines.append(
        f"{typ}: max tension={r['max_tension']:.6f} kip at {r['tension_case']}; "
        f"max compression={r['max_compression']:.6f} kip at {r['compression_case']}"
    )

lines += [
    "",
    "IMPORTANT LIMITATION:",
    "This capacity audit applies to the PL6x1/2 trial model whose bar stiffness",
    "was based on 3.00 in2 for every bar. It does not validate a smaller section",
    "or a changed section assignment. Any section-area change requires a new",
    "analysis and force/capacity audit.",
    "",
    f"Detailed report: {DETAIL_OUT}",
    f"Per-bar envelope: {SUMMARY_OUT}",
]

TEXT_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")

print("\n".join(lines))
print("\nAUDIT COMPLETE. Reports created:")
print(DETAIL_OUT)
print(SUMMARY_OUT)
print(TEXT_OUT)