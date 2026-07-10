import urllib.request
import json

url = "https://api.pdok.nl/brt/top10nl/ogc/v1/collections?f=json"
req = urllib.request.Request(
    url,
    headers={"User-Agent": "DUS-Exploration/1.0"}
)

try:
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode("utf-8"))
        collections = data.get("collections", [])
        print(f"Total collections: {len(collections)}")
        for col in collections:
            print(f"- ID: {col.get('id')}, Title: {col.get('title')}")
except Exception as e:
    print(f"Error querying OGC API: {e}")
