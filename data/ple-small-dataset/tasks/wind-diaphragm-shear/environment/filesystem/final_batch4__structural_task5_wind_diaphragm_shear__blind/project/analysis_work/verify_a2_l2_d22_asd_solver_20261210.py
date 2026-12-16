from pathlib import Path
import hashlib

root = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\analysis_work")

source = root / "solve_a2_l2_d22_displacement_export_20261210.py"
target = root / "solve_a2_l2_d22_asd_06w_20261210.py"

original = source.read_text(encoding="utf-8-sig")
generated_bytes = target.read_bytes()

if generated_bytes.startswith(b"\xef\xbb\xbf"):
    raise RuntimeError("Generated solver has a BOM.")

generated = generated_bytes.decode("utf-8")

expected = original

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
    count = expected.count(old)
    if count != 1:
        raise RuntimeError(f"Source comparison failed; expected one occurrence, found {count}: {old}")
    expected = expected.replace(old, new, 1)

if generated != expected:
    raise RuntimeError("Generated ASD solver contains unexpected differences from its source.")

compile(generated, str(target), "exec")

print("========== ASD SOLVER VERIFICATION ==========")
print("Source file exists: PASS")
print("Generated file exists: PASS")
print("No UTF-8 BOM: PASS")
print("Exact expected transformation: PASS")
print("No unrelated source changes: PASS")
print("Python syntax: PASS")
print("ASD factor: 0.6")
print("Output directory: A2_L2_D22_ASD_06W_20261210")
print("Source SHA256:", hashlib.sha256(source.read_bytes()).hexdigest())
print("ASD solver SHA256:", hashlib.sha256(generated_bytes).hexdigest())
print("Verification complete. No analysis was run.")
