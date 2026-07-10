import urllib.request
import json

url = "https://api.pdok.nl/brt/top10nl/ogc/v1/collections/terrein_vlak/queryables"
req = urllib.request.Request(
    url,
    headers={"User-Agent": "DUS-Exploration/1.0"}
)

try:
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode("utf-8"))
        properties = data.get("properties", {})
        print("Queryable properties:")
        for k, v in properties.items():
            print(f"- {k}: {v.get('type')} ({v.get('description', '')})")
except Exception as e:
    print(f"Error querying queryables: {e}")
