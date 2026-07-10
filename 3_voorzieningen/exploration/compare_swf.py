import json
from pathlib import Path
import urllib.request
import urllib.parse
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point

TEMP_DIR = Path(__file__).resolve().parent / "temp"
swf_file = TEMP_DIR / "swf_sportlocaties_raw.json"

if not swf_file.exists():
    print(f"Error: {swf_file} does not exist.")
    exit(1)

# Load Súdwest-Fryslân WFS data
print("Loading Súdwest-Fryslân WFS data...")
with open(swf_file, "r", encoding="utf-8") as f:
    swf_raw = json.load(f)

# Convert to GeoDataFrame (assuming coordinates are in RD EPSG:28992)
features = swf_raw.get("features", [])
swf_rows = []
for f in features:
    props = f.get("properties", {}).copy()
    geom = f.get("geometry")
    if geom and geom.get("type") == "Point":
        coords = geom.get("coordinates")
        props["geometry"] = Point(coords[0], coords[1])
    else:
        props["geometry"] = None
    swf_rows.append(props)

# Súdwest-Fryslân WFS coordinates are in Rijksdriehoekstelsel (RD) EPSG:28992
swf_gdf_rd = gpd.GeoDataFrame(swf_rows, geometry="geometry", crs="EPSG:28992")
swf_gdf_rd = swf_gdf_rd[swf_gdf_rd.geometry.notna()].copy()

print(f"Total valid geometries in SWF WFS: {len(swf_gdf_rd)}")

# Convert to WGS84 to get lat/lon bounds for Overpass API
swf_gdf_wgs = swf_gdf_rd.to_crs("EPSG:4326")
minx, miny, maxx, maxy = swf_gdf_wgs.total_bounds
print(f"SWF WGS84 Bounding Box: {miny:.6f}, {minx:.6f}, {maxy:.6f}, {maxx:.6f}")

# Download OSM Sports for Súdwest-Fryslân using the exact bounding box
print("Downloading OSM sports facilities for Súdwest-Fryslân...")
query = f"""
[out:json][timeout:180];
(
  nw["leisure"="sports_centre"]({miny:.6f},{minx:.6f},{maxy:.6f},{maxx:.6f});
  nw["leisure"="pitch"]({miny:.6f},{minx:.6f},{maxy:.6f},{maxx:.6f});
  nw["leisure"="sports_hall"]({miny:.6f},{minx:.6f},{maxy:.6f},{maxx:.6f});
  nw["leisure"="stadium"]({miny:.6f},{minx:.6f},{maxy:.6f},{maxx:.6f});
  nw["leisure"="track"]({miny:.6f},{minx:.6f},{maxy:.6f},{maxx:.6f});
  nw["leisure"="swimming_pool"]({miny:.6f},{minx:.6f},{maxy:.6f},{maxx:.6f});
  nw["leisure"="horse_riding"]({miny:.6f},{minx:.6f},{maxy:.6f},{maxx:.6f});
);
out center tags;
"""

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

