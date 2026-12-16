import csv
import math
from pathlib import Path
from collections import defaultdict

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")

CP_FILE = PROJECT / "40_wind" / "WT-2026-07_Cp_by_azimuth.csv"
PANEL_FILE = PROJECT / "wind_panel_band_asd_W01-W08.csv"
LINE_FILE = PROJECT / "wind_wall_line_asd_W01-W08.csv"
CANDIDATE_DIR = PROJECT / "mesh" / "loads" / "candidate_roof_reactions_20261209"

# Inward unit normals for the six modeled wall lines.
INWARD = {
    "S":  (0.0, 1.0),
    "E":  (-1.0, 0.0),
    "N1": (0.0, -1.0),
    "W":  (1.0, 0.0),
    "N2": (0.0, -1.0),
    "E2": (1.0, 0.0),
}

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def close_error(a, b):
    return abs(a - b)

def candidate_sums(path):
    rows = read_csv(path)
    fx = fy = mz = 0.0
    for r in rows:
        x = float(r["x_ft"])
        y = float(r["y_ft"])
        fxi = float(r["Fx_kip"])
        fyi = float(r["Fy_kip"])
        fx += fxi
        fy += fyi
        mz += x * fyi - y * fxi
    return len(rows), fx, fy, mz

print("=" * 112)
print("W01 INDEPENDENT WIND PRESSURE → WALL PATCH → ROOF REACTION AUDIT")
print("READ ONLY — NO PROJECT INPUTS MODIFIED")
print("=" * 112)

for p in (CP_FILE, PANEL_FILE, LINE_FILE):
    if not p.exists():
        raise FileNotFoundError(p)

# 1. Read the independent wind-study coefficient table.
cp_rows = read_csv(CP_FILE)
cp_map = {}
for r in cp_rows:
    key = (r["patch_id"], int(float(r["azimuth_deg"])))
    cp_map[key] = float(r["cp"])

print("\n1. WIND COEFFICIENT SOURCE")
print("Coefficient records:", len(cp_rows))
print("Unique patch/azimuth keys:", len(cp_map))

# 2. Reconstruct W01 patch calculations from the recorded source Cp,
# gross panel-band geometry, and the velocity pressure recorded per patch.
panel_rows = [r for r in read_csv(PANEL_FILE) if r["scenario"] == "W01"]
print("\n2. W01 PANEL-BAND RECONSTRUCTION")
print("W01 panel-band rows:", len(panel_rows))

cp_missing = 0
cp_mismatch = 0
max_cp_error = 0.0
max_area_error = 0.0
max_pressure_error = 0.0
max_force_error = 0.0
max_global_error = 0.0
gross_area_rows = 0
opening_or_reduced_area_rows = 0

line_force = defaultdict(float)
roof_fx = roof_fy = roof_mz = 0.0
roof_by_line = defaultdict(lambda: [0.0, 0.0, 0.0])
max_abs_pressure = 0.0
max_abs_force = 0.0

for r in panel_rows:
    panel = r["panel"]
    line = r["line"]
    band = r["band"]
    azimuth = int(float(r["azimuth_deg"]))

    cp = float(r["cp"])
    q = float(r["velocity_pressure_psf"])
    area_recorded = float(r["exposed_area_sf"])
    p_asd = float(r["asd_pressure_psf"])
    patch_force = float(r["inward_normal_force_kip"])
    fx_recorded = float(r["global_Fx_kip"])
    fy_recorded = float(r["global_Fy_kip"])

    key = (f"{panel}-{band}", azimuth)
    if key not in cp_map:
        cp_missing += 1
        cp_source = None
    else:
        cp_source = cp_map[key]
        cp_error = abs(cp - cp_source)
        max_cp_error = max(max_cp_error, cp_error)
        if cp_error > 1e-8:
            cp_mismatch += 1

    station_length = (
        float(r["station_end_ft"]) - float(r["station_start_ft"])
    )
    band_height = (
        float(r["band_top_ft"]) - float(r["band_bottom_ft"])
    )
    gross_area = station_length * band_height
    area_error = abs(area_recorded - gross_area)
    max_area_error = max(max_area_error, area_error)
    if abs(area_recorded - gross_area) < 1e-7:
        gross_area_rows += 1
    else:
        opening_or_reduced_area_rows += 1

    # ASD basis: 0.6W. This checks the recorded velocity pressure
    # independently of the Cp source, but does not itself validate qh/qp.
    expected_p_asd = 0.6 * cp * q
    expected_force = expected_p_asd * gross_area / 1000.0

    max_pressure_error = max(
        max_pressure_error, abs(p_asd - expected_p_asd)
    )
    max_force_error = max(
        max_force_error, abs(patch_force - expected_force)
    )

    nx, ny = INWARD[line]
    expected_fx = expected_force * nx
    expected_fy = expected_force * ny
    max_global_error = max(
        max_global_error,
        abs(fx_recorded - expected_fx),
        abs(fy_recorded - expected_fy),
    )

    line_force[line] += patch_force

    # EOR simple-beam roof reaction: Rroof = Fpatch * z_centroid / 28 ft.
    z_centroid = (
        float(r["band_bottom_ft"]) + float(r["band_top_ft"])
    ) / 2.0
    roof_force = expected_force * z_centroid / 28.0
    rfx = roof_force * nx
    rfy = roof_force * ny

    # Locate the panel patch at the midpoint of its wall-line station.
    station_mid = (
        float(r["station_start_ft"]) + float(r["station_end_ft"])
    ) / 2.0

    if line in ("S", "N1", "N2"):
        x, y = station_mid, (
            0.0 if line == "S" else
            180.0 if line == "N1" else 140.0
        )
    else:
        x, y = (
            240.0 if line == "E" else
            0.0 if line == "W" else 180.0
        ), station_mid

    rmz = x * rfy - y * rfx

    roof_fx += rfx
    roof_fy += rfy
    roof_mz += rmz

    roof_by_line[line][0] += rfx
    roof_by_line[line][1] += rfy
    roof_by_line[line][2] += rmz

    max_abs_pressure = max(max_abs_pressure, abs(p_asd))
    max_abs_force = max(max_abs_force, abs(patch_force))

