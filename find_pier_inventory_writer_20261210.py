from pathlib import Path
import re

roots = [
    Path(r"C:\Users\kambar\Documents\structura-ai-workspace\structura-ai"),
    Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project"),
]
extensions = {".py", ".ps1", ".md", ".txt", ".json", ".yaml", ".yml"}
skip = {".venv", ".git", "__pycache__", "node_modules"}

patterns = [
    re.compile(r"pier_inventory\s*\.csv", re.I),
    re.compile(r"pier_inventory", re.I),
    re.compile(r"to_csv\s*\(", re.I),
    re.compile(r"DictWriter\s*\(", re.I),
]

seen = set()
hits = 0

for root in roots:
    print(f"\n{'='*100}\nSEARCH ROOT: {root}\n{'='*100}")
    if not root.exists():
        continue

    for p in root.rglob("*"):
        if not p.is_file() or p.suffix.lower() not in extensions:
            continue
        if any(part in skip for part in p.parts):
            continue

        try:
            resolved = str(p.resolve()).lower()
            if resolved in seen:
                continue
            seen.add(resolved)
            lines = p.read_text(encoding="utf-8-sig", errors="replace").splitlines()
        except Exception:
            continue

        matched = []
        for i, line in enumerate(lines):
            if patterns[0].search(line) or patterns[1].search(line):
                matched.append(i)

        if not matched:
            continue

        print(f"\nFILE: {p}")
        for i in matched:
            lo, hi = max(0, i-5), min(len(lines), i+7)
            print(f"--- context around line {i+1} ---")
            for j in range(lo, hi):
                print(f"{j+1:5d}: {lines[j][:500]}")
            hits += 1

print(f"\nTotal explicit inventory references: {hits}")
print("\nREAD-ONLY SEARCH COMPLETE. NO FILES MODIFIED.")