try:
    with urllib.request.urlopen(req, timeout=120) as response:
        osm_raw = json.loads(response.read().decode("utf-8"))
        
    # Convert OSM to GeoDataFrame
    osm_features = osm_raw.get("elements", [])
    print(f"OSM Sports: found {len(osm_features)} elements in SWF area.")
    
    # Save raw OSM
    with open(TEMP_DIR / "osm_swf_sports_raw.json", "w", encoding="utf-8") as f:
        json.dump(osm_raw, f, indent=2)
        
    osm_rows = []
    for el in osm_features:
        props = el.get("tags", {}).copy()
        props["osm_id"] = el["id"]
        props["osm_type"] = el["type"]
        if el["type"] == "node":
            lon = el.get("lon")
            lat = el.get("lat")
        else:
            center = el.get("center") or {}
            lon = center.get("lon")
            lat = center.get("lat")
            
        if lon is not None and lat is not None:
            props["geometry"] = Point(lon, lat)
        else:
            props["geometry"] = None
        osm_rows.append(props)
        
    osm_gdf = gpd.GeoDataFrame(osm_rows, geometry="geometry", crs="EPSG:4326")
    osm_gdf = osm_gdf[osm_gdf.geometry.notna()].copy()
    osm_gdf_rd = osm_gdf.to_crs("EPSG:28992")
    
    # Match geographically: check for each SWF facility if there is an OSM feature within 100 meters
    matched_swf = gpd.sjoin_nearest(
        swf_gdf_rd,
        osm_gdf_rd,
        how="left",
        max_distance=100.0,
        distance_col="match_distance"
    )
    
    # Calculate match statistics
    # Since a single SWF feature can join with multiple OSM features, let's group by SWF ID
    swf_gdf_rd["has_match"] = swf_gdf_rd["id"].isin(matched_swf[matched_swf["osm_id"].notna()]["id"])
    matched_count = swf_gdf_rd["has_match"].sum()
    unmatched_swf = swf_gdf_rd[~swf_gdf_rd["has_match"]]
    
    print("\n--- Geographical Comparison (100m radius) ---")
    print(f"SWF Municipal facilities matched with OSM: {matched_count} / {len(swf_gdf_rd)} ({matched_count/len(swf_gdf_rd)*100:.1f}%)")
    print(f"SWF Municipal facilities NOT in OSM: {len(swf_gdf_rd) - matched_count}")
    
    # Show some examples of SWF facilities NOT in OSM
    if not unmatched_swf.empty:
        print("\nExamples of municipal facilities NOT found in OSM within 100m:")
        for idx, row in unmatched_swf.head(10).iterrows():
            print(f"  - Name: {row['naam_accommodatie']} (Type: {row['type']}, Association: {row['naam_vereniging']}, Town: {row['woonplaats']})")
            
    # Match the other way: check how many OSM features are matched to a municipal facility
    matched_osm = gpd.sjoin_nearest(
        osm_gdf_rd,
        swf_gdf_rd,
        how="left",
        max_distance=100.0,
        distance_col="match_distance"
    )
    
    # Group by osm_id
    osm_gdf_rd["has_match"] = osm_gdf_rd["osm_id"].isin(matched_osm[matched_osm["id"].notna()]["osm_id"])
    osm_matched_count = osm_gdf_rd["has_match"].sum()
    
    print(f"\nOSM facilities matched with Municipal data: {osm_matched_count} / {len(osm_gdf_rd)} ({osm_matched_count/len(osm_gdf_rd)*100:.1f}%)")
    print(f"OSM facilities NOT in Municipal data: {len(osm_gdf_rd) - osm_matched_count}")
    
    # Show what types of OSM facilities are NOT in the municipal dataset
    unmatched_osm = osm_gdf_rd[~osm_gdf_rd["has_match"]]
    if not unmatched_osm.empty:
        print("\nExamples of OSM facilities NOT found in Municipal data within 100m:")
        for idx, row in unmatched_osm.head(10).iterrows():
            name = row.get("name", "Unnamed")
            leisure = row.get("leisure", "Unknown")
            sport = row.get("sport", "Unknown")
            print(f"  - Name: {name} (Leisure: {leisure}, Sport: {sport})")
            
    # Write a summary text file
    summary = f"""
SWF WFS vs OSM Sports Comparison Summary:

1. Feature Counts in Súdwest-Fryslân:
   - Súdwest-Fryslân WFS dataset: {len(swf_gdf_rd)} facilities
   - OpenStreetMap (OSM) dataset: {len(osm_gdf_rd)} facilities

2. Matching (100-meter radius):
   - WFS facilities found in OSM: {matched_count} / {len(swf_gdf_rd)} ({matched_count/len(swf_gdf_rd)*100:.1f}%)
   - WFS facilities missing from OSM: {len(swf_gdf_rd) - matched_count} ({(len(swf_gdf_rd) - matched_count)/len(swf_gdf_rd)*100:.1f}%)
   - OSM facilities found in WFS: {osm_matched_count} / {len(osm_gdf_rd)} ({osm_matched_count/len(osm_gdf_rd)*100:.1f}%)
   - OSM facilities missing from WFS: {len(osm_gdf_rd) - osm_matched_count} ({(len(osm_gdf_rd) - osm_matched_count)/len(osm_gdf_rd)*100:.1f}%)

3. Analysis of discrepancies:
   - Municipal WFS features missing from OSM represent indoor/outdoor school gym halls or minor fields that the local community hasn't mapped in detail on OSM.
   - OSM features missing from Municipal WFS represent non-municipal assets such as commercial fitness centers, private horse riding stables, school playground fields, and community-mapped public courts not owned/leased by the municipality.
"""
    print(summary)
    with open(TEMP_DIR / "swf_comparison_results.txt", "w", encoding="utf-8") as f:
        f.write(summary)
        
    print(f"Saved SWF comparison results to {TEMP_DIR / 'swf_comparison_results.txt'}")
        
except Exception as e:
    print(f"Error in comparison: {e}")
