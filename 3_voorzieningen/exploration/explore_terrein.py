import urllib.request
import json

url = "https://api.pdok.nl/brt/top10nl/ogc/v1/collections/terrein_vlak/items?limit=5"
req = urllib.request.Request(
    url,
    headers={"User-Agent": "DUS-Exploration/1.0"}
)

try:
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode("utf-8"))
        features = data.get("features", [])
        print(f"Retrieved {len(features)} features from terrein_vlak")
        if features:
            print("\nKeys in properties of first feature:")
            print(list(features[0]["properties"].keys()))
            print("\nProperties of first few features:")
            for idx, f in enumerate(features):
                print(f"\nFeature {idx + 1}:")
                for k, v in f["properties"].items():
                    print(f"  {k}: {v}")
except Exception as e:
    print(f"Error: {e}")
