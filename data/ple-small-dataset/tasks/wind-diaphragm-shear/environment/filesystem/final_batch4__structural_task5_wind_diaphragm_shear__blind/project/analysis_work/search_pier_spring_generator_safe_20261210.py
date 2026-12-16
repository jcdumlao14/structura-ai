import os
from pathlib import Path

roots = [
    Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear"),
    Path(r"C:\Users\kambar\Documents\structura-ai-workspace"),
]

skip_names = {
    ".git", ".venv", "venv", "env", "__pycache__",
    "node_modules", ".pytest_cache", ".mypy_cache",
    ".ruff_cache", "site-packages", ".tox",
    ".venv-incomplete-backup", "venv-incomplete-backup",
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
]

matches = []
files_seen = 0
errors = []

def walk_error(exc):
    errors.append(str(exc))

print("=" * 110)
print("SAFE WORKSPACE PIER SPRING GENERATOR SEARCH — READ ONLY")
print("=" * 110)

for root in roots:
    if not root.exists():
        print("ROOT NOT FOUND:", root)
        continue

    print("\nSCANNING ROOT:", root)

    for current, dirs, files in os.walk(
        root, topdown=True, followlinks=False, onerror=walk_error
    ):
        # Prune virtual environments, caches, and inaccessible/symlink directories.
        kept = []
        for dirname in dirs:
            if dirname.lower() in skip_names:
                continue
            full_dir = os.path.join(current, dirname)
            try:
                if os.path.islink(full_dir):
                    continue
                if not os.access(full_dir, os.R_OK):
                    errors.append("Unreadable directory: " + full_dir)
                    continue
                kept.append(dirname)
            except OSError as exc:
                errors.append(f"{full_dir}: {exc}")
        dirs[:] = kept

        for filename in files:
            path = Path(current) / filename
            if path.suffix.lower() not in extensions:
                continue

            try:
                if path.is_symlink() or not path.is_file():
                    continue
                files_seen += 1
                content = path.read_text(encoding="utf-8", errors="replace")
            except (OSError, PermissionError) as exc:
                errors.append(f"{path}: {exc}")
                continue

            found = []
            for line_no, line in enumerate(content.splitlines(), 1):
                low = line.lower()
                hits = [term for term in terms if term.lower() in low]
                if hits:
                    found.append((line_no, line.strip(), hits))

            if found:
                matches.append((path, found))

print("\nFILES SCANNED:", files_seen)
print("FILES WITH MATCHES:", len(matches))
print("FILESYSTEM ERRORS/SKIPS:", len(errors))

for path, found in matches:
    print("\n" + "-" * 105)
    print("FILE:", path)
    print("MATCH COUNT:", len(found))
    for line_no, line, hits in found[:30]:
        print(f"  {line_no}: {line[:220]}")
        print("     TERMS:", ", ".join(hits))
    if len(found) > 30:
        print("  ... additional matches omitted")

print("\n" + "=" * 110)
print("POTENTIAL GENERATOR FILES")
print("=" * 110)

for path, found in matches:
    name = path.name.lower()
    combined = " ".join(" ".join(hits) for _, _, hits in found)
    if (
        "pier" in name or "spring" in name or "nearest" in name
        or "combined" in name
        or "pier_springs.csv" in combined
        or "combined_springs" in combined
    ):
        print(path)

if errors:
    print("\nFIRST 20 FILESYSTEM SKIPS/ERRORS:")
    for err in errors[:20]:
        print("  ", err)

print("\nSEARCH COMPLETE — NO FILES MODIFIED")