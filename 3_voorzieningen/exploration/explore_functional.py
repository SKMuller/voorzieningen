import urllib.request
import json
from pathlib import Path

BBOX_PDOK = "5.75,53.18,5.83,53.22"
TEMP_DIR = Path(__file__).resolve().parent / "temp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

url = f"https://api.pdok.nl/brt/top10nl/ogc/v1/collections/functioneel_gebied_vlak/items?bbox={BBOX_PDOK}&limit=1000&f=json"
req = urllib.request.Request(url, headers={"User-Agent": "DUS-Exploration/1.0"})

try:
    print(f"Fetching from functioneel_gebied_vlak...")
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode("utf-8"))
        features = data.get("features", [])
        print(f"Found {len(features)} functional area features")
        
        # Save raw features for inspection
        with open(TEMP_DIR / "pdok_functional_raw.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            
        unique_types = {}
        named_count = 0
        for f in features:
            props = f.get("properties", {})
            fg_type = props.get("typefunctioneelgebied")
            unique_types[fg_type] = unique_types.get(fg_type, 0) + 1
            if props.get("naam"):
                named_count += 1
                
        print("\nAll unique typefunctioneelgebied values:")
        for k, v in sorted(unique_types.items(), key=lambda item: item[1], reverse=True):
            print(f"  {k}: {v}")
            
        print(f"\nFeatures with names: {named_count} / {len(features)}")
        
        print("\nDetails of some named functional areas:")
        for idx, f in enumerate(features):
            props = f.get("properties", {})
            if props.get("naam"):
                print(f"- Name: {props.get('naam')}, Type: {props.get('typefunctioneelgebied')}, ID: {f.get('id') or idx}")
                
except Exception as e:
    print(f"Error: {e}")
