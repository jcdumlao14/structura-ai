import csv
from pathlib import Path
from collections import defaultdict

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
run_dir = project / "analysis_work" / "A2_L2_D22_36_4_2_trial_20261210"
catalog_path = project / "deck_zone_candidates.csv"
out_path = project / "analysis_work" / "L2_D22_zone_capacity_audit_20261210.csv"

expected_zones = {
    "Z11", "Z12", "Z13", "Z21", "Z22", "Z23",
    "Z31", "Z32", "Z33", "Z41", "Z42", "Z43"
}
scenarios = [f"W{i:02d}" for i in range(1, 13)]

if out_path.exists():
    raise FileExistsError(f"Refusing to overwrite: {out_path}")

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

catalog = read_csv(catalog_path)
capacity_by_zone = {}

for row in catalog:
    if row["deck_type"] == "D22-36/4-2":
        zone = row["zone"]
        if zone in capacity_by_zone:
            raise ValueError(f"Duplicate D22 record for {zone}")
        capacity_by_zone[zone] = float(row["ASD_shear_allowable_plf"])

if set(capacity_by_zone) != expected_zones:
    raise ValueError(
        f"Unexpected D22 catalog zones: {sorted(capacity_by_zone)}"
    )

envelope = {}
scenario_max = {}
total_rows = 0

for scenario in scenarios:
    path = run_dir / f"{scenario}_element_shear.csv"
    if not path.is_file():
        raise FileNotFoundError(path)

    rows = read_csv(path)
    if not rows:
        raise ValueError(f"No element rows in {path}")

    scenario_max_value = -1.0
    scenario_max_record = None

    for row in rows:
        zone = row["zone"]
        if zone not in expected_zones:
            raise ValueError(f"Unexpected zone {zone} in {path}")

        demand = abs(float(row["unit_shear_plf"]))
        eid = row["element_id"]
        total_rows += 1

        if demand > scenario_max_value:
            scenario_max_value = demand
            scenario_max_record = (zone, eid)

        if zone not in envelope or demand > envelope[zone]["demand"]:
            envelope[zone] = {
                "demand": demand,
                "scenario": scenario,
                "element_id": eid
            }

    scenario_max[scenario] = (scenario_max_value, scenario_max_record)

if set(envelope) != expected_zones:
    raise ValueError(
        f"Missing zones in FE results: {sorted(expected_zones - set(envelope))}"
    )

results = []
for zone in sorted(expected_zones):
    item = envelope[zone]
    capacity = capacity_by_zone[zone]
    demand = item["demand"]
    ratio = capacity / demand if demand > 0 else float("inf")

    results.append({
        "zone": zone,
        "deck_code": "D22-36/4-2",
        "governing_scenario": item["scenario"],
        "governing_element_id": item["element_id"],
        "max_abs_unit_shear_plf": f"{demand:.6f}",
        "ASD_allowable_plf": f"{capacity:.4f}",
        "capacity_demand_ratio": f"{ratio:.6f}",
        "utilization": f"{demand / capacity:.6f}",
        "capacity_screen": "PASS" if demand <= capacity else "FAIL"
    })

fields = list(results[0].keys())
with out_path.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(results)

print("=" * 100)
print("L2 D22-36/4-2 ZONE-BY-ZONE ASD CAPACITY AUDIT")
print("=" * 100)
print("Demand source: actual D22 L2 FE rerun, all 12 wind scenarios")
print("Capacity source: project deck_zone_candidates.csv")
print("D22 allowable: 417.0213 plf")
print()

for row in results:
    print(
        f"{row['zone']}: demand={float(row['max_abs_unit_shear_plf']):.2f} plf "
        f"({row['governing_scenario']}, element {row['governing_element_id']}) | "
        f"capacity={float(row['ASD_allowable_plf']):.2f} plf | "
        f"ratio={float(row['capacity_demand_ratio']):.3f} | "
        f"{row['capacity_screen']}"
    )

print()
print("=" * 100)
print("SCENARIO GLOBAL MAXIMA")
print("=" * 100)
for scenario, (demand, record) in scenario_max.items():
    print(
        f"{scenario}: {demand:.2f} plf | zone {record[0]} | "
        f"element {record[1]}"
    )

passes = sum(r["capacity_screen"] == "PASS" for r in results)
fails = len(results) - passes
worst = min(results, key=lambda r: float(r["capacity_demand_ratio"]))

print()
print("=" * 100)
print("AUDIT SUMMARY")
print("=" * 100)
print(f"Scenarios: {len(scenarios)}")
print(f"Element result rows checked: {total_rows}")
print(f"Zones checked: {len(results)}")
print(f"Capacity-screen passes: {passes}")
print(f"Capacity-screen failures: {fails}")
print(
    f"Lowest capacity/demand ratio: {worst['zone']} = "
    f"{float(worst['capacity_demand_ratio']):.3f}"
)
print("Report:", out_path)
print()
print("This is an ASD deck shear-capacity screen, not final design approval.")
