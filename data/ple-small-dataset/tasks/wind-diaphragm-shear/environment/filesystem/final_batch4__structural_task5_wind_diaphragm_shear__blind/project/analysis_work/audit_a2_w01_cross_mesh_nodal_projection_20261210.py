import csv
import math
from pathlib import Path
from collections import defaultdict

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
LOADS = PROJECT / "mesh" / "loads" / "candidate_roof_reactions_20261209"

# Roof perimeter from the governing IFC geometry.
POLYGON = [
    (0.0, 0.0),
    (240.0, 0.0),
    (240.0, 140.0),
    (180.0, 140.0),
    (180.0, 180.0),
    (0.0, 180.0),
    (0.0, 0.0),
]

TOL = 1e-6

def read_loads(level):
    path = LOADS / f"A2_{level}_W01_roof_reaction_candidate.csv"
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))

    result = {}
    for r in rows:
        p = (round(float(r["x_ft"]), 6), round(float(r["y_ft"]), 6))
        result[p] = (
            float(r["Fx_kip"]),
            float(r["Fy_kip"]),
        )
    return result

def on_segment(p, a, b, tol=TOL):
    px, py = p
    ax, ay = a
    bx, by = b
    dx, dy = bx-ax, by-ay
    length2 = dx*dx + dy*dy
    if length2 == 0:
        return False, None

    t = ((px-ax)*dx + (py-ay)*dy) / length2
    qx, qy = ax+t*dx, ay+t*dy
    distance = math.hypot(px-qx, py-qy)

    return distance <= tol and -tol <= t <= 1+tol, max(0.0, min(1.0, t))

def boundary_segment(p):
    matches = []
    for i in range(len(POLYGON)-1):
        ok, t = on_segment(p, POLYGON[i], POLYGON[i+1])
        if ok:
            matches.append((i, t))
    return matches

def project_fine_to_coarse(fine, coarse):
    # Collect coarse boundary nodes separately on each polygon edge.
    coarse_edge_nodes = defaultdict(list)
    for p in coarse:
        for edge, t in boundary_segment(p):
            coarse_edge_nodes[edge].append((t, p))

    projected = {p: [0.0, 0.0] for p in coarse}
    unmapped = []

    for p, force in fine.items():
        matches = boundary_segment(p)
        if not matches:
            unmapped.append(p)
            continue

        # At a polygon corner, either adjacent edge gives the same physical
        # corner. Choose the edge with the most useful coarse-node bracket.
        choices = []
        for edge, tf in matches:
            nodes = sorted(coarse_edge_nodes[edge], key=lambda z: z[0])
            if not nodes:
                continue

            exact = [q for tc, q in nodes if abs(tc-tf) <= TOL]
            if exact:
                choices.append((0, edge, [(exact[0], 1.0)]))
                continue

            lower = [(tc, q) for tc, q in nodes if tc < tf]
            upper = [(tc, q) for tc, q in nodes if tc > tf]
            if lower and upper:
                t0, p0 = lower[-1]
                t1, p1 = upper[0]
                alpha = (tf-t0)/(t1-t0)
                choices.append((1, edge, [(p0, 1-alpha), (p1, alpha)]))

        if not choices:
            unmapped.append(p)
            continue

        _, _, weights = sorted(choices, key=lambda z: z[0])[0]
        for q, w in weights:
            projected[q][0] += w*force[0]
            projected[q][1] += w*force[1]

    return projected, unmapped

def compare(level_fine, level_coarse):
    fine = read_loads(level_fine)
    coarse = read_loads(level_coarse)
    projected, unmapped = project_fine_to_coarse(fine, coarse)

    errors = []
    for p, actual in coarse.items():
        pred = projected[p]
        errors.append({
            "point": p,
            "actual_fx": actual[0],
            "projected_fx": pred[0],
            "dfx": pred[0]-actual[0],
            "actual_fy": actual[1],
            "projected_fy": pred[1],
            "dfy": pred[1]-actual[1],
        })

    max_fx = max((abs(r["dfx"]) for r in errors), default=0.0)
    max_fy = max((abs(r["dfy"]) for r in errors), default=0.0)
    sum_abs_fx = sum(abs(r["dfx"]) for r in errors)
    sum_abs_fy = sum(abs(r["dfy"]) for r in errors)
    norm_fx = sum(abs(r["actual_fx"]) for r in errors)
    norm_fy = sum(abs(r["actual_fy"]) for r in errors)

    print(f"\n{level_fine} projected onto {level_coarse}")
    print("-"*90)
    print("Fine nodes:", len(fine), "Coarse nodes:", len(coarse))
    print("Unmapped fine nodes:", len(unmapped))
    if unmapped:
        print("Unmapped examples:", unmapped[:10])
    print(f"Max |dFx|: {max_fx:.12g} kip")
    print(f"Max |dFy|: {max_fy:.12g} kip")
    print(f"Sum |dFx|: {sum_abs_fx:.12g} kip")
    print(f"Sum |dFy|: {sum_abs_fy:.12g} kip")
    print(f"Relative L1 Fx discrepancy: {sum_abs_fx/max(norm_fx,1e-30):.8%}")
    print(f"Relative L1 Fy discrepancy: {sum_abs_fy/max(norm_fy,1e-30):.8%}")

    largest = sorted(
        errors,
        key=lambda r: max(abs(r["dfx"]), abs(r["dfy"])),
        reverse=True
    )[:8]

    print("\nLargest nodal discrepancies:")
    for r in largest:
        print(
            f"  {r['point']}: "
            f"dFx={r['dfx']:+.9g} kip, "
            f"dFy={r['dfy']:+.9g} kip; "
            f"projected=({r['projected_fx']:+.9g},"
            f"{r['projected_fy']:+.9g}), "
            f"actual=({r['actual_fx']:+.9g},"
            f"{r['actual_fy']:+.9g})"
        )

    return {
        "max_fx": max_fx,
        "max_fy": max_fy,
        "unmapped": len(unmapped),
        "relative_fx": sum_abs_fx/max(norm_fx,1e-30),
        "relative_fy": sum_abs_fy/max(norm_fy,1e-30),
    }

print("="*100)
print("W01 CROSS-MESH NODAL LOAD PROJECTION AUDIT")
print("="*100)
print("Projection rule: coarse linear boundary shape functions.")
print("This checks mesh consistency, not independent derivation of wind pressure.")

r21 = compare("L2", "L1")
r32 = compare("L3", "L2")
r31 = compare("L3", "L1")

print("\n" + "="*100)
print("SUMMARY")
print("="*100)
for name, result in (("L2->L1", r21), ("L3->L2", r32), ("L3->L1", r31)):
    print(name, result)

print("\nREAD-ONLY AUDIT COMPLETE. NO FILES MODIFIED.")