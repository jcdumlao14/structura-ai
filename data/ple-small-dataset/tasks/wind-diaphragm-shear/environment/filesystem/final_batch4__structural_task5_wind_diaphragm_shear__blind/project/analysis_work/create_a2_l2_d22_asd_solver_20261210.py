from pathlib import Path

source = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\analysis_work\solve_a2_l2_d22_displacement_export_20261210.py")
target = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\analysis_work\solve_a2_l2_d22_asd_06w_20261210.py")

if target.exists():
    raise FileExistsError(f"Refusing to overwrite: {target}")

text = source.read_text(encoding="utf-8")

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

if "ASD_W_FACTOR * num(r, \"Fx_kip\")" not in text:
    raise RuntimeError("Fx ASD factor verification failed.")
if "ASD_W_FACTOR * num(r, \"Fy_kip\")" not in text:
    raise RuntimeError("Fy ASD factor verification failed.")
if 'A2_L2_D22_ASD_06W_20261210' not in text:
    raise RuntimeError("New output directory verification failed.")

compile(text, str(target), "exec")
target.write_text(text, encoding="utf-8")

print("Created ASD solver:", target)
print("Source solver preserved:", source)
print("ASD_W_FACTOR = 0.6")
print("Fx and Fy both scaled.")
print("New output directory: A2_L2_D22_ASD_06W_20261210")
print("Python syntax validation: PASS")
