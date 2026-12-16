from pathlib import Path
import csv

root = Path(
    r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\analysis_work"
)

folders = [
    root / "A2_L1_D22_ASD_06W_CONVERGENCE_20261210",
    root / "A2_L2_D22_ASD_06W_20261210",
    root / "A2_L3_D22_ASD_06W_CONVERGENCE_20261210",
]

keywords = (
    "spring", "reaction", "displacement",
    "pier", "support", "node"
)

print("=" * 110)
print("A2 SUPPORT / REACTION OUTPUT INVENTORY — READ ONLY")
print("=" * 110)

for folder in folders:
    print("\n" + "=" * 105)
    print("FOLDER:", folder.name)
    print("=" * 105)

    if not folder.exists():
        print("FOLDER NOT FOUND")
        continue

    matches = sorted(
        p for p in folder.rglob("*")
        if p.is_file()
        and p.suffix.lower() == ".csv"
        and any(k in p.name.lower() for k in keywords)
    )

    print("Matching CSV files:", len(matches))

    for path in matches:
        print("\nFILE:", path.relative_to(folder))
        print("SIZE:", path.stat().st_size, "bytes")

        try:
            with path.open("r", newline="", encoding="utf-8-sig") as f:
                reader = csv.reader(f)
                header = next(reader, [])
                first = next(reader, [])

            print("COLUMNS:", ", ".join(header))
            print("FIRST ROW:", first)
        except Exception as exc:
            print("READ ERROR:", repr(exc))

print("\n" + "=" * 110)
print("INVENTORY COMPLETE — NO FILES MODIFIED")
print("=" * 110)