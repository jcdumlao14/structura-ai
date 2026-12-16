from pathlib import Path
import hashlib
import re

root = Path(
    r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\analysis_work"
)

files = [
    root / "solve_a2_l1_d22_asd_06w_convergence_20261210.py",
    root / "solve_a2_l2_d22_asd_06w_20261210.py",
    root / "solve_a2_l3_d22_asd_06w_convergence_20261210.py",
]

patterns = [
    r"def .*element",
    r"def .*stiff",
    r"def .*bar",
    r"def .*spring",
    r"def .*assemble",
    r"def .*boundary",
    r"def .*load",
    r"gauss",
    r"jacob",
    r"shape",
    r"deriv",
    r"strain",
    r"stress",
    r"constitut",
    r"shear",
    r"EAx",
    r"EAy",
    r"Ghat",
    r"G_prime",
    r"steel_E",
    r"area_in2",
    r"spring_axis",
    r"combined_k",
    r"coo_matrix",
    r"csr_matrix",
    r"spsolve",
    r"solve\(",
    r"ASD_W_FACTOR",
    r"0\.6",
    r"node_i",
    r"node_j",
    r"bar_id",
    r"pier_id",
    r"boundary",
    r"fixed",
    r"constrain",
    r"reaction",
]

compiled = [re.compile(p, re.IGNORECASE) for p in patterns]

print("=" * 115)
print("A2 SOLVER FORMULATION SOURCE INSPECTION — READ ONLY")
print("=" * 115)

for path in files:
    print("\n" + "=" * 110)
    print("FILE:", path.name)
    print("=" * 110)

    if not path.exists():
        print("FILE NOT FOUND")
        continue

    raw = path.read_bytes()
    source = raw.decode("utf-8-sig", errors="replace")
    lines = source.splitlines()

    print("Bytes:", len(raw))
    print("SHA256:", hashlib.sha256(raw).hexdigest())
    print("Total lines:", len(lines))

    matching = set()
    for i, line in enumerate(lines):
        if any(p.search(line) for p in compiled):
            matching.add(i)

    # Merge matching lines into compact context windows.
    windows = []
    for i in sorted(matching):
        start = max(0, i - 3)
        end = min(len(lines), i + 5)

        if windows and start <= windows[-1][1] + 2:
            windows[-1] = (windows[-1][0], max(windows[-1][1], end))
        else:
            windows.append((start, end))

    # Limit output to the most relevant source sections.
    print("\nMatched source windows:", len(windows))

    max_lines = 650
    emitted = 0

    for start, end in windows:
        block_size = end - start
        if emitted + block_size > max_lines:
            print("\n[OUTPUT LIMIT REACHED — remaining source windows omitted]")
            break

        print(f"\n--- SOURCE LINES {start + 1}-{end} ---")
        for j in range(start, end):
            print(f"{j + 1:5d}: {lines[j]}")
        emitted += block_size

    print(f"\nPrinted {emitted} source lines.")

print("\n" + "=" * 115)
print("SOURCE INSPECTION COMPLETE — NO SOLVER FILES MODIFIED")
print("=" * 115)