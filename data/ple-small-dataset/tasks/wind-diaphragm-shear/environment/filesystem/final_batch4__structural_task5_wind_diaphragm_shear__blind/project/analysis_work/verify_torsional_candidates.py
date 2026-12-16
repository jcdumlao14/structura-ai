import csv
from pathlib import Path

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
LOADS = PROJECT / "mesh" / "loads"

DIRECT = LOADS / "candidate_roof_reactions_20261209"
TORSION = LOADS / "candidate_torsional_roof_reactions_20261210"

EXPECTED_COUPLES = {
    "W09": 3577.132275024,
    "W10": -3577.132275024,
    "W11": 1365.046812129,
    "W12": -1365.046812129,
}
BASE_SCENARIO = {
    "W09": "W01",
    "W10": "W01",
    "W11": "W03",
    "W12": "W03",
}

def read_load(path):
    result = {}
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            nid = int(r["node_id"])
            result[nid] = (
                float(r["x_ft"]),
                float(r["y_ft"]),
                float(r["Fx_kip"]),
                float(r["Fy_kip"]),
            )
    return result

def sums(load):
    fx = fy = mz = 0.0
    for x, y, fxi, fyi in load.values():
        fx += fxi
        fy += fyi
        mz += x * fyi - y * fxi
    return fx, fy, mz

def candidate_path(folder, level, scenario, torsional):
    suffix = (
        f"A2_{level}_{scenario}_torsional_roof_reaction_candidate.csv"
        if torsional else
        f"A2_{level}_{scenario}_roof_reaction_candidate.csv"
    )
    path = folder / suffix
    if not path.exists():
        raise FileNotFoundError(path)
    return path

def audit(level, scenario):
    base_scenario = BASE_SCENARIO[scenario]
    base_path = candidate_path(DIRECT, level, base_scenario, False)
    total_path = candidate_path(TORSION, level, scenario, True)

    base = read_load(base_path)
    total = read_load(total_path)

    base_sums = sums(base)
    total_sums = sums(total)

    # Candidate torsion file should contain 0.75 * principal-axis
    # baseline plus the pure torsional couple distributed to all mesh nodes.
    added = {}
    max_node_fx_error = 0.0
    max_node_fy_error = 0.0
    max_coordinate_error = 0.0

    for nid, (x, y, fx, fy) in total.items():
        if nid in base:
            bx, by, bfx, bfy = base[nid]
            max_coordinate_error = max(
                max_coordinate_error, abs(x-bx), abs(y-by)
            )
            expected_fx = 0.75 * bfx
            expected_fy = 0.75 * bfy
        else:
            expected_fx = 0.0
            expected_fy = 0.0

        max_node_fx_error = max(max_node_fx_error, abs(fx-expected_fx))
        max_node_fy_error = max(max_node_fy_error, abs(fy-expected_fy))
        added[nid] = (x, y, fx-expected_fx, fy-expected_fy)

    added_sums = sums(added)
    target = EXPECTED_COUPLES[scenario]

    print(f"\n{level} {scenario} (baseline {base_scenario})")
    print(f"  Baseline nodes: {len(base)}; torsional nodes: {len(total)}")
    print(
        f"  Baseline resultant: Fx={base_sums[0]:.9f}, "
        f"Fy={base_sums[1]:.9f}, Mz={base_sums[2]:.9f}"
    )
    print(
        f"  Total resultant:    Fx={total_sums[0]:.9f}, "
        f"Fy={total_sums[1]:.9f}, Mz={total_sums[2]:.9f}"
    )
    print(
        f"  Added couple:       Fx={added_sums[0]:.9e}, "
        f"Fy={added_sums[1]:.9e}, Mz={added_sums[2]:.9f}"
    )
    print(
        f"  Expected M couple:  {target:.9f}; "
        f"moment error={added_sums[2]-target:.3e} kip-ft"
    )
    print(
        f"  Max node deviation from 0.75 baseline: "
        f"dFx={max_node_fx_error:.3e}, dFy={max_node_fy_error:.3e} kip"
    )
    print(f"  Max common-node coordinate deviation: {max_coordinate_error:.3e} ft")

    expected_total_fx = 0.75 * base_sums[0]
    expected_total_fy = 0.75 * base_sums[1]
    expected_total_mz = 0.75 * base_sums[2] + target

    force_error = max(
        abs(total_sums[0] - expected_total_fx),
        abs(total_sums[1] - expected_total_fy),
    )
    moment_error = abs(total_sums[2] - expected_total_mz)

    passed = (
        force_error < 1e-7
        and moment_error < 1e-6
        and max_node_fx_error < 1e-7
        and max_node_fy_error < 1e-7
        and max_coordinate_error < 1e-7
    )
    print(f"  RESULT: {'PASS' if passed else 'FAIL'}")
    return passed

print("=" * 96)
print("TORSIONAL CANDIDATE LOAD VERIFICATION")
print("=" * 96)

print("\nCandidate audit files:")
for folder in (DIRECT, TORSION):
    print(f"\n{folder.name}")
    for p in sorted(folder.glob("*audit*.csv")):
        print(f"\n  {p.name}")
        with p.open("r", newline="", encoding="utf-8-sig") as f:
            rows = list(csv.DictReader(f))
        print(f"  Rows: {len(rows)}")
        if rows:
            print(f"  Columns: {list(rows[0])}")
            for r in rows[:3]:
                print(f"  {r}")
            if len(rows) > 3:
                print("  ...")

print("\n" + "=" * 96)
print("NODE-LEVEL AND GLOBAL TORSION CHECKS")
print("=" * 96)

results = []
for level in ("L1", "L2", "L3"):
    for scenario in ("W09", "W10", "W11", "W12"):
        results.append(audit(level, scenario))

print("\n" + "=" * 96)
print(f"FINAL STATUS: {'PASS' if all(results) else 'FAIL'}")
print(f"Checks passed: {sum(results)}/{len(results)}")
print("Read-only verification complete. No source files modified.")
