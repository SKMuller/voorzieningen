import urllib.request
import json

url = "https://geoportaal.fryslan.nl/arcgis/rest/services/Themas/?f=json"
req = urllib.request.Request(url, headers={"User-Agent": "DUS-Exploration/1.0"})

try:
    print(f"Fetching services from Fryslan Geoportaal / Themas...")
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode("utf-8"))
        services = data.get("services", [])
        print(f"Found {len(services)} services in folder Themas:")
        for s in services:
            print(f"- {s.get('name')} ({s.get('type')})")
except Exception as e:
    print(f"Error: {e}")
