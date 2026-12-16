from pathlib import Path
import re

pdf_path = Path(r"C:\Users\kambar\ple-small-dataset\tasks\wind-diaphragm-shear\environment\filesystem\final_batch4__structural_task5_wind_diaphragm_shear__blind\project\70_procurement\KRS-CN_Connection_Vendor_Data.pdf")

try:
    from pypdf import PdfReader
except Exception as exc:
    raise RuntimeError(f"Cannot import existing pypdf package: {exc}")

reader = PdfReader(str(pdf_path))
print(f"PDF: {pdf_path}")
print(f"Pages: {len(reader.pages)}")

pages = []
for i, page in enumerate(reader.pages, start=1):
    text = page.extract_text() or ""
    pages.append((i, text))

terms = [
    "T1", "tie-down", "tiedown", "tie down",
    "uplift", "overturn", "88 kip", "88-kip",
    "lever arm", "panel end", "assembly",
    "foundation", "anchor", "hold-down"
]

print("\n========== FULL TEXT FOR PAGES CONTAINING CONNECTION TERMS ==========")
found = set()

for page_no, text in pages:
    lower = text.lower()
    hits = [term for term in terms if term.lower() in lower]
    if hits:
        found.add(page_no)
        print("\n" + "=" * 90)
        print(f"PAGE {page_no} | MATCHES: {', '.join(hits)}")
        print("=" * 90)
        print(text)

print("\n========== T1 / UPLIFT CONTEXT WINDOWS ==========")
for page_no, text in pages:
    lines = text.splitlines()
    matched = []
    for idx, line in enumerate(lines):
        if re.search(r"\bT1\b|tie[\s-]?down|uplift|overturn|88\s*kip|lever arm", line, re.I):
            start = max(0, idx - 4)
            end = min(len(lines), idx + 7)
            matched.append((start, end))

    if matched:
        merged = []
        for start, end in sorted(matched):
            if merged and start <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(merged[-1][1], end))
            else:
                merged.append((start, end))

        print(f"\n--- PAGE {page_no} ---")
        for start, end in merged:
            for j in range(start, end):
                print(f"{j+1:04d}: {lines[j]}")
            print("...")

print("\n========== PAGE INVENTORY ==========")
for page_no, text in pages:
    first_lines = [x.strip() for x in text.splitlines() if x.strip()][:4]
    print(f"Page {page_no}: " + " | ".join(first_lines))

if not found:
    print("\nWARNING: No matching connection terms found in extractable PDF text.")
    print("The PDF may contain scanned diagrams; do not infer T1 details from missing text.")

print("\nVENDOR CONNECTION DOCUMENT INSPECTION COMPLETE. PDF WAS NOT MODIFIED.")