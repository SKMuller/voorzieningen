import urllib.request
import json
from pathlib import Path

TEMP_DIR = Path(__file__).resolve().parent / "temp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

# Try WFS GetFeature for swf:geo_sportlocaties
url = "https://geo.sudwestfryslan.nl/geoserver/swf/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=swf:geo_sportlocaties&outputFormat=application/json"
req = urllib.request.Request(url, headers={"User-Agent": "DUS-Exploration/1.0"})

try:
    print(f"Requesting Súdwest-Fryslân WFS for geo_sportlocaties...")
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode("utf-8"))
        features = data.get("features", [])
        print(f"Success! Found {len(features)} sport facilities in Súdwest-Fryslân WFS.")
        
        # Save raw features
        with open(TEMP_DIR / "swf_sportlocaties_raw.json", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            
        if features:
            print("\nProperties of first few features:")
            for idx, f in enumerate(features[:5]):
                print(f"\nFeature {idx+1}:")
                for k, v in f.get("properties", {}).items():
                    print(f"    {k}: {v}")
                    
except Exception as e:
    print(f"Error querying WFS: {e}")
