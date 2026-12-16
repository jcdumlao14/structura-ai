import csv
from pathlib import Path

analysis = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\analysis_work")

folders = {
    "L1": analysis / "A2_L1_D22_ASD_06W_CONVERGENCE_20261210",
    "L2": analysis / "A2_L2_D22_ASD_06W_20261210",
    "L3": analysis / "A2_L3_D22_ASD_06W_CONVERGENCE_20261210",
}

def read_csv(path):
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))

print("=" * 112)
print("W01 WEST-LINE SPRING REACTION RECOVERY — READ ONLY")
print("=" * 112)

for level, folder in folders.items():
    print("\n" + "=" * 105)
    print(level, "|", folder)
    print("=" * 105)

    if not folder.exists():
        print("OUTPUT FOLDER NOT FOUND")
        continue

    candidates = []
    for path in folder.rglob("*.csv"):
        name = path.name.lower()
        if "spring_reaction" in name or "pier_reaction" in name:
            candidates.append(path)

    if not candidates:
        print("No spring_reaction or pier_reaction CSV found.")
        print("CSV files in folder:")
        for path in sorted(folder.rglob("*.csv"))[:30]:
            print(" ", path.relative_to(folder))
        continue

    for path in sorted(candidates):
        rows = read_csv(path)
        if not rows:
            continue

        fields = list(rows[0].keys())
        print("\nFILE:", path.relative_to(folder))
        print("ROWS:", len(rows))
        print("COLUMNS:", fields)

        # Select records explicitly belonging to W-line piers.
        wrows = []
        for r in rows:
            values = [str(v) for v in r.values()]
            pid = None
            for key in r:
                if key.lower() in ("pier_id", "support_id", "spring_id", "id"):
                    pid = str(r[key])
                    break
            if pid and pid.startswith("W") and "-L" in pid:
                wrows.append(r)

        if not wrows:
            print("No W-line pier IDs identified in this file.")
            continue

        print("W-LINE ROW COUNT:", len(wrows))
        print("W-LINE PIER RECORDS:")
        for r in wrows:
            print(" | ".join(f"{k}={v}" for k, v in r.items()))

        # Report numeric fields whose names indicate recovered force/reaction.
        numeric_fields = []
        for key in fields:
            kl = key.lower()
            if any(term in kl for term in ("reaction", "force", "spring")):
                numeric_fields.append(key)

        for key in numeric_fields:
            vals = []
            valid = True
            for r in wrows:
                try:
                    vals.append(float(r[key]))
                except (ValueError, TypeError, KeyError):
                    valid = False
                    break
            if valid and vals:
                print(
                    f"SUM {key}: {sum(vals):.12f} | "
                    f"SUM ABS: {sum(abs(v) for v in vals):.12f} | "
                    f"MIN: {min(vals):.12f} | MAX: {max(vals):.12f}"
                )

print("\n" + "=" * 112)
print("CONVERGENCE SUMMARY / COMPARISON FILES")
print("=" * 112)

for path in sorted(analysis.glob("*convergence*")):
    if path.is_file() and path.suffix.lower() in (".csv", ".json", ".txt"):
        print("\nFILE:", path.name)
        if path.suffix.lower() == ".csv":
            rows = read_csv(path)
            print("COLUMNS:", list(rows[0].keys()) if rows else [])
            for r in rows:
                print(r)
        else:
            print(path.read_text(encoding="utf-8-sig", errors="replace")[:12000])

print("\nAUDIT COMPLETE — NO FILES MODIFIED")