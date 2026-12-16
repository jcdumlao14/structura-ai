import csv
from pathlib import Path

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
results = project / "analysis_work" / "A2_L2_preliminary_trial_20261210"
candidate_file = project / "deck_zone_candidates.csv"
output_file = project / "analysis_work" / "L2_deck_zone_capacity_screen_20261210.csv"

scenarios = [f"W{i:02d}" for i in range(1, 13)]
envelope = {}

for scenario in scenarios:
    path = results / f"{scenario}_element_shear.csv"
    if not path.exists():
        raise FileNotFoundError(path)

    with path.open("r", newline="", encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            zone = row["zone"]
            shear = abs(float(row["unit_shear_plf"]))
            current = envelope.get(zone)

            if current is None or shear > current["max_abs_shear_plf"]:
                envelope[zone] = {
                    "zone": zone,
                    "max_abs_shear_plf": shear,
                    "governing_scenario": scenario,
                    "governing_element_id": row["element_id"],
                    "trial_Gprime_kip_per_in": float(row["Gprime_kip_per_in"]),
                }

with candidate_file.open("r", newline="", encoding="utf-8-sig") as f:
    candidates = list(csv.DictReader(f))

rows = []
print("=" * 100)
print("L2 PRELIMINARY DECK CAPACITY SCREEN — ALL 12 WIND SCENARIOS")
print("=" * 100)
print("IMPORTANT: demands come from the maximum-Gprime trial model.")
print("This is a preliminary capacity screen, NOT final deck selection.")
print()

for zone in sorted(envelope):
    demand = envelope[zone]
    zone_candidates = [r for r in candidates if r["zone"] == zone]

    if not zone_candidates:
        raise ValueError(f"No deck candidates found for {zone}")

    qualifying = []
    for c in zone_candidates:
        capacity = float(c["ASD_shear_allowable_plf"])
        cost = float(c["installed_zone_cost"])
        passes = capacity >= demand["max_abs_shear_plf"]

        record = {
            "zone": zone,
            "max_abs_shear_plf": demand["max_abs_shear_plf"],
            "governing_scenario": demand["governing_scenario"],
            "governing_element_id": demand["governing_element_id"],
            "trial_Gprime_kip_per_in": demand["trial_Gprime_kip_per_in"],
            "deck_type": c["deck_type"],
            "ASD_shear_allowable_plf": capacity,
            "installed_cost_per_sf": float(c["installed_cost_per_sf"]),
            "installed_zone_cost": cost,
            "capacity_demand_ratio": capacity / demand["max_abs_shear_plf"],
            "capacity_screen": "PASS" if passes else "FAIL",
        }
        rows.append(record)

        if passes:
            qualifying.append(record)

    qualifying.sort(key=lambda x: (x["installed_zone_cost"], x["deck_type"]))

    print(f"{zone}: demand={demand['max_abs_shear_plf']:.2f} plf "
          f"({demand['governing_scenario']}, element {demand['governing_element_id']})")

    if qualifying:
        best = qualifying[0]
        print(f"  Lowest-cost capacity-screen pass: {best['deck_type']}")
        print(f"  ASD capacity={best['ASD_shear_allowable_plf']:.2f} plf; "
              f"ratio={best['capacity_demand_ratio']:.3f}; "
              f"zone cost=${best['installed_zone_cost']:,.2f}")
    else:
        print("  NO CANDIDATE PASSES the preliminary capacity screen.")

    print()

with output_file.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)

print("=" * 100)
print(f"Zones screened: {len(envelope)}")
print(f"Candidate comparisons: {len(rows)}")
print(f"Report: {output_file}")
print("Original project inputs and solver outputs were not modified.")
