import csv
import hashlib
import math
from pathlib import Path
from collections import defaultdict

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
SOURCE = Path(r"C:\Users\kambar\Documents\structura-ai-workspace\structura-ai")
MESH = PROJECT / "mesh"
LOADS = MESH / "loads"

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

def sha256(path):
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()

def summarize(path):
    rows = read_csv(path)
    required = {"node_id", "x_ft", "y_ft", "Fx_kip", "Fy_kip"}
    if not rows or not required.issubset(rows[0]):
        return {"rows": len(rows), "format": "unexpected", "columns": list(rows[0]) if rows else []}

    ids = set()
    fx = fy = mz = 0.0
    duplicates = 0
    for r in rows:
        nid = int(r["node_id"])
        if nid in ids:
            duplicates += 1
        ids.add(nid)
        x, y = float(r["x_ft"]), float(r["y_ft"])
        fxi, fyi = float(r["Fx_kip"]), float(r["Fy_kip"])
        fx += fxi
        fy += fyi
        mz += x * fyi - y * fxi
    return {
        "rows": len(rows),
        "unique_nodes": len(ids),
        "duplicates": duplicates,
        "Fx": fx,
        "Fy": fy,
        "Mz": mz,
        "ids": ids,
    }

def compare(a_path, b_path):
    a = summarize(a_path)
    b = summarize(b_path)
    if "ids" not in a or "ids" not in b:
        return {"comparable": False, "a": a, "b": b}

    ar = {int(r["node_id"]): r for r in read_csv(a_path)}
    br = {int(r["node_id"]): r for r in read_csv(b_path)}
    common = set(ar) & set(br)
    only_a = set(ar) - set(br)
    only_b = set(br) - set(ar)

    max_fx = max_fy = max_x = max_y = 0.0
    sum_abs_fx_a = sum_abs_fy_a = 0.0
    sum_abs_fx_b = sum_abs_fy_b = 0.0
    for r in ar.values():
        sum_abs_fx_a += abs(float(r["Fx_kip"]))
        sum_abs_fy_a += abs(float(r["Fy_kip"]))
    for r in br.values():
        sum_abs_fx_b += abs(float(r["Fx_kip"]))
        sum_abs_fy_b += abs(float(r["Fy_kip"]))

    for nid in common:
        ra, rb = ar[nid], br[nid]
        max_fx = max(max_fx, abs(float(ra["Fx_kip"]) - float(rb["Fx_kip"])))
        max_fy = max(max_fy, abs(float(ra["Fy_kip"]) - float(rb["Fy_kip"])))
        max_x = max(max_x, abs(float(ra["x_ft"]) - float(rb["x_ft"])))
        max_y = max(max_y, abs(float(ra["y_ft"]) - float(rb["y_ft"])))

    return {
        "comparable": True,
        "a_rows": a["rows"],
        "b_rows": b["rows"],
        "common_nodes": len(common),
        "only_a": len(only_a),
        "only_b": len(only_b),
        "max_common_node_abs_delta_Fx": max_fx,
        "max_common_node_abs_delta_Fy": max_fy,
        "max_coordinate_delta_ft": max(max_x, max_y),
        "sum_abs_Fx_a": sum_abs_fx_a,
        "sum_abs_Fx_b": sum_abs_fx_b,
        "sum_abs_Fy_a": sum_abs_fy_a,
        "sum_abs_Fy_b": sum_abs_fy_b,
    }

print("=" * 96)
print("1. CANDIDATE LOAD FOLDER DISCOVERY")
print("=" * 96)

candidate_dirs = []
for p in MESH.rglob("*"):
    if p.is_dir() and p.name in {
        "candidate_roof_reactions_20261209",
        "candidate_torsional_roof_reactions_20261210"
    }:
        candidate_dirs.append(p)

