import csv
from pathlib import Path
from collections import defaultdict

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
ANALYSIS = PROJECT / "analysis_work"
RUN_DIR = ANALYSIS / "A2_L2_D22_ASD_06W_20261210"
CATALOG = PROJECT / "deck_zone_candidates.csv"

DETAIL_OUT = ANALYSIS / "L2_D22_ASD_06W_element_capacity_audit_20261210.csv"
SUMMARY_OUT = ANALYSIS / "L2_D22_ASD_06W_zone_capacity_summary_20261210.csv"
TEXT_OUT = ANALYSIS / "L2_D22_ASD_06W_capacity_summary_20261210.txt"

EXPECTED_ZONES = {
    "Z11", "Z12", "Z13", "Z21", "Z22", "Z23",
    "Z31", "Z32", "Z33", "Z41", "Z42", "Z43"
}
SCENARIOS = [f"W{i:02d}" for i in range(1, 13)]
EXPECTED_ELEMENTS_PER_SCENARIO = 1584
EXPECTED_TOTAL = len(SCENARIOS) * EXPECTED_ELEMENTS_PER_SCENARIO
DECK_CODE = "D22-36/4-2"

for path in (DETAIL_OUT, SUMMARY_OUT, TEXT_OUT):
    if path.exists():
        raise FileExistsError(f"Refusing to overwrite existing report: {path}")

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

if not RUN_DIR.is_dir():
    raise FileNotFoundError(f"ASD output directory missing: {RUN_DIR}")

catalog = read_csv(CATALOG)
capacity_by_zone = {}

for row in catalog:
    if row["deck_type"] == DECK_CODE:
        zone = row["zone"]
        if zone in capacity_by_zone:
            raise ValueError(f"Duplicate D22 catalog entry for {zone}")
        capacity_by_zone[zone] = float(row["ASD_shear_allowable_plf"])

if set(capacity_by_zone) != EXPECTED_ZONES:
    raise ValueError(
        f"Catalog zone mismatch. Found={sorted(capacity_by_zone)}"
    )

detail = []
zone_envelope = {}
scenario_envelope = {}
scenario_counts = {}
zone_counts = defaultdict(int)

print("=" * 100)
print("L2 D22-36/4-2 — ASD DECK SHEAR CAPACITY AUDIT")
print("=" * 100)
print("Demand source:", RUN_DIR)
print("Capacity source:", CATALOG)
print("Load basis: 0.6W ASD")
print("Deck:", DECK_CODE)
print()

for scenario in SCENARIOS:
    path = RUN_DIR / f"{scenario}_element_shear.csv"
    if not path.is_file():
        raise FileNotFoundError(path)

    rows = read_csv(path)
    if not rows:
        raise ValueError(f"Empty element result file: {path}")

    count = 0
    seen_elements = set()
    scenario_worst = None

    for row in rows:
        zone = row["zone"]
        if zone not in EXPECTED_ZONES:
            raise ValueError(f"{scenario}: unexpected zone {zone}")

        eid = row["element_id"]
        if eid in seen_elements:
            raise ValueError(f"{scenario}: duplicate element ID {eid}")
        seen_elements.add(eid)

        demand_signed = float(row["unit_shear_plf"])
        demand = abs(demand_signed)
        capacity = capacity_by_zone[zone]
        utilization = demand / capacity
        ratio = capacity / demand if demand > 0 else float("inf")
        status = "PASS" if demand <= capacity + 1e-9 else "FAIL"

        record = {
            "scenario": scenario,
            "element_id": eid,
            "zone": zone,
            "signed_unit_shear_plf": f"{demand_signed:.9f}",
            "absolute_unit_shear_plf": f"{demand:.9f}",
            "ASD_allowable_plf": f"{capacity:.9f}",
            "utilization": f"{utilization:.9f}",
            "capacity_demand_ratio": f"{ratio:.9f}",
            "status": status,
        }
        detail.append(record)
        count += 1
        zone_counts[zone] += 1

        if zone not in zone_envelope or demand > zone_envelope[zone]["demand"]:
            zone_envelope[zone] = {
                "zone": zone,
                "scenario": scenario,
                "element_id": eid,
                "demand": demand,
                "capacity": capacity,
                "utilization": utilization,
                "ratio": ratio,
                "status": status,
            }

        if scenario_worst is None or demand > scenario_worst["demand"]:
            scenario_worst = {
                "scenario": scenario,
                "zone": zone,
                "element_id": eid,
                "demand": demand,
                "capacity": capacity,
                "utilization": utilization,
                "status": status,
            }

    if count != EXPECTED_ELEMENTS_PER_SCENARIO:
        raise RuntimeError(
            f"{scenario}: expected {EXPECTED_ELEMENTS_PER_SCENARIO} elements, found {count}"
        )

    scenario_counts[scenario] = count
    scenario_envelope[scenario] = scenario_worst

