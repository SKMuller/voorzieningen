import urllib.request
import json

url = "https://api.pdok.nl/brt/top10nl/ogc/v1/collections/terrein_vlak/schema?f=json"
req = urllib.request.Request(
    url,
    headers={"User-Agent": "DUS-Exploration/1.0"}
)

try:
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode("utf-8"))
        print(json.dumps(data, indent=2))
except Exception as e:
    print(f"Error: {e}")
