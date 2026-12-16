import csv
from pathlib import Path
from collections import defaultdict

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
PANEL_FILE = PROJECT / "wind_panel_band_asd_W01-W08.csv"
CANDIDATE_DIR = PROJECT / "mesh" / "loads" / "candidate_roof_reactions_20261209"

LINES = {
    "S":  ("horizontal", 0.0,   0.0, 240.0),
    "N1": ("horizontal", 180.0, 0.0, 180.0),
    "N2": ("horizontal", 140.0, 180.0, 240.0),
    "W":  ("vertical",   0.0,   0.0, 180.0),
    "E":  ("vertical",   240.0, 0.0, 140.0),
    "E2": ("vertical",   180.0, 140.0, 180.0),
}

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def coord_key(x, y):
    return (round(x, 6), round(y, 6))

def line_station(line, x, y):
    orientation, fixed, lo, hi = LINES[line]
    if orientation == "horizontal":
        if abs(y - fixed) > 1e-5 or x < lo - 1e-5 or x > hi + 1e-5:
            return None
        return x
    if abs(x - fixed) > 1e-5 or y < lo - 1e-5 or y > hi + 1e-5:
        return None
    return y

def integrate_hat(nodes, start, end, q_per_ft):
    """
    Integrate q_per_ft times piecewise-linear nodal hat functions
    over [start,end]. Returns nodal force contributions.
    """
    result = defaultdict(float)
    tol = 1e-8

    for a, b in zip(nodes[:-1], nodes[1:]):
        xa, ka = a
        xb, kb = b
        dx = xb - xa

        left = max(start, xa)
        right = min(end, xb)

        if right - left <= tol:
            continue

        # Integral of left-node linear basis:
        # N_a(s) = (xb-s)/dx
        int_na = (
            (xb * (right-left) - 0.5*(right**2-left**2)) / dx
        )

        # Integral of right-node linear basis:
        # N_b(s) = (s-xa)/dx
        int_nb = (
            (0.5*(right**2-left**2) - xa*(right-left)) / dx
        )

        result[ka] += q_per_ft * int_na
        result[kb] += q_per_ft * int_nb

    return result

panel_rows = [
    r for r in read_csv(PANEL_FILE)
    if r["scenario"] == "W01"
]

print("=" * 112)
print("W01 EOR HAT-FUNCTION NODAL LOAD AUDIT")
print("READ ONLY — NO PROJECT INPUTS MODIFIED")
print("=" * 112)

print("\nPanel rows:", len(panel_rows))

