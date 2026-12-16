import csv
from pathlib import Path
from collections import defaultdict

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
PANEL_FILE = PROJECT / "wind_panel_band_asd_W01-W08.csv"
CANDIDATE_DIR = PROJECT / "mesh" / "loads" / "candidate_roof_reactions_20261209"

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def sums(path):
    rows = read_csv(path)
    fx = fy = mz = 0.0
    for r in rows:
        x, y = float(r["x_ft"]), float(r["y_ft"])
        fxi, fyi = float(r["Fx_kip"]), float(r["Fy_kip"])
        fx += fxi
        fy += fyi
        mz += x * fyi - y * fxi
    return len(rows), fx, fy, mz

rows = [r for r in read_csv(PANEL_FILE) if r["scenario"] == "W01"]

cases = {
    "RECORDED_AREA": [0.0, 0.0, 0.0],
    "GROSS_AREA": [0.0, 0.0, 0.0],
}
by_line = {
    name: defaultdict(lambda: [0.0, 0.0, 0.0])
    for name in cases
}
opening_delta = defaultdict(lambda: [0.0, 0.0, 0.0])

opening_rows = 0
gross_rows = 0
max_ratio = 0.0

for r in rows:
    line = r["line"]
    length = float(r["station_end_ft"]) - float(r["station_start_ft"])
    height = float(r["band_top_ft"]) - float(r["band_bottom_ft"])
    gross_area = length * height
    recorded_area = float(r["exposed_area_sf"])

    fx_patch = float(r["global_Fx_kip"])
    fy_patch = float(r["global_Fy_kip"])

    z = (float(r["band_bottom_ft"]) + float(r["band_top_ft"])) / 2.0
    roof_factor = z / 28.0

    if recorded_area > 0:
        ratio = gross_area / recorded_area
    else:
        raise ValueError(f"Nonpositive recorded area: {r}")

    if abs(gross_area - recorded_area) > 1e-7:
        opening_rows += 1
        max_ratio = max(max_ratio, ratio)
    else:
        gross_rows += 1

    for case, scale in (
        ("RECORDED_AREA", 1.0),
        ("GROSS_AREA", ratio),
    ):
        # Use the source file's global force components directly.
        rfx = fx_patch * scale * roof_factor
        rfy = fy_patch * scale * roof_factor

        station_mid = (
            float(r["station_start_ft"]) +
            float(r["station_end_ft"])
        ) / 2.0

        if line == "S":
            x, y = station_mid, 0.0
        elif line == "N1":
            x, y = station_mid, 180.0
        elif line == "N2":
            x, y = station_mid, 140.0
        elif line == "E":
            x, y = 240.0, station_mid
        elif line == "W":
            x, y = 0.0, station_mid
        elif line == "E2":
            x, y = 180.0, station_mid
        else:
            raise ValueError(f"Unknown line {line}")

        rmz = x * rfy - y * rfx
        cases[case][0] += rfx
        cases[case][1] += rfy
        cases[case][2] += rmz

        by_line[case][line][0] += rfx
        by_line[case][line][1] += rfy
        by_line[case][line][2] += rmz

        if case == "GROSS_AREA":
            opening_delta[line][0] += rfx - fx_patch * roof_factor
            opening_delta[line][1] += rfy - fy_patch * roof_factor
            opening_delta[line][2] += rmz - (
                x * (fy_patch * roof_factor)
                - y * (fx_patch * roof_factor)
            )

print("=" * 108)
print("W01 ROOF REACTION RECONSTRUCTION — RECORDED VS GROSS AREA")
print("READ ONLY — NO PROJECT INPUTS MODIFIED")
print("=" * 108)

print("\n1. AREA CLASSIFICATION")
print("Total W01 rows:", len(rows))
print("Rows equal to gross panel-band area:", gross_rows)
print("Opening/reduced-area rows:", opening_rows)
print(f"Maximum gross/recorded area ratio: {max_ratio:.8f}")

print("\n2. GLOBAL ROOF REACTION RESULTANTS")
for case, vals in cases.items():
    print(f"\n{case}")
    print(f"  Fx = {vals[0]: .12f} kip")
    print(f"  Fy = {vals[1]: .12f} kip")
    print(f"  Mz = {vals[2]: .12f} kip-ft")

print("\n3. OPENING-AREA CORRECTION BY LINE")
for line in ("S", "E", "N1", "W", "N2", "E2"):
    vals = opening_delta[line]
    print(
        f"{line:3s}: dFx={vals[0]: .9f} kip, "
        f"dFy={vals[1]: .9f} kip, "
        f"dMz={vals[2]: .9f} kip-ft"
    )

print("\n4. ROOF REACTION BY LINE")
for case in cases:
    print("\n", case)
    for line in ("S", "E", "N1", "W", "N2", "E2"):
        vals = by_line[case][line]
        print(
            f"{line:3s}: Fx={vals[0]: .9f}, "
            f"Fy={vals[1]: .9f}, Mz={vals[2]: .9f}"
        )

print("\n5. CANDIDATE COMPARISON")
for level in ("L1", "L2", "L3"):
    path = CANDIDATE_DIR / f"A2_{level}_W01_roof_reaction_candidate.csv"
    if not path.exists():
        print("MISSING:", path)
        continue

    n, fx, fy, mz = sums(path)
    print(f"\n{level} candidate: {n} nodes")
    print(f"  Fx={fx:.12f}, Fy={fy:.12f}, Mz={mz:.12f}")

    for case, vals in cases.items():
        print(
            f"  {case}: dFx={fx-vals[0]: .9f}, "
            f"dFy={fy-vals[1]: .9f}, "
            f"dMz={mz-vals[2]: .9f}"
        )

print("\n6. IMPORTANT LIMITATIONS")
print("This audit uses the panel-band file's global force components as its directional basis.")
print("It tests recorded versus gross area and applies the EOR roof-reaction height factor.")
print("It uses panel station midpoints for moment; the exact nodal hat-function distribution")
print("must still be checked against the candidate nodal loads.")
print("Velocity-pressure derivation and parapet qp treatment remain separate checks.")

print("\nREAD-ONLY AUDIT COMPLETE")