print("Missing Cp source keys:", cp_missing)
print("Cp mismatches:", cp_mismatch)
print(f"Maximum Cp difference: {max_cp_error:.3e}")
print(f"Maximum gross-area difference: {max_area_error:.3e} sf")
print("Rows matching gross panel-band area:", gross_area_rows)
print("Rows not matching gross panel-band area:", opening_or_reduced_area_rows)
print(f"Maximum ASD pressure calculation difference: {max_pressure_error:.3e} psf")
print(f"Maximum patch-force calculation difference: {max_force_error:.3e} kip")
print(f"Maximum global component calculation difference: {max_global_error:.3e} kip")
print(f"Maximum absolute ASD patch pressure: {max_abs_pressure:.6f} psf")
print(f"Maximum absolute ASD patch force: {max_abs_force:.6f} kip")

print("\n3. RECONSTRUCTED WALL-LINE RESULTANTS")
line_rows = [
    r for r in read_csv(LINE_FILE)
    if r["scenario"] == "W01"
]
line_file_map = {r["line"]: r for r in line_rows}

for line in ("S", "E", "N1", "W", "N2", "E2"):
    calculated = line_force[line]
    source = line_file_map.get(line)
    if source:
        recorded = float(source["signed_resultant_kips"])
        length = float(source["line_length_ft"])
        average = float(source["signed_average_line_load_plf"])
        print(
            f"{line:3s}: patch sum={calculated: .9f} kip | "
            f"line file={recorded: .9f} kip | "
            f"difference={calculated-recorded: .3e} kip | "
            f"length={length:.3f} ft | average={average:.3f} plf"
        )
    else:
        print(line, "MISSING FROM WALL-LINE FILE")

print("\n4. RECONSTRUCTED W01 ROOF REACTION RESULTANT")
print(f"Fx = {roof_fx:.12f} kip")
print(f"Fy = {roof_fy:.12f} kip")
print(f"Mz = {roof_mz:.12f} kip-ft")

print("\nRoof reaction contributions by wall line:")
for line in ("S", "E", "N1", "W", "N2", "E2"):
    vals = roof_by_line[line]
    print(
        f"{line:3s}: Fx={vals[0]: .9f} kip, "
        f"Fy={vals[1]: .9f} kip, Mz={vals[2]: .9f} kip-ft"
    )

print("\n5. COMPARE WITH CANDIDATE NODAL LOAD FILES")
for level in ("L1", "L2", "L3"):
    path = CANDIDATE_DIR / f"A2_{level}_W01_roof_reaction_candidate.csv"
    if not path.exists():
        print("MISSING:", path)
        continue

    count, cfx, cfy, cmz = candidate_sums(path)
    print(f"\n{level}: nodes={count}")
    print(f"  Candidate Fx={cfx:.12f} kip; reconstructed Fx={roof_fx:.12f}; d={cfx-roof_fx:.3e}")
    print(f"  Candidate Fy={cfy:.12f} kip; reconstructed Fy={roof_fy:.12f}; d={cfy-roof_fy:.3e}")
    print(f"  Candidate Mz={cmz:.12f} kip-ft; reconstructed Mz={roof_mz:.12f}; d={cmz-roof_mz:.3e}")

print("\n6. AUDIT INTERPRETATION")
print("This script checks Cp mapping, gross patch geometry, 0.6 pressure scaling,")
print("patch forces, global components, line aggregation, and simple-beam roof reactions.")
print("The velocity_pressure_psf values are treated as inputs here; they still need")
print("independent validation against the AHJ wind parameters and the applicable qh/qp calculation.")
print("The moment comparison uses each patch's station midpoint and roof reaction centroid.")
print("Any discrepancy must be investigated before treating the candidate nodal loads as verified.")

print("\nREAD-ONLY AUDIT COMPLETE — NO PROJECT INPUTS MODIFIED")