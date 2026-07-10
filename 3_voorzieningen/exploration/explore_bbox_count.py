import urllib.request
import json

url = "https://api.pdok.nl/brt/top10nl/ogc/v1/collections/terrein_vlak/items?bbox=4.7,52.8,6.5,53.6&limit=10"
req = urllib.request.Request(
    url,
    headers={"User-Agent": "DUS-Exploration/1.0"}
)

try:
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode("utf-8"))
        number_matched = data.get("numberMatched")
        number_returned = data.get("numberReturned")
        print(f"Number matched: {number_matched}")
        print(f"Number returned: {number_returned}")
        features = data.get("features", [])
        if features:
            print("Attributes of first feature:")
            print(features[0]["properties"])
except Exception as e:
    print(f"Error: {e}")
