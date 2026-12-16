from pathlib import Path

source = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\analysis_work\solve_a2_l2_d22_displacement_export_20261210.py")
target = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\analysis_work\solve_a2_l2_d22_asd_06w_20261210.py")

if target.exists():
    raise FileExistsError(f"Refusing to overwrite: {target}")

# utf-8-sig safely removes an optional BOM from the source.
text = source.read_text(encoding="utf-8-sig")

replacements = [
    (
        'OUT = PROJECT / "analysis_work" / "A2_L2_D22_DISPLACEMENT_EXPORT_20261210"',
        'OUT = PROJECT / "analysis_work" / "A2_L2_D22_ASD_06W_20261210"\nASD_W_FACTOR = 0.6'
    ),
    (
        'F[2*ni] += num(r, "Fx_kip")',
        'F[2*ni] += ASD_W_FACTOR * num(r, "Fx_kip")'
    ),
    (
        'F[2*ni+1] += num(r, "Fy_kip")',
        'F[2*ni+1] += ASD_W_FACTOR * num(r, "Fy_kip")'
    ),
    (
        '"load_file": load_path.name,',
        '"load_file": load_path.name,\n            "asd_w_factor": ASD_W_FACTOR,'
    )
]

for old, new in replacements:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(
            f"Expected exactly one occurrence, found {count}: {old}"
        )
    text = text.replace(old, new, 1)

checks = {
    "Fx scaling": 'F[2*ni] += ASD_W_FACTOR * num(r, "Fx_kip")',
    "Fy scaling": 'F[2*ni+1] += ASD_W_FACTOR * num(r, "Fy_kip")',
    "factor metadata": '"asd_w_factor": ASD_W_FACTOR,',
    "ASD output directory": 'A2_L2_D22_ASD_06W_20261210',
    "displacement export": "nodal_displacements",
}

for label, expected in checks.items():
    if expected not in text:
        raise RuntimeError(f"Verification failed: {label}")

compile(text, str(target), "exec")

# Explicitly write UTF-8 without BOM.
target.write_bytes(text.encode("utf-8"))

# Verify the actual written file.
written = target.read_bytes()
if written.startswith(b"\xef\xbb\xbf"):
    raise RuntimeError("Generated solver unexpectedly contains a BOM.")

compile(written.decode("utf-8"), str(target), "exec")

print("ASD SOLVER COPY CREATED")
print("Target:", target)
print("Source preserved:", source)
print("Factor:", 0.6)
print("Fx scaling: PASS")
print("Fy scaling: PASS")
print("Metadata: PASS")
print("Displacement export: PASS")
print("UTF-8 without BOM: PASS")
print("Python syntax: PASS")
