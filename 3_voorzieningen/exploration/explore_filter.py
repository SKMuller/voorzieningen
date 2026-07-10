import urllib.request
import urllib.parse
import json

# Try to filter by typelandgebruik
url = "https://api.pdok.nl/brt/top10nl/ogc/v1/collections/terrein_vlak/items?typelandgebruik=sportterrein&limit=5"
req = urllib.request.Request(
    url,
    headers={"User-Agent": "DUS-Exploration/1.0"}
)

try:
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode("utf-8"))
        features = data.get("features", [])
        print(f"Filtering with typelandgebruik=sportterrein returned {len(features)} features.")
        if features:
            print(f"First feature typelandgebruik: {features[0]['properties'].get('typelandgebruik')}")
            print(f"First feature keys: {list(features[0]['properties'].keys())}")
except Exception as e:
    print(f"Error filtering: {e}")
