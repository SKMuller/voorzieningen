import urllib.request
import urllib.parse
import json
import os
from pathlib import Path

# Bounding box for Leeuwarden
# format for OSM: minlat,minlon,maxlat,maxlon
# format for PDOK: minlon,minlat,maxlon,maxlat
BBOX_PDOK = "5.75,53.18,5.83,53.22"
BBOX_OSM = "53.18,5.75,53.22,5.83"

TEMP_DIR = Path(__file__).resolve().parent / "temp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

# ----------------------------------------------------
# 1. Download OpenStreetMap Data
# ----------------------------------------------------
def download_osm_sports():
    print("Downloading OSM sports facilities...")
    query = f"""
    [out:json][timeout:180];
    (
      nw["leisure"="sports_centre"](53.18,5.75,53.22,5.83);
      nw["leisure"="pitch"](53.18,5.75,53.22,5.83);
      nw["leisure"="sports_hall"](53.18,5.75,53.22,5.83);
      nw["leisure"="stadium"](53.18,5.75,53.22,5.83);
      nw["leisure"="track"](53.18,5.75,53.22,5.83);
      nw["leisure"="swimming_pool"](53.18,5.75,53.22,5.83);
      nw["leisure"="horse_riding"](53.18,5.75,53.22,5.83);
    );
    out center tags;
    """
    return query_overpass(query)

def download_osm_green():
    print("Downloading OSM green spaces...")
    query = f"""
    [out:json][timeout:180];
    (
      nw["leisure"="park"](53.18,5.75,53.22,5.83);
      nw["landuse"="recreation_ground"](53.18,5.75,53.22,5.83);
      nw["leisure"="garden"](53.18,5.75,53.22,5.83);
      nw["leisure"="playground"](53.18,5.75,53.22,5.83);
      nw["boundary"="national_park"](53.18,5.75,53.22,5.83);
      nw["leisure"="nature_reserve"](53.18,5.75,53.22,5.83);
    );
    out center tags;
    """
    return query_overpass(query)

def query_overpass(query):
    url = "https://overpass-api.de/api/interpreter"
    data = urllib.parse.urlencode({"data": query}).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "User-Agent": "DUS-Exploration/1.0",
            "Content-Type": "application/x-www-form-urlencoded"
        },
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=120) as response:
        return json.loads(response.read().decode("utf-8"))

# ----------------------------------------------------
# 2. Download PDOK BRT Data
# ----------------------------------------------------
def download_pdok_collection(collection_name):
    print(f"Downloading PDOK BRT {collection_name}...")
    features = []
    url = f"https://api.pdok.nl/brt/top10nl/ogc/v1/collections/{collection_name}/items?bbox={BBOX_PDOK}&limit=1000&f=json"
    
    while url:
        print(f"  Fetching: {url[:100]}...")
        req = urllib.request.Request(url, headers={"User-Agent": "DUS-Exploration/1.0"})
        try:
            with urllib.request.urlopen(req) as response:
                data = json.loads(response.read().decode("utf-8"))
                new_feats = data.get("features", [])
                features.extend(new_feats)
                print(f"  Got {len(new_feats)} features (Total so far: {len(features)})")
                
                next_url = None
                for link in data.get("links", []):
                    if link.get("rel") == "next" and link.get("type") == "application/geo+json":
                        next_url = link.get("href")
                        break
                url = next_url
        except Exception as e:
            print(f"  Error: {e}")
            break
            
    return features