if len(detail) != EXPECTED_TOTAL:
    raise RuntimeError(
        f"Expected {EXPECTED_TOTAL} total records, found {len(detail)}"
    )

if set(zone_envelope) != EXPECTED_ZONES:
    raise RuntimeError(
        f"Missing zone results: {sorted(EXPECTED_ZONES - set(zone_envelope))}"
    )

if any(zone_counts[z] != EXPECTED_TOTAL // len(EXPECTED_ZONES)
       for z in EXPECTED_ZONES):
    print("NOTE: Element counts differ by zone; inspect detailed report.")

with DETAIL_OUT.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(detail[0].keys()))
    writer.writeheader()
    writer.writerows(detail)

zone_summary = []
for zone in sorted(EXPECTED_ZONES):
    item = zone_envelope[zone]
    zone_summary.append({
        "zone": zone,
        "deck_code": DECK_CODE,
        "governing_scenario": item["scenario"],
        "governing_element_id": item["element_id"],
        "max_abs_unit_shear_plf": f"{item['demand']:.6f}",
        "ASD_allowable_plf": f"{item['capacity']:.6f}",
        "utilization": f"{item['utilization']:.6f}",
        "capacity_demand_ratio": f"{item['ratio']:.6f}",
        "status": item["status"],
        "element_records_across_scenarios": zone_counts[zone],
    })

with SUMMARY_OUT.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(zone_summary[0].keys()))
    writer.writeheader()
    writer.writerows(zone_summary)

passes = sum(r["status"] == "PASS" for r in detail)
failures = len(detail) - passes
worst = max(detail, key=lambda r: float(r["utilization"]))
worst_zone = min(zone_summary, key=lambda r: float(r["capacity_demand_ratio"]))

lines = [
    "L2 D22-36/4-2 — ASD DECK SHEAR CAPACITY AUDIT",
    "=" * 52,
    "Load basis: 0.6W ASD",
    f"Deck code: {DECK_CODE}",
    f"Scenarios: {len(SCENARIOS)}",
    f"Elements per scenario: {EXPECTED_ELEMENTS_PER_SCENARIO}",
    f"Total element-scenario checks: {len(detail)}",
    f"Zones: {len(EXPECTED_ZONES)}",
    "",
    f"Passing element checks: {passes}",
    f"Failing element checks: {failures}",
    f"Overall governing scenario: {worst['scenario']}",
    f"Overall governing zone: {worst['zone']}",
    f"Overall governing element: {worst['element_id']}",
    f"Maximum ASD unit shear: {float(worst['absolute_unit_shear_plf']):.6f} plf",
    f"Applicable ASD allowable: {float(worst['ASD_allowable_plf']):.6f} plf",
    f"Maximum utilization: {float(worst['utilization'])*100:.4f}%",
    f"Minimum capacity/demand ratio: {float(worst_zone['capacity_demand_ratio']):.6f}",
    "",
    "ZONE-BY-ZONE ENVELOPE",
]

for r in zone_summary:
    lines.append(
        f"{r['zone']}: {r['max_abs_unit_shear_plf']} plf | "
        f"{r['governing_scenario']} | element {r['governing_element_id']} | "
        f"capacity {r['ASD_allowable_plf']} plf | "
        f"utilization {float(r['utilization'])*100:.3f}% | {r['status']}"
    )

lines += [
    "",
    "SCENARIO GLOBAL MAXIMA",
]

for scenario in SCENARIOS:
    r = scenario_envelope[scenario]
    lines.append(
        f"{scenario}: {r['demand']:.6f} plf | zone {r['zone']} | "
        f"element {r['element_id']} | {r['status']}"
    )

lines += [
    "",
    "Interpretation:",
    "This audit compares the 0.6W ASD finite-element unit-shear demands",
    "against the D22-36/4-2 ASD allowable shear capacity for each zone.",
    "It is a deck shear-capacity check only; it does not establish",
    "fastener, span, diaphragm detailing, or final design compliance.",
    "",
    f"Detailed element report: {DETAIL_OUT}",
    f"Zone summary report: {SUMMARY_OUT}",
]

TEXT_OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")

print("\n".join(lines))
print()
print("AUDIT REPORTS CREATED:")
print(DETAIL_OUT)
print(SUMMARY_OUT)
print(TEXT_OUT)
print()
print("AUDIT COMPLETE.")