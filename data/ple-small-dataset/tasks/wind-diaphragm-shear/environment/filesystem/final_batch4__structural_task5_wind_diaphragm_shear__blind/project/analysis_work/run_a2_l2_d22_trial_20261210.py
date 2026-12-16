from pathlib import Path
import subprocess
import sys

project = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
analysis = project / "analysis_work"

original = analysis / "solve_a2_l2_preliminary.py"
new_solver = analysis / "solve_a2_l2_d22_trial_20261210.py"
output = analysis / "A2_L2_D22_36_4_2_trial_20261210"

catalog = project / "deck_zone_candidates.csv"

if not original.is_file():
    raise FileNotFoundError(original)

if not catalog.is_file():
    raise FileNotFoundError(catalog)

if new_solver.exists() or output.exists():
    raise FileExistsError("D22 solver or output already exists; refusing to overwrite.")

# Verify the source deck candidate records before cloning.
import csv

with catalog.open("r", newline="", encoding="utf-8-sig") as f:
    candidates = list(csv.DictReader(f))

d22 = [r for r in candidates if r.get("deck_type") == "D22-36/4-2"]
zones = {r["zone"] for r in d22}

expected_zones = {
    "Z11", "Z12", "Z13", "Z21", "Z22", "Z23",
    "Z31", "Z32", "Z33", "Z41", "Z42", "Z43"
}

if zones != expected_zones or len(d22) != 12:
    raise RuntimeError(
        f"D22 catalog verification failed: {len(d22)} rows, zones={sorted(zones)}"
    )

for row in d22:
    expected_g = 20.47 if row["zone"] == "Z22" else 17.80
    actual_g = float(row["Gprime_kip_per_in"])
    capacity = float(row["ASD_shear_allowable_plf"])

    if abs(actual_g - expected_g) > 1e-6:
        raise RuntimeError(
            f"Unexpected D22 stiffness for {row['zone']}: {actual_g}"
        )

    if abs(capacity - 417.0213) > 1e-4:
        raise RuntimeError(
            f"Unexpected D22 capacity for {row['zone']}: {capacity}"
        )

source = original.read_text(encoding="utf-8")

# Each replacement is deliberately exact and must occur exactly once.
replacements = [
    (
        'OUT = PROJECT / "analysis_work" / "A2_L2_preliminary_trial_20261210"',
        'OUT = PROJECT / "analysis_work" / "A2_L2_D22_36_4_2_trial_20261210"',
        "output directory"
    ),
    (
        'print("Trial deck: maximum listed Gprime per zone (preliminary only)")',
        'print("Trial deck: D22-36/4-2 in all 12 zones (preliminary only)")',
        "run description"
    ),
    (
        '''        selected_deck[zone] = max(
            options, key=lambda r: num(r, "Gprime_kip_per_in")
        )''',
        '''        selected = next(
            (r for r in options if r["deck_type"] == "D22-36/4-2"),
            None
        )
        if selected is None:
            raise ValueError(
                f"D22-36/4-2 is missing for zone {zone}"
            )
        selected_deck[zone] = selected''',
        "deck selection rule"
    ),
    (
        '"selection_basis": "maximum_Gprime_trial_not_final_design"',
        '"selection_basis": "D22-36/4-2_uniform_trial_not_final_design"',
        "deck selection metadata"
    ),
    (
        '"deck_trial_basis": "maximum_Gprime_per_zone"',
        '"deck_trial_basis": "D22-36/4-2_uniform_trial"',
        "scenario metadata"
    ),
    (
        '"deck_trial_selection": "maximum Gprime listed in deck_zone_candidates.csv for each zone"',
        '"deck_trial_selection": "D22-36/4-2 in all 12 zones; zone-specific span-adjusted Gprime"',
        "run metadata"
    ),
]

for old, new, label in replacements:
    count = source.count(old)
    if count != 1:
        raise RuntimeError(
            f"Expected exactly one occurrence of {label}; found {count}. "
            "No solver copy was created."
        )
    source = source.replace(old, new, 1)

# Keep the new run clearly identified as a separate preliminary trial.
new_solver.write_text(source, encoding="utf-8")

print("=" * 90)
print("D22 TRIAL SOLVER CREATED")
print("=" * 90)
print("Original solver:", original)
print("New solver:", new_solver)
print("Output folder:", output)
print("Verified D22 zone records:", len(d22))
print("Verified zones:", ", ".join(sorted(zones)))
print("Verified Z22 Gprime: 20.47 kip/in")
print("Verified other-zone Gprime: 17.80 kip/in")
print("Verified ASD capacity: 417.0213 plf")
print("Original solver was not modified.")
print()
print("Starting separate L2 D22 trial...")
print("=" * 90)

result = subprocess.run(
    [sys.executable, str(new_solver)],
    cwd=str(project),
    check=False
)

if result.returncode != 0:
    raise SystemExit(
        f"D22 trial solver exited with return code {result.returncode}"
    )

if not output.is_dir():
    raise RuntimeError("Solver returned successfully but output folder is missing.")

summary = output / "scenario_summary.csv"
metadata = output / "run_metadata.json"

if not summary.is_file() or not metadata.is_file():
    raise RuntimeError("Expected summary or metadata file is missing.")

with summary.open("r", newline="", encoding="utf-8-sig") as f:
    result_rows = list(csv.DictReader(f))

if len(result_rows) != 12:
    raise RuntimeError(
        f"Expected 12 scenario results, found {len(result_rows)}"
    )

print()
print("=" * 90)
print("D22 TRIAL OUTPUT VERIFIED")
print("=" * 90)
print("Scenario results:", len(result_rows))
print("Summary:", summary)
print("Metadata:", metadata)
print("Output folder:", output)
