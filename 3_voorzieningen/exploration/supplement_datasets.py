import urllib.request
import json
from pathlib import Path
import pandas as pd
import geopandas as gpd
from shapely.geometry import shape, Point

# Paths
BASE_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = BASE_DIR / "3_voorzieningen" / "processed"
TEMP_DIR = BASE_DIR / "3_voorzieningen" / "exploration" / "temp"

# BBox of Fryslân (WGS84)
BBOX_FRYSLAN = "4.7,52.7,6.6,53.6"

# Load boundaries for region assignment
swf_poly_path = Path(r"g:\Other computers\Mijn computer\YER\SWF\eindproject\Groenbeeld\Data\Gemeentegrens_zonder_IJsselmeer.gpkg")
buurten_path = Path(r"g:\Other computers\Mijn computer\YER\SWF\eindproject\Groenbeeld - kopie\Tutorial_grondwaterstand\cbs_buurten.gpkg")

print("Loading boundary files...")
swf_poly = gpd.read_file(swf_poly_path).to_crs("EPSG:28992")
buurten_gdf = gpd.read_file(buurten_path).to_crs("EPSG:28992")

def fetch_ogc_features(collection_url, bbox=BBOX_FRYSLAN):
    features = []
    url = f"{collection_url}/items?bbox={bbox}&limit=1000"
    while url:
        print(f"  Fetching: {url}")
        req = urllib.request.Request(url, headers={"User-Agent": "DUS-Validator/1.0"})
        try:
            with urllib.request.urlopen(req) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                features.extend(data.get("features", []))
                
                next_link = None
                for link in data.get("links", []):
                    if link.get("rel") == "next":
                        next_link = link.get("href")
                        break
                url = next_link
        except Exception as e:
            print(f"Error fetching OGC features: {e}")
            break
    return features

def fetch_arcgis_features(layer_url):
    features = []
    offset = 0
    limit = 1000
    while True:
        url = f"{layer_url}/query?where=1%3D1&outFields=*&outSR=4326&f=geojson&resultOffset={offset}&resultRecordCount={limit}"
        print(f"  Fetching: {url}")
        req = urllib.request.Request(url, headers={"User-Agent": "DUS-Validator/1.0"})
        try:
            with urllib.request.urlopen(req) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                feats = data.get("features", [])
                if not feats:
                    break
                features.extend(feats)
                if len(feats) < limit:
                    break
                offset += limit
        except Exception as e:
            print(f"Error fetching ArcGIS features: {e}")
            break
    return features

def load_as_gdf(features):
    rows = []
    for f in features:
        geom_dict = f.get("geometry")
        if not geom_dict:
            continue
        try:
            geom = shape(geom_dict)
            props = f.get("properties", {}).copy()
            props["geometry"] = geom
            rows.append(props)
        except:
            continue
    if not rows:
        return gpd.GeoDataFrame(columns=["geometry"], crs="EPSG:4326")
    return gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:4326")

