from pathlib import Path
import csv
from openpyxl import load_workbook

P = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project")
A = P / "analysis_work"

def show_csv(rel, limit=8):
    path = P / rel
    if not path.exists():
        path = A / rel
    print("\n" + "=" * 100)
    print("CSV:", path.relative_to(P) if path.exists() else rel, "| EXISTS:", path.exists())
    if not path.exists():
        return
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        reader = csv.reader(f)
        for i, row in enumerate(reader):
            print(" | ".join(row))
            if i >= limit:
                break

def show_xlsx(rel):
    path = P / rel
    print("\n" + "=" * 100)
    print("WORKBOOK:", rel, "| EXISTS:", path.exists())
    if not path.exists():
        return
    wb = load_workbook(path, read_only=True, data_only=True)
    for ws in wb.worksheets:
        print(f"\nSHEET: {ws.title} rows={ws.max_row} cols={ws.max_column}")
        for row in ws.iter_rows(values_only=True):
            print(" | ".join("" if v is None else str(v) for v in row))
    wb.close()

print("=" * 100)
print("FINAL SCHEDULE SOURCE DETAILS — READ ONLY")
print("=" * 100)

show_xlsx("70_procurement/KRS-CH_Chord_and_Collector_Schedule.xlsx")

for rel in [
    "A2_L2_D22_ASD_06W_20261210/trial_deck_by_zone.csv",
    "L2_ASD_panel_roof_reaction_envelope_20261210.csv",
    "L2_ASD_PL6_bar_capacity_summary_20261210.csv",
    "EOR_8_2_8_3_L2_D22_ASD_scenario_summary_20261210.csv",
    "A2_three_level_ASD_convergence_schedule_20261210.csv",
    "A2_L2_E1_preliminary_embed_schedule_20261210.csv",
    "A2_L2_T1_conservative_uplift_screen_20261210.csv",
]:
    show_csv("analysis_work/" + rel, limit=12)

for rel in [
    "wind_wall_line_asd_W01-W08.csv",
    "wind_panel_band_asd_W01-W08.csv",
]:
    show_csv(rel, limit=5)

print("\nINSPECTION COMPLETE — NO FILES MODIFIED")