# ----------------------------------------------------
# 3. Analyze and Compare
# ----------------------------------------------------
def main():
    # 1. Fetch OSM Sports
    osm_sports_data = download_osm_sports()
    osm_sports_elements = osm_sports_data.get("elements", [])
    print(f"OSM Sports: found {len(osm_sports_elements)} elements")
    
    # 2. Fetch OSM Green
    osm_green_data = download_osm_green()
    osm_green_elements = osm_green_data.get("elements", [])
    print(f"OSM Green: found {len(osm_green_elements)} elements")

    # 3. Fetch PDOK Terrein & Functional
    pdok_terrein = download_pdok_collection("terrein_vlak")
    pdok_functional = download_pdok_collection("functioneel_gebied_vlak")
    
    # Save raw PDOK
    with open(TEMP_DIR / "pdok_terrein_raw.json", "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": pdok_terrein}, f, indent=2)
    with open(TEMP_DIR / "pdok_functional_raw.json", "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": pdok_functional}, f, indent=2)

    # Filter PDOK Sports & Green
    pdok_sports = []
    pdok_green = []
    
    # Sports types in functional area
    sports_fg_types = {
        "sportterrein, sportcomplex",
        "tennispark",
        "zwembadcomplex",
        "circuit",
        "crossbaan",
        "kartingbaan",
        "renbaan",
        "ijsbaan"
    }
    
    # Green types in functional area
    green_fg_types = {
        "park",
        "volkstuinen",
        "heemtuin",
        "dierentuin, safaripark",
        "botanische tuin",
        "attractiepark",
        "camping, kampeerterrein"
    }
    
    # Green types in terrain base cover
    green_terrein_types = {
        "bos: loofbos",
        "bos: naaldbos",
        "bos: gemengd bos",
        "heide",
        "grasland" # Grasland can be agrarisch, but contains green open spaces
    }

    # Process functional areas
    for f in pdok_functional:
        props = f.get("properties", {})
        fg_type = props.get("typefunctioneelgebied")
        if fg_type in sports_fg_types:
            pdok_sports.append(f)
        elif fg_type in green_fg_types:
            pdok_green.append(f)

    # Process terrains
    for f in pdok_terrein:
        props = f.get("properties", {})
        lu = props.get("typelandgebruik")
        if lu in green_terrein_types:
            pdok_green.append(f)

    # Helper function to check if PDOK feature has a name
    def get_pdok_name(feat):
        props = feat.get("properties", {})
        return props.get("naamnl") or props.get("naamfries") or props.get("naam")

    # Analyze OSM attributes
    print("\n--- OSM Sports Types ---")
    osm_sports_types = {}
    osm_sports_named = 0
    for el in osm_sports_elements:
        tags = el.get("tags", {})
        leisure = tags.get("leisure")
        osm_sports_types[leisure] = osm_sports_types.get(leisure, 0) + 1
        if "name" in tags:
            osm_sports_named += 1
    for k, v in osm_sports_types.items():
        print(f"  {k}: {v}")
    print(f"  With name attribute: {osm_sports_named} / {len(osm_sports_elements)}")

    print("\n--- OSM Green Types ---")
    osm_green_types = {}
    osm_green_named = 0
    for el in osm_green_elements:
        tags = el.get("tags", {})
        leisure = tags.get("leisure")
        landuse = tags.get("landuse")
        boundary = tags.get("boundary")
        key = leisure or landuse or boundary or "unknown"
        osm_green_types[key] = osm_green_types.get(key, 0) + 1
        if "name" in tags:
            osm_green_named += 1
    for k, v in osm_green_types.items():
        print(f"  {k}: {v}")
    print(f"  With name attribute: {osm_green_named} / {len(osm_green_elements)}")

    # Analyze PDOK attributes
    pdok_sports_named = sum(1 for f in pdok_sports if get_pdok_name(f) is not None)
    pdok_green_named = sum(1 for f in pdok_green if get_pdok_name(f) is not None)
    
    print("\n--- PDOK Names ---")
    print(f"Sportterrein total: {len(pdok_sports)}")
    print(f"Sportterrein named: {pdok_sports_named} / {len(pdok_sports)}")
    print(f"Recreational green total: {len(pdok_green)}")
    print(f"Recreational green named: {pdok_green_named} / {len(pdok_green)}")

    # Summary analysis text with safe division formatting
    osm_sports_pct = (osm_sports_named / len(osm_sports_elements) * 100) if osm_sports_elements else 0
    pdok_sports_pct = (pdok_sports_named / len(pdok_sports) * 100) if pdok_sports else 0
    
    osm_green_pct = (osm_green_named / len(osm_green_elements) * 100) if osm_green_elements else 0
    pdok_green_pct = (pdok_green_named / len(pdok_green) * 100) if pdok_green else 0

    summary = f"""
Leeuwarden BBOX Comparison Summary:

SPORTVOORZIENINGEN:
- OSM elements: {len(osm_sports_elements)}
  - Named: {osm_sports_named} ({osm_sports_pct:.1f}%)
  - Types: {dict(sorted(osm_sports_types.items(), key=lambda x: x[1], reverse=True))}
- PDOK (functioneel_gebied matching sports): {len(pdok_sports)}
  - Named: {pdok_sports_named} ({pdok_sports_pct:.1f}%)
  - Types: {list(set(f.get("properties", {}).get("typefunctioneelgebied") for f in pdok_sports))}
  
RECREATIEF GROEN:
- OSM elements: {len(osm_green_elements)}
  - Named: {osm_green_named} ({osm_green_pct:.1f}%)
  - Types: {dict(sorted(osm_green_types.items(), key=lambda x: x[1], reverse=True))}
- PDOK green features (terrain base cover + functional areas): {len(pdok_green)}
  - Named: {pdok_green_named} ({pdok_green_pct:.1f}%)
"""
    print(summary)
    
    with open(TEMP_DIR / "comparison_summary.txt", "w", encoding="utf-8") as f:
        f.write(summary)
        
    print(f"Saved local comparison outputs in: {TEMP_DIR}")

if __name__ == "__main__":
    main()