for p in candidate_dirs:
    print(f"\n{p}")
    files = sorted(p.glob("*.csv"))
    print(f"CSV files: {len(files)}")
    for f in files[:8]:
        print(f"  {f.name}")
    if len(files) > 8:
        print("  ...")

print("\n" + "=" * 96)
print("2. MAIN LOAD FILES VS CANDIDATE FILES")
print("=" * 96)

for level in ("L1", "L2", "L3"):
    for i in range(1, 13):
        scenario = f"W{i:02d}"
        main = LOADS / f"A2_{level}_{scenario}_nodal_loads.csv"
        if not main.exists():
            print(f"MISSING MAIN: {main}")
            continue

        candidate_dir_name = (
            "candidate_roof_reactions_20261209"
            if i <= 8 else "candidate_torsional_roof_reactions_20261210"
        )
        cdir = next((p for p in candidate_dirs if p.name == candidate_dir_name), None)
        if cdir is None:
            print(f"NO CANDIDATE DIR: {candidate_dir_name}")
            continue

        candidate_matches = list(cdir.glob(f"*{level}*{scenario}*.csv"))
        print(f"\n{level} {scenario}")
        ms = summarize(main)
        print(
            f"  MAIN: rows={ms.get('rows')}, Fx={ms.get('Fx', float('nan')):.9f}, "
            f"Fy={ms.get('Fy', float('nan')):.9f}, Mz={ms.get('Mz', float('nan')):.9f}"
        )
        if not candidate_matches:
            print("  CANDIDATE: no matching file")
            continue

        for candidate in candidate_matches:
            cs = summarize(candidate)
            print(
                f"  CANDIDATE {candidate.name}: rows={cs.get('rows')}, "
                f"Fx={cs.get('Fx', float('nan')):.9f}, "
                f"Fy={cs.get('Fy', float('nan')):.9f}, "
                f"Mz={cs.get('Mz', float('nan')):.9f}"
            )
            cmp = compare(main, candidate)
            if cmp.get("comparable"):
                print(
                    f"    NODE COMPARE: common={cmp['common_nodes']}, "
                    f"main-only={cmp['only_a']}, candidate-only={cmp['only_b']}, "
                    f"max dFx={cmp['max_common_node_abs_delta_Fx']:.3e}, "
                    f"max dFy={cmp['max_common_node_abs_delta_Fy']:.3e}, "
                    f"max dcoord={cmp['max_coordinate_delta_ft']:.3e}"
                )
            else:
                print(f"    NODE COMPARE: not comparable; {cmp}")

print("\n" + "=" * 96)
print("3. VE-1 SOLVER STRUCTURE")
print("=" * 96)

ve1 = SOURCE / "ve1_verification.py"
if not ve1.exists():
    print(f"VE-1 solver not found at {ve1}")
else:
    print(f"FILE: {ve1}")
    print(f"SHA256: {sha256(ve1)}")
    lines = ve1.read_text(encoding="utf-8", errors="replace").splitlines()
    for idx, line in enumerate(lines, 1):
        stripped = line.strip()
        if (
            stripped.startswith("def ")
            or stripped.startswith("class ")
            or "Gprime" in line
            or "G_prime" in line
            or "EAx" in line
            or "EAy" in line
            or "spsolve" in line
            or "gauss" in line.lower()
            or "spring" in line.lower() and ("=" in line or "def " in line)
            or "reference" in line.lower() and ("=" in line or "check" in line.lower())
        ):
            print(f"{idx:4d}: {line}")

print("\n" + "=" * 96)
print("4. MAIN INPUT FILE HASHES")
print("=" * 96)
for level in ("L1", "L2", "L3"):
    for scenario in ("W01", "W09"):
        p = LOADS / f"A2_{level}_{scenario}_nodal_loads.csv"
        if p.exists():
            print(f"{p.name}: {sha256(p)}")

print("\nREAD-ONLY AUDIT COMPLETE. NO PROJECT INPUTS WERE MODIFIED.")
