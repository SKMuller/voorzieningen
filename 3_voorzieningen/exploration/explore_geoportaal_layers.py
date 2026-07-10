import urllib.request
import json

def get_layers(service_path):
    url = f"https://geoportaal.fryslan.nl/arcgis/rest/services/{service_path}/MapServer?f=json"
    req = urllib.request.Request(url, headers={"User-Agent": "DUS-Exploration/1.0"})
    try:
        with urllib.request.urlopen(req) as response:
            data = json.loads(response.read().decode("utf-8"))
            layers = data.get("layers", [])
            print(f"\nLayers in {service_path}:")
            for l in layers:
                print(f"  - ID: {l.get('id')}, Name: {l.get('name')} (parent: {l.get('parentLayerId')})")
    except Exception as e:
        print(f"Error for {service_path}: {e}")

get_layers("Themas/recreatie")
get_layers("Themas/natuur")
