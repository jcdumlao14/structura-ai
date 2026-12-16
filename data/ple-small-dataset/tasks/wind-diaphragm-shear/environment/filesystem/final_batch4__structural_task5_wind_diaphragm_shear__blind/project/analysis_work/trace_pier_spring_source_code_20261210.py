from pathlib import Path

task = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind")
roots = [task / "project", task]
terms = (
    "pier_springs.csv",
    "pier_inventory",
    "nearest",
    "distance_ft",
    "k_kip_per_in",
    "3 * ec",
    "3*ec",
    "1.2 * h",
    "1.2*h",
)

seen = set()
print("=" * 110)
print("PIER SPRING SOURCE-CODE TRACE — READ ONLY")
print("=" * 110)

for root in roots:
    for path in root.rglob("*.py"):
        if path in seen:
            continue
        seen.add(path)
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception:
            continue

        hits = [i for i, line in enumerate(lines) if any(t in line.lower() for t in terms)]
        if not hits:
            continue

        print("\n" + "=" * 105)
        print("FILE:", path.relative_to(task))
        print("MATCHES:", len(hits))

        shown = set()
        for hit in hits:
            lo = max(0, hit - 5)
            hi = min(len(lines), hit + 9)
            if any(i in shown for i in range(lo, hi)):
                continue
            print(f"\n--- LINES {lo+1}-{hi} ---")
            for i in range(lo, hi):
                print(f"{i+1:5d}: {lines[i]}")
                shown.add(i)

            if len(shown) > 220:
                print("... output capped for this file")
                break

print("\nTRACE COMPLETE — NO FILES MODIFIED")