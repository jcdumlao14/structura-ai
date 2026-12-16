from pathlib import Path

roots = [
    Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear"),
    Path(r"C:\Users\kambar\Documents\structura-ai-workspace"),
]
skip_names = {
    ".git", ".venv", "venv", "__pycache__", "node_modules",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", "site-packages"
}
extensions = {".py", ".ps1", ".csv", ".json", ".yaml", ".yml", ".md", ".txt"}

terms = [
    "pier_springs.csv",
    "combined_springs",
    "combined_k_kip_per_in",
    "node_x_ft",
    "distance_ft",
    "nearest mesh node",
    "nearest_node",
    "pier midpoint",
    "pier_midpoint",
    "k_kip_per_in",
    "557.643",
    "23.144",
    "to_csv",
    "DictWriter",
]

print("=" * 110)
print("WORKSPACE PIER SPRING GENERATOR SEARCH — READ ONLY")
print("=" * 110)

matches = []
files_seen = 0

for root in roots:
    if not root.exists():
        print("ROOT NOT FOUND:", root)
        continue

    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in extensions:
            continue
        if any(part.lower() in skip_names for part in path.parts):
            continue

        files_seen += 1
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except Exception:
            continue

        found = []
        for i, line in enumerate(lines):
            low = line.lower()
            hits = [term for term in terms if term.lower() in low]
            if hits:
                found.append((i + 1, line.strip(), hits))

        if found:
            matches.append((path, found))

print("FILES SCANNED:", files_seen)
print("FILES WITH MATCHES:", len(matches))

for path, found in matches:
    print("\n" + "-" * 105)
    print("FILE:", path)
    print("MATCH COUNT:", len(found))
    for line_no, line, hits in found[:35]:
        print(f"  {line_no}: {line[:240]}")
        print("     TERMS:", ", ".join(hits))
    if len(found) > 35:
        print("  ... additional matches omitted")

print("\n" + "=" * 110)
print("POTENTIAL GENERATOR FILES")
print("=" * 110)

for path, found in matches:
    name = path.name.lower()
    text_hits = " ".join(" ".join(h) for _, _, h in found)
    if (
        "pier" in name
        or "spring" in name
        or "nearest" in name
        or "combined" in name
        or "pier_springs.csv" in text_hits
        or "combined_springs" in text_hits
    ):
        print(path)

print("\nSEARCH COMPLETE — NO FILES MODIFIED")