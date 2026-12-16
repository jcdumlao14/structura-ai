import csv
import math
from pathlib import Path
from collections import defaultdict

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
PANEL_FILE = PROJECT / "wind_panel_band_asd_W01-W08.csv"

# AHJ / adopted wind-study inputs already identified.
V_MPH = 115.0
KD = 0.85
KZT = 1.19
EXPOSURE = "C"

# ASCE 7-16 Exposure C parameters.
ALPHA = 9.5
ZG_FT = 900.0
KZ_CONSTANT = 2.01
Q_CONSTANT = 0.00256

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def kz_exposure_c(z_ft):
    # ASCE minimum height for Exposure C is 15 ft.
    z_eff = max(15.0, z_ft)
    return KZ_CONSTANT * (z_eff / ZG_FT) ** (2.0 / ALPHA)

def qz(z_ft):
    kz = kz_exposure_c(z_ft)
    return Q_CONSTANT * kz * KZT * KD * V_MPH**2

rows = read_csv(PANEL_FILE)

print("=" * 112)
print("WIND VELOCITY PRESSURE AUDIT — qh AND qp")
print("READ ONLY — NO PROJECT INPUTS MODIFIED")
print("=" * 112)

print("\n1. INPUTS")
print(f"V = {V_MPH:.3f} mph")
print(f"Kd = {KD:.4f}")
print(f"Kzt = {KZT:.4f}")
print(f"Exposure = {EXPOSURE}")
print(f"Exposure C alpha = {ALPHA}")
print(f"Exposure C zg = {ZG_FT:.1f} ft")
print("Kz equation = 2.01 * (max(z,15)/900) ** (2/9.5)")
print("qz equation = 0.00256 * Kz * Kzt * Kd * V^2")

print("\n2. INDEPENDENT REFERENCE PRESSURES")
for z in (15.0, 28.0, 31.0, 36.0):
    kz = kz_exposure_c(z)
    q = qz(z)
    print(f"z={z:5.1f} ft | Kz={kz:.10f} | qz={q:.9f} psf")

print("\n3. RECORDED PRESSURE GROUPS")
groups = defaultdict(lambda: {
    "count": 0,
    "q_min": float("inf"),
    "q_max": float("-inf"),
    "panels": set(),
    "top_values": set(),
    "scenarios": set(),
})

for r in rows:
    band = r["band"]
    top = float(r["band_top_ft"])
    q = float(r["velocity_pressure_psf"])
    key = (band, top)

    g = groups[key]
    g["count"] += 1
    g["q_min"] = min(g["q_min"], q)
    g["q_max"] = max(g["q_max"], q)
    g["panels"].add(r["panel"])
    g["top_values"].add(top)
    g["scenarios"].add(r["scenario"])

for (band, top), g in sorted(groups.items(), key=lambda x: (x[0][0], x[0][1])):
    print(
        f"Band={band:3s} top={top:5.1f} ft | rows={g['count']:4d} | "
        f"q range={g['q_min']:.9f} to {g['q_max']:.9f} psf | "
        f"panels={len(g['panels'])}"
    )

print("\n4. W01 PRESSURE COMPARISON BY PANEL AND BAND")
w01 = [r for r in rows if r["scenario"] == "W01"]

for r in w01:
    band = r["band"]
    panel = r["panel"]
    top = float(r["band_top_ft"])
    bottom = float(r["band_bottom_ft"])
    q_recorded = float(r["velocity_pressure_psf"])

    if band.upper() == "P":
        reference_z = top
        reference_type = "qp at parapet top"
    else:
        reference_z = 28.0
        reference_type = "qh at roof deck"

    q_reference = qz(reference_z)
    error = q_recorded - q_reference
    rel = error / q_reference * 100.0 if q_reference else float("nan")

    print(
        f"{panel:6s} {band:3s} z={bottom:5.1f}-{top:5.1f} "
        f"recorded={q_recorded: .9f} psf | "
        f"{reference_type} z={reference_z:.1f}: "
        f"{q_reference:.9f} psf | "
        f"d={error:+.9f} psf ({rel:+.6f}%)"
    )

print("\n5. SUMMARY BY WALL/PARAPET CLASS")
summary = defaultdict(list)
for r in rows:
    band = r["band"]
    top = float(r["band_top_ft"])
    q = float(r["velocity_pressure_psf"])
    if band.upper() == "P":
        ref = qz(top)
        label = f"PARAPET_TOP_{top:g}FT"
    else:
        ref = qz(28.0)
        label = "WALL_QH_28FT"
    summary[label].append((q, ref))

for label, values in sorted(summary.items()):
    errors = [q - ref for q, ref in values]
    rels = [
        (q - ref) / ref * 100.0
        for q, ref in values if ref
    ]
    print(
        f"{label}: rows={len(values)} | "
        f"recorded q min/max="
        f"{min(q for q, _ in values):.9f}/"
        f"{max(q for q, _ in values):.9f} psf | "
        f"max abs error={max(abs(e) for e in errors):.9f} psf | "
        f"max abs relative error={max(abs(v) for v in rels):.6f}%"
    )

print("\n6. INTERPRETATION NOTES")
print("Wall patches are compared with qh at the 28-ft roof-deck height.")
print("Parapet patches are compared with qp at the actual parapet top.")
print("Typical parapets are expected at 31 ft; the mechanical screen reaches 36 ft.")
print("This is an equation/input audit, not a substitute for checking the wind-study")
print("report's adopted rounding, pressure-height convention, or calculation worksheet.")
print("If recorded parapet pressures use qh rather than qp, flag that for correction.")
print("No source files or candidate loads were modified.")

print("\nREAD-ONLY AUDIT COMPLETE")