def main():
    print("==================================================")
    print("START SUPPLEMENTING DATASETS FROM REFERENCES")
    print("==================================================")

    # 1. Fetch reference layers
    print("\nOphalen referentie-layers...")
    
    print("\nBRT Top10NL Functional Areas...")
    brt_features = fetch_ogc_features("https://api.pdok.nl/brt/top10nl/ogc/v1/collections/functioneel_gebied_vlak")
    brt_gdf = load_as_gdf(brt_features).to_crs("EPSG:28992")

    print("\nBGT Functional Areas...")
    bgt_features = fetch_ogc_features("https://api.pdok.nl/lv/bgt/ogc/v1/collections/functioneelgebied")
    bgt_gdf = load_as_gdf(bgt_features).to_crs("EPSG:28992")

    print("\nNatura 2000...")
    n2k_features = fetch_arcgis_features("https://geoportaal.fryslan.nl/arcgis/rest/services/Themas/natuur/MapServer/0")
    n2k_gdf = load_as_gdf(n2k_features).to_crs("EPSG:28992")

    print("\nNatuurnetwerk Nederland (NNN)...")
    nnn_features = fetch_arcgis_features("https://geoportaal.fryslan.nl/arcgis/rest/services/Themas/natuur/MapServer/1")
    nnn_gdf = load_as_gdf(nnn_features).to_crs("EPSG:28992")

    print("\nZwemwater...")
    zwemwater_features = fetch_arcgis_features("https://geoportaal.fryslan.nl/arcgis/rest/services/Themas/recreatie/MapServer/28")
    zwemwater_gdf = load_as_gdf(zwemwater_features).to_crs("EPSG:28992")

    # 2. Process Sport
    print("\n--- Sportvoorzieningen aanvullen ---")
    sport_csv = PROCESSED_DIR / "sport.csv"
    if sport_csv.exists():
        sport_df = pd.read_csv(sport_csv)
        sport_gdf = gpd.GeoDataFrame(
            sport_df,
            geometry=gpd.points_from_xy(sport_df["sport_lon"], sport_df["sport_lat"]),
            crs="EPSG:4326"
        ).to_crs("EPSG:28992")
        
        # Filter sport references
        sport_brt = brt_gdf[brt_gdf["typefunctioneelgebied"].isin(["sportterrein", "stadion", "zwembadcomplex", "ijsbaan", "golfbaan"])].copy()
        sport_bgt = bgt_gdf[bgt_gdf["plus_type"].isin(["sportterrein", "ijsbaan", "maneges"])].copy()
        
        # Find unmatched references
        new_records = []
        new_id_counter = 1
        
        # Helper to check if a geometry is already covered by existing points within 100m
        def is_unmatched(geom):
            if len(sport_gdf) == 0:
                return True
            # Distance check
            distances = sport_gdf.geometry.distance(geom.representative_point())
            return not (distances < 100.0).any()

        # Check BRT
        for idx, row in sport_brt.iterrows():
            if is_unmatched(row.geometry):
                pt = row.geometry.representative_point()
                pt_wgs = gpd.GeoSeries([pt], crs="EPSG:28992").to_crs("EPSG:4326").iloc[0]
                
                name = row.get("naamnl") or f"Sportterrein (BRT)"
                
                new_records.append({
                    "sport_id": f"ref_brt_sp_{new_id_counter}",
                    "sport_lon": pt_wgs.x,
                    "sport_lat": pt_wgs.y,
                    "name": name,
                    "leisure": "sports_centre" if row["typefunctioneelgebied"] == "zwembadcomplex" else "pitch",
                    "sport": row["typefunctioneelgebied"],
                    "source": "brt_top10nl",
                    "osm_type": "reference",
                    "bag_gevalideerd": False,
                    "bag_match_type": "geen_match"
                })
                new_id_counter += 1

        # Check BGT
        for idx, row in sport_bgt.iterrows():
            if is_unmatched(row.geometry):
                pt = row.geometry.representative_point()
                pt_wgs = gpd.GeoSeries([pt], crs="EPSG:28992").to_crs("EPSG:4326").iloc[0]
                
                name = f"Sportlocatie (BGT)"
                
                new_records.append({
                    "sport_id": f"ref_bgt_sp_{new_id_counter}",
                    "sport_lon": pt_wgs.x,
                    "sport_lat": pt_wgs.y,
                    "name": name,
                    "leisure": "pitch",
                    "sport": row["plus_type"],
                    "source": "bgt",
                    "osm_type": "reference",
                    "bag_gevalideerd": False,
                    "bag_match_type": "geen_match"
                })
                new_id_counter += 1

        # Check Zwemwater
        for idx, row in zwemwater_gdf.iterrows():
            if is_unmatched(row.geometry):
                pt = row.geometry.representative_point()
                pt_wgs = gpd.GeoSeries([pt], crs="EPSG:28992").to_crs("EPSG:4326").iloc[0]
                
                name = row.get("NAAM") or "Zwemwaterlocatie"
                
                new_records.append({
                    "sport_id": f"ref_prov_sp_{new_id_counter}",
                    "sport_lon": pt_wgs.x,
                    "sport_lat": pt_wgs.y,
                    "name": name,
                    "leisure": "swimming_pool",
                    "sport": "swimming",
                    "source": "provincie_fryslan",
                    "osm_type": "reference",
                    "bag_gevalideerd": False,
                    "bag_match_type": "geen_match"
                })
                new_id_counter += 1

        if new_records:
            new_df = pd.DataFrame(new_records)
            
            # Spatial join to assign gemeente and buurt
            new_gdf = gpd.GeoDataFrame(
                new_df,
                geometry=gpd.points_from_xy(new_df["sport_lon"], new_df["sport_lat"]),
                crs="EPSG:4326"
            ).to_crs("EPSG:28992")
            
            joined_muni = gpd.sjoin(new_gdf, swf_poly, how="left", predicate="within")
            in_swf = joined_muni["index_right"].notna()
            joined_buurten = gpd.sjoin(new_gdf, buurten_gdf, how="left", predicate="within")
            
            new_df["gemeente"] = "Overige gemeenten"
            new_df.loc[in_swf, "gemeente"] = "Súdwest-Fryslân"
            new_df["buurt"] = ""
            new_df.loc[in_swf, "buurt"] = joined_buurten.loc[in_swf, "BU_NAAM"].fillna("Onbekend")
            
            # Combine
            sport_df = pd.concat([sport_df, new_df], ignore_index=True)
            sport_df.to_csv(sport_csv, index=False)
            print(f"  Toegevoegd aan sport.csv: {len(new_records)} nieuwe locaties.")
        else:
            print("  Geen nieuwe sportlocaties gevonden.")

    # 3. Process Groen
    print("\n--- Recreatief Groen aanvullen ---")
    groen_csv = PROCESSED_DIR / "recreatief_groen.csv"
    if groen_csv.exists():
        groen_df = pd.read_csv(groen_csv)
        groen_gdf = gpd.GeoDataFrame(
            groen_df,
            geometry=gpd.points_from_xy(groen_df["groen_lon"], groen_df["groen_lat"]),
            crs="EPSG:4326"
        ).to_crs("EPSG:28992")
        
        # Filter groen references
        groen_brt = brt_gdf[brt_gdf["typefunctioneelgebied"].isin(["park", "natuurreservaat", "volkstuin", "begraafplaats", "dierentuin", "recreatieterrein"])].copy()
        groen_bgt = bgt_gdf[bgt_gdf["plus_type"].isin(["park", "volkstuin", "begraafplaats", "dierentuin", "natuurgebied", "recreatieterrein", "speelvoorziening"])].copy()
        
        # Find unmatched references
        new_records = []
        new_id_counter = 1
        
        def is_unmatched_groen(geom):
            if len(groen_gdf) == 0:
                return True
            distances = groen_gdf.geometry.distance(geom.representative_point())
            return not (distances < 100.0).any()

        # Check BRT
        for idx, row in groen_brt.iterrows():
            if is_unmatched_groen(row.geometry):
                pt = row.geometry.representative_point()
                pt_wgs = gpd.GeoSeries([pt], crs="EPSG:28992").to_crs("EPSG:4326").iloc[0]
                
                name = row.get("naamnl") or f"{row['typefunctioneelgebied'].capitalize()} (BRT)"
                
                new_records.append({
                    "groen_id": f"ref_brt_gr_{new_id_counter}",
                    "groen_lon": pt_wgs.x,
                    "groen_lat": pt_wgs.y,
                    "name": name,
                    "leisure": "playground" if row["typefunctioneelgebied"] == "speelvoorziening" else "park",
                    "match_type": "leisure_playground" if row["typefunctioneelgebied"] == "speelvoorziening" else "leisure_park",
                    "source": "brt_top10nl",
                    "osm_type": "reference",
                    "bag_gevalideerd": False,
                    "bag_match_type": "geen_match"
                })
                new_id_counter += 1

        # Check BGT
        for idx, row in groen_bgt.iterrows():
            if is_unmatched_groen(row.geometry):
                pt = row.geometry.representative_point()
                pt_wgs = gpd.GeoSeries([pt], crs="EPSG:28992").to_crs("EPSG:4326").iloc[0]
                
                name = f"{row['plus_type'].capitalize()} (BGT)"
                
                new_records.append({
                    "groen_id": f"ref_bgt_gr_{new_id_counter}",
                    "groen_lon": pt_wgs.x,
                    "groen_lat": pt_wgs.y,
                    "name": name,
                    "leisure": "playground" if row["plus_type"] == "speelvoorziening" else "park",
                    "match_type": "leisure_playground" if row["plus_type"] == "speelvoorziening" else "leisure_park",
                    "source": "bgt",
                    "osm_type": "reference",
                    "bag_gevalideerd": False,
                    "bag_match_type": "geen_match"
                })
                new_id_counter += 1

        # Check Natura 2000
        for idx, row in n2k_gdf.iterrows():
            if is_unmatched_groen(row.geometry):
                pt = row.geometry.representative_point()
                pt_wgs = gpd.GeoSeries([pt], crs="EPSG:28992").to_crs("EPSG:4326").iloc[0]
                
                name = row.get("NAAM_N2K") or "Natuurgebied (N2K)"
                
                new_records.append({
                    "groen_id": f"ref_prov_gr_{new_id_counter}",
                    "groen_lon": pt_wgs.x,
                    "groen_lat": pt_wgs.y,
                    "name": name,
                    "leisure": "nature_reserve",
                    "match_type": "leisure_nature_reserve",
                    "source": "provincie_fryslan",
                    "osm_type": "reference",
                    "bag_gevalideerd": False,
                    "bag_match_type": "geen_match"
                })
                new_id_counter += 1

        if new_records:
            new_df = pd.DataFrame(new_records)
            
            # Spatial join to assign gemeente and buurt
            new_gdf = gpd.GeoDataFrame(
                new_df,
                geometry=gpd.points_from_xy(new_df["groen_lon"], new_df["groen_lat"]),
                crs="EPSG:4326"
            ).to_crs("EPSG:28992")
            
            joined_muni = gpd.sjoin(new_gdf, swf_poly, how="left", predicate="within")
            in_swf = joined_muni["index_right"].notna()
            joined_buurten = gpd.sjoin(new_gdf, buurten_gdf, how="left", predicate="within")
            
            new_df["gemeente"] = "Overige gemeenten"
            new_df.loc[in_swf, "gemeente"] = "Súdwest-Fryslân"
            new_df["buurt"] = ""
            new_df.loc[in_swf, "buurt"] = joined_buurten.loc[in_swf, "BU_NAAM"].fillna("Onbekend")
            
            # Combine
            groen_df = pd.concat([groen_df, new_df], ignore_index=True)
            groen_df.to_csv(groen_csv, index=False)
            print(f"  Toegevoegd aan recreatief_groen.csv: {len(new_records)} nieuwe locaties.")
        else:
            print("  Geen nieuwe groenlocaties gevonden.")

    print("\n==================================================")
    print("FINISHED SUPPLEMENTING DATASETS")
    print("==================================================")

if __name__ == "__main__":
    main()