for level in ("L1", "L2", "L3"):
    path = CANDIDATE_DIR / f"A2_{level}_W01_roof_reaction_candidate.csv"
    if not path.exists():
        print("\nMISSING CANDIDATE:", path)
        continue

    candidate_rows = read_csv(path)
    if not candidate_rows:
        print("\nEMPTY CANDIDATE:", path)
        continue

    required = {"x_ft", "y_ft", "Fx_kip", "Fy_kip"}
    missing = required - set(candidate_rows[0])
    if missing:
        print("\nUNEXPECTED CSV SCHEMA:", level, "missing", sorted(missing))
        print("Headers:", list(candidate_rows[0]))
        continue

    actual = {}
    coordinates = {}

    for r in candidate_rows:
        x = float(r["x_ft"])
        y = float(r["y_ft"])
        key = coord_key(x, y)
        actual[key] = (
            actual.get(key, (0.0, 0.0))[0] + float(r["Fx_kip"]),
            actual.get(key, (0.0, 0.0))[1] + float(r["Fy_kip"]),
        )
        coordinates[key] = (x, y)

    expected = defaultdict(lambda: [0.0, 0.0])

    line_node_counts = {}
    line_max_spacing = {}

    # Build each wall line's ordered perimeter node stations.
    line_nodes = {}
    for line in LINES:
        found = []
        for key, (x, y) in coordinates.items():
            station = line_station(line, x, y)
            if station is not None:
                found.append((station, key))

        found.sort()
        line_nodes[line] = found
        line_node_counts[line] = len(found)
        spacings = [
            found[i+1][0] - found[i][0]
            for i in range(len(found)-1)
        ]
        line_max_spacing[line] = max(spacings) if spacings else 0.0

    # Integrate each panel-band roof reaction over its wall-line interval.
    patch_count = 0
    uncovered = 0
    max_area_ratio = 0.0

    for r in panel_rows:
        line = r["line"]
        start = float(r["station_start_ft"])
        end = float(r["station_end_ft"])
        length = end - start

        if length <= 0:
            raise ValueError(f"Invalid patch interval: {r}")

        gross_area = length * (
            float(r["band_top_ft"]) - float(r["band_bottom_ft"])
        )
        recorded_area = float(r["exposed_area_sf"])
        if recorded_area <= 0:
            raise ValueError(f"Nonpositive recorded area: {r}")

        scale = gross_area / recorded_area
        max_area_ratio = max(max_area_ratio, scale)

        z = (
            float(r["band_bottom_ft"]) +
            float(r["band_top_ft"])
        ) / 2.0
        roof_factor = z / 28.0

        # The source global components are based on recorded exposed area.
        # Restore gross area, then apply the EOR roof-reaction factor.
        total_fx = float(r["global_Fx_kip"]) * scale * roof_factor
        total_fy = float(r["global_Fy_kip"]) * scale * roof_factor

        qx = total_fx / length
        qy = total_fy / length

        nodes = line_nodes[line]
        if len(nodes) < 2:
            raise ValueError(f"Insufficient perimeter nodes on {line}")

        min_station = nodes[0][0]
        max_station = nodes[-1][0]
        if start < min_station - 1e-6 or end > max_station + 1e-6:
            uncovered += 1
            continue

        fx_contrib = integrate_hat(nodes, start, end, qx)
        fy_contrib = integrate_hat(nodes, start, end, qy)

        for key, value in fx_contrib.items():
            expected[key][0] += value
        for key, value in fy_contrib.items():
            expected[key][1] += value

        patch_count += 1

    # Compare expected and candidate nodal vectors.
    all_keys = set(actual) | set(expected)
    errors = []
    max_fx_error = 0.0
    max_fy_error = 0.0
    max_vector_error = 0.0
    max_error_key = None

    sum_expected_fx = sum(v[0] for v in expected.values())
    sum_expected_fy = sum(v[1] for v in expected.values())
    sum_actual_fx = sum(v[0] for v in actual.values())
    sum_actual_fy = sum(v[1] for v in actual.values())

    for key in all_keys:
        ax, ay = actual.get(key, (0.0, 0.0))
        ex, ey = expected.get(key, (0.0, 0.0))

        dx = ax - ex
        dy = ay - ey
        vector_error = (dx*dx + dy*dy) ** 0.5

        max_fx_error = max(max_fx_error, abs(dx))
        max_fy_error = max(max_fy_error, abs(dy))

        if vector_error > max_vector_error:
            max_vector_error = vector_error
            max_error_key = key

        errors.append((vector_error, key, dx, dy, ax, ay, ex, ey))

    errors.sort(reverse=True)

    # Compare nodal moment using the actual candidate coordinates.
    actual_mz = 0.0
    expected_mz = 0.0
    for key in all_keys:
        x, y = coordinates[key]
        ax, ay = actual.get(key, (0.0, 0.0))
        ex, ey = expected.get(key, (0.0, 0.0))
        actual_mz += x * ay - y * ax
        expected_mz += x * ey - y * ex

    print(f"\n{'='*30} {level} {'='*30}")
    print("Candidate nodes:", len(candidate_rows))
    print("Patches integrated:", patch_count)
    print("Patches outside nodal coverage:", uncovered)
    print("Maximum gross/recorded area ratio:", f"{max_area_ratio:.6f}")

    print("\nPerimeter node counts / maximum spacing:")
    for line in ("S", "E", "N1", "W", "N2", "E2"):
        print(
            f"  {line:3s}: {line_node_counts[line]:4d} nodes, "
            f"max spacing={line_max_spacing[line]:.6f} ft"
        )

    print("\nGlobal force comparison:")
    print(f"  Expected Fx={sum_expected_fx:.12f} kip")
    print(f"  Actual   Fx={sum_actual_fx:.12f} kip")
    print(f"  Expected Fy={sum_expected_fy:.12f} kip")
    print(f"  Actual   Fy={sum_actual_fy:.12f} kip")
    print(f"  Expected Mz={expected_mz:.12f} kip-ft")
    print(f"  Actual   Mz={actual_mz:.12f} kip-ft")

    print("\nMaximum nodal errors:")
    print(f"  max |dFx|={max_fx_error:.9e} kip")
    print(f"  max |dFy|={max_fy_error:.9e} kip")
    print(f"  max vector error={max_vector_error:.9e} kip")
    print("  max-error node coordinate:", max_error_key)

    print("\nFive largest nodal vector discrepancies:")
    for err, key, dx, dy, ax, ay, ex, ey in errors[:5]:
        x, y = coordinates[key]
        print(
            f"  ({x:9.4f},{y:9.4f}) "
            f"|dF|={err:.9e} "
            f"dFx={dx:+.9e} dFy={dy:+.9e} "
            f"actual=({ax:+.9e},{ay:+.9e}) "
            f"expected=({ex:+.9e},{ey:+.9e})"
        )

    tolerance = 1e-7
    passed = (
        uncovered == 0
        and max_fx_error <= tolerance
        and max_fy_error <= tolerance
    )
    print("\nHAT-FUNCTION NODAL COMPARISON:", "PASS" if passed else "REQUIRES INVESTIGATION")

print("\nREAD-ONLY AUDIT COMPLETE")