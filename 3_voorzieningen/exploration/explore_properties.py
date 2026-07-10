import json
from pathlib import Path

TEMP_DIR = Path(__file__).resolve().parent / "temp"
file_path = TEMP_DIR / "pdok_functional_raw.json"

with open(file_path, "r", encoding="utf-8") as f:
    data = json.load(f)

features = data.get("features", [])
print(f"Total features: {len(features)}")
if features:
    for idx, f in enumerate(features[:5]):
        print(f"\nFeature {idx+1}:")
        print(f"  id: {f.get('id')}")
        print(f"  properties:")
        for k, v in f.get("properties", {}).items():
            print(f"    {k}: {v}")
