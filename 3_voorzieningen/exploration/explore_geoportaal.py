import urllib.request
import json

url = "https://geoportaal.fryslan.nl/arcgis/rest/services/?f=json"
req = urllib.request.Request(url, headers={"User-Agent": "DUS-Exploration/1.0"})

try:
    print(f"Fetching services from Fryslan Geoportaal...")
    with urllib.request.urlopen(req) as response:
        data = json.loads(response.read().decode("utf-8"))
        services = data.get("services", [])
        folders = data.get("folders", [])
        print(f"Found {len(services)} root services and {len(folders)} folders.")
        print("\nRoot services:")
        for s in services:
            print(f"- {s.get('name')} ({s.get('type')})")
        print("\nFolders:")
        for f in folders:
            print(f"- {f}")
except Exception as e:
    print(f"Error: {e}")
