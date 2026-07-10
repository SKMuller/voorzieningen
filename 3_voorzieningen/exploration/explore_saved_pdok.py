import json
from pathlib import Path

TEMP_DIR = Path(__file__).resolve().parent / "temp"
file_path = TEMP_DIR / "pdok_terrein_raw.json"

if not file_path.exists():
    print(f"File not found: {file_path}")
    exit(1)

with open(file_path, "r", encoding="utf-8") as f:
    data = json.load(f)

features = data.get("features", [])
print(f"Total features: {len(features)}")

unique_types = {}
for f in features:
    props = f.get("properties", {})
    lu = props.get("typelandgebruik")
    unique_types[lu] = unique_types.get(lu, 0) + 1

print("\nAll unique typelandgebruik values:")
for k, v in sorted(unique_types.items(), key=lambda item: item[1], reverse=True):
    print(f"  {k}: {v}")

print("\nLet's search if any features contain 'sport' or 'recre' or 'park' or 'groen' in any field:")
for idx, f in enumerate(features):
    props = f.get("properties", {})
    text = str(props).lower()
    if "sport" in text or "recre" in text or "park" in text or "groen" in text:
        print(f"Feature {f.get('id') or idx}: {props}")
