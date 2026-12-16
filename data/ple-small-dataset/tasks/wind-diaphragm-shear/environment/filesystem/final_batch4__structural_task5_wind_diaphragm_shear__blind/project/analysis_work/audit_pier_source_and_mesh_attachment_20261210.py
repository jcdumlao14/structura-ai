from pathlib import Path
import csv

PROJECT = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
SKIP = {"analysis_work", ".git", ".venv", "__pycache__"}
TARGETS = {"E06", "W04", "W05", "W11", "W12", "W13"}
SUPPORT_NAMES = [
    "A2_L1_pier_springs.csv",
    "A2_L2_pier_springs.csv",
    "A2_L3_pier_springs.csv",
]

def read_csv(path):
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

print("=" * 100)
print("ORIGINAL PIER SOURCE AND MESH ATTACHMENT AUDIT")
print("=" * 100)

# 1. Inventory likely original source schedules.
print("\n--- ORIGINAL SOURCE FILE INVENTORY ---")
for p in sorted(PROJECT.rglob("*")):
    if not p.is_file() or any(x in SKIP for x in p.parts):
        continue
    if p.suffix.lower() not in {".csv", ".xlsx", ".xls", ".pdf", ".docx"}:
        continue
    name = p.name.lower()
    if any(k in name for k in ("pier", "spring", "precast", "panel", "support", "schedule", "foundation")):
        print(p.relative_to(PROJECT))

# 2. Search original CSV and XLSX records for target panel identifiers.
print("\n--- ORIGINAL SOURCE RECORDS FOR TARGET PANELS ---")
matches = 0
for p in sorted(PROJECT.rglob("*")):
    if not p.is_file() or any(x in SKIP for x in p.parts):
        continue
    if p.suffix.lower() == ".csv":
        try:
            rows = read_csv(p)
            if not rows:
                continue
            headers = list(rows[0].keys())
            relevant_headers = any(
                any(k in h.lower() for k in ("pier", "panel", "spring", "stiff", "embed", "tiedown", "k_kip"))
                for h in headers
            )
            if not relevant_headers:
                continue
            for i, row in enumerate(rows, 2):
                text = " ".join(str(v or "") for v in row.values()).upper()
                if any(t in text for t in TARGETS):
                    print(f"\nFILE: {p.relative_to(PROJECT)} | ROW: {i}")
                    print("HEADERS:", " | ".join(headers))
                    print("VALUES :", " | ".join(str(row.get(h, "")) for h in headers))
                    matches += 1
        except Exception:
            pass

    elif p.suffix.lower() == ".xlsx":
        try:
            from openpyxl import load_workbook
            wb = load_workbook(p, read_only=True, data_only=True)
            for ws in wb.worksheets:
                for i, vals in enumerate(ws.iter_rows(values_only=True), 1):
                    row = ["" if v is None else str(v) for v in vals]
                    text = " ".join(row).upper()
                    if any(t in text for t in TARGETS):
                        print(f"\nFILE: {p.relative_to(PROJECT)} | SHEET: {ws.title} | ROW: {i}")
                        print(" | ".join(row))
                        matches += 1
            wb.close()
        except Exception:
            pass

print(f"\nOriginal source matching rows: {matches}")

# 3. Read each mesh's pier spring records and identify actual attached node coordinates.
print("\n--- MESH SUPPORT ATTACHMENTS ---")
for support_name in SUPPORT_NAMES:
    support_path = PROJECT / "mesh" / "supports" / support_name
    if not support_path.exists():
        print(f"\nMISSING SUPPORT FILE: {support_path}")
        continue

    rows = read_csv(support_path)
    level = support_name.split("_")[1]
    node_path = None
    node_rows = None

    # Find the node file whose node IDs and coordinates correspond to this level.
    for candidate in (PROJECT / "mesh").rglob("*.csv"):
        if candidate == support_path or "supports" in candidate.parts:
            continue
        try:
            nr = read_csv(candidate)
            if not nr:
                continue
            keys = {k.lower() for k in nr[0].keys()}
            if not ({"node_id", "x_ft", "y_ft"} <= keys):
                continue
            node_ids = {str(r.get("node_id", "")).strip() for r in nr}
            support_ids = {str(r.get("node_id", "")).strip() for r in rows}
            if support_ids and support_ids.issubset(node_ids):
                node_path, node_rows = candidate, nr
                break
        except Exception:
            continue

    print(f"\nLEVEL {level}")
    print(f"Support file: {support_path.relative_to(PROJECT)}")
    print(f"Node file: {node_path.relative_to(PROJECT) if node_path else 'NOT FOUND'}")

    node_map = {}
    if node_rows:
        node_map = {
            str(r.get("node_id", "")).strip(): r
            for r in node_rows
        }

    selected = []
    for r in rows:
        panel = str(r.get("panel_id", r.get("panel", ""))).strip()
        if panel in TARGETS:
            nid = str(r.get("node_id", "")).strip()
            n = node_map.get(nid, {})
            selected.append((
                panel,
                str(r.get("pier_id", "")),
                nid,
                str(r.get("axis", "")),
                str(r.get("k_kip_per_in", r.get("k", ""))),
                str(r.get("s_ft", r.get("station_ft", ""))),
                str(n.get("x_ft", "")),
                str(n.get("y_ft", "")),
            ))

    print("panel | pier_id | node_id | axis | k_kip/in | source_station | node_x | node_y")
    for item in selected:
        print(" | ".join(item))

    # Report node-sharing groups among selected supports.
    by_node = {}
    for item in selected:
        by_node.setdefault(item[2], []).append(item[0] + "/" + item[1])
    shared = {k: v for k, v in by_node.items() if len(v) > 1}
    print("Shared attachment nodes:")
    if shared:
        for nid, labels in shared.items():
            n = node_map.get(nid, {})
            print(f"  node {nid} at ({n.get('x_ft','?')},{n.get('y_ft','?')}): {', '.join(labels)}")
    else:
        print("  None among selected panels.")

print("\n" + "=" * 100)
print("READ-ONLY AUDIT COMPLETE. NO FILES MODIFIED.")