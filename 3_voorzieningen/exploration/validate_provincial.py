import urllib.request
import urllib.parse
import json
from pathlib import Path
import pandas as pd
import geopandas as gpd
from shapely.geometry import shape, Point

# Paths
BASE_DIR = Path(__file__).resolve().parents[2]
PROCESSED_DIR = BASE_DIR / "3_voorzieningen" / "processed"
TEMP_DIR = BASE_DIR / "3_voorzieningen" / "exploration" / "temp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

# BBox of Fryslân (WGS84)
BBOX_FRYSLAN = "4.7,52.7,6.6,53.6"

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
                
                # Paging link
                next_link = None
                for link in data.get("links", []):
                    if link.get("rel") == "next":
                        next_link = link.get("href")
                        break
                url = next_link
        except Exception as e:
            print(f"Error fetching OGC features from {collection_url}: {e}")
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
            print(f"Error fetching ArcGIS features from {layer_url}: {e}")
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
        except Exception as e:
            continue
    if not rows:
        return gpd.GeoDataFrame(columns=["geometry"], crs="EPSG:4326")
    return gpd.GeoDataFrame(rows, geometry="geometry", crs="EPSG:4326")

def get_year_from_val(val):
    if pd.isna(val) or not val:
        return None
    try:
        val_str = str(val).strip()
        if len(val_str) >= 4 and val_str[:4].isdigit():
            return int(val_str[:4])
    except:
        pass
    return None

def calc_recency(row):
    years = []
    
    # Extract years from string/date columns
    for field in ["osm_timestamp", "pand_begin_geldigheid", "bouwjaar"]:
        if field in row and pd.notna(row[field]):
            val = str(row[field])
            if len(val) >= 4 and val[:4].isdigit():
                years.append(int(val[:4]))
                
    # Add brt/bgt/prov years
    for field in ["brt_jaar", "bgt_jaar"]:
        if field in row and pd.notna(row[field]) and row[field]:
            try:
                years.append(int(row[field]))
            except:
                pass
                
    # Reference records are brand new from 2026 official WFS
    if row.get("osm_type") == "reference" or row.get("source") in ["brt_top10nl", "bgt", "provincie_fryslan"]:
        years.append(2026)
        
    if not years:
        return 2018, "Verouderd"
        
    max_year = max(years)
    
    if max_year >= 2024:
        return max_year, "Actueel"
    elif max_year >= 2020:
        return max_year, "Matig actueel"
    else:
        return max_year, "Verouderd"

def main():
    print("==================================================")
    print("START PROVINCIAAL-BREDE VALIDATIE")
    print("==================================================")

    # 1. Download reference layers
    print("\n--- STAP 1: Ophalen referentie-layers ---")
    
    print("\n1.1 BRT Top10NL Functional Areas...")
    brt_features = fetch_ogc_features("https://api.pdok.nl/brt/top10nl/ogc/v1/collections/functioneel_gebied_vlak")
    brt_gdf = load_as_gdf(brt_features).to_crs("EPSG:28992")
    print(f"  Totaal BRT gebieden geladen: {len(brt_gdf)}")

    print("\n1.2 BGT Functional Areas...")
    bgt_features = fetch_ogc_features("https://api.pdok.nl/lv/bgt/ogc/v1/collections/functioneelgebied")
    bgt_gdf = load_as_gdf(bgt_features).to_crs("EPSG:28992")
    print(f"  Totaal BGT gebieden geladen: {len(bgt_gdf)}")

    print("\n1.3 Geoportaal Fryslân - Natura 2000...")
    n2k_features = fetch_arcgis_features("https://geoportaal.fryslan.nl/arcgis/rest/services/Themas/natuur/MapServer/0")
    n2k_gdf = load_as_gdf(n2k_features).to_crs("EPSG:28992")
    print(f"  Totaal Natura 2000 gebieden geladen: {len(n2k_gdf)}")

    print("\n1.4 Geoportaal Fryslân - Natuurnetwerk Nederland (NNN)...")
    nnn_features = fetch_arcgis_features("https://geoportaal.fryslan.nl/arcgis/rest/services/Themas/natuur/MapServer/1")
    nnn_gdf = load_as_gdf(nnn_features).to_crs("EPSG:28992")
    print(f"  Totaal Natuurnetwerk gebieden geladen: {len(nnn_gdf)}")

    print("\n1.5 Geoportaal Fryslân - Zwemwater...")
    zwemwater_features = fetch_arcgis_features("https://geoportaal.fryslan.nl/arcgis/rest/services/Themas/recreatie/MapServer/28")
    zwemwater_gdf = load_as_gdf(zwemwater_features).to_crs("EPSG:28992")
    print(f"  Totaal Zwemwater locaties geladen: {len(zwemwater_gdf)}")

    # 2. Process Sport dataset
    print("\n--- STAP 2: Valideren Sportvoorzieningen ---")
    sport_csv_path = PROCESSED_DIR / "sport.csv"
    if sport_csv_path.exists():
        sport_df = pd.read_csv(sport_csv_path)
        sport_pts = gpd.GeoDataFrame(
            sport_df,
            geometry=gpd.points_from_xy(sport_df["sport_lon"], sport_df["sport_lat"]),
            crs="EPSG:4326"
        ).to_crs("EPSG:28992")

        # Buffers for spatial matches (50m)
        sport_pts_buffered = sport_pts.copy()
        sport_pts_buffered["geometry"] = sport_pts.geometry.buffer(50.0)

        # Match with BRT
        # Filters: sportterrein, stadion, zwembadcomplex, ijsbaan, golfbaan
        sport_brt = brt_gdf[brt_gdf["typefunctioneelgebied"].isin([
            "sportterrein", "stadion", "zwembadcomplex", "ijsbaan", "golfbaan", "recreatieterrein"
        ])].copy()
        joined_brt = gpd.sjoin(sport_pts_buffered, sport_brt, how="left", predicate="intersects")
        
        # Match with BGT
        # Filters: plus_type is sportterrein, ijsbaan, maneges, recreatieterrein
        sport_bgt = bgt_gdf[bgt_gdf["plus_type"].isin([
            "sportterrein", "ijsbaan", "maneges", "recreatieterrein"
        ])].copy()
        joined_bgt = gpd.sjoin(sport_pts_buffered, sport_bgt, how="left", predicate="intersects")

        # Match with Zwemwater (Recreatie)
        joined_zwem = gpd.sjoin(sport_pts_buffered, zwemwater_gdf, how="left", predicate="intersects")

        # Add columns
        sport_df["brt_match"] = joined_brt.groupby(joined_brt.index)["typefunctioneelgebied"].first().notna()
        sport_df["brt_type"] = joined_brt.groupby(joined_brt.index)["typefunctioneelgebied"].first().fillna("")
        sport_df["brt_name"] = joined_brt.groupby(joined_brt.index)["naamnl"].first().fillna("")
        
        # Get BRT Year
        joined_brt["brt_date"] = joined_brt["bronactualiteit"].fillna(joined_brt["tijdstipregistratie"]).fillna("")
        joined_brt["brt_year"] = joined_brt["brt_date"].map(get_year_from_val)
        sport_df["brt_jaar"] = joined_brt.groupby(joined_brt.index)["brt_year"].first()
        
        sport_df["bgt_match"] = joined_bgt.groupby(joined_bgt.index)["plus_type"].first().notna()
        sport_df["bgt_type"] = joined_bgt.groupby(joined_bgt.index)["plus_type"].first().fillna("")

        # Get BGT Year
        joined_bgt["bgt_date"] = joined_bgt["tijdstip_registratie"].fillna(joined_bgt["creation_date"]).fillna("")
        joined_bgt["bgt_year"] = joined_bgt["bgt_date"].map(get_year_from_val)
        sport_df["bgt_jaar"] = joined_bgt.groupby(joined_bgt.index)["bgt_year"].first()

        sport_df["prov_recreatie_match"] = joined_zwem.groupby(joined_zwem.index)["OBJECTID"].first().notna()
        sport_df["prov_recreatie_name"] = joined_zwem.groupby(joined_zwem.index)["NAAM"].first().fillna("")
        sport_df["prov_natuur_match"] = False
        sport_df["prov_natuur_name"] = ""

        # Trust score
        def calc_sport_trust(row):
            # Municipal sources or multiple registry matches get Gold
            matches_count = sum([bool(row["brt_match"]), bool(row["bgt_match"]), bool(row["bag_gevalideerd"]), bool(row["prov_recreatie_match"])])
            is_municipal = (row.get("osm_type") == "municipal_wfs" or row.get("source") == "gemeente_swf")
            
            if is_municipal or matches_count >= 2:
                return "Goud"
            elif matches_count == 1:
                return "Zilver"
            else:
                return "Brons"

        sport_df["betrouwbaarheid"] = sport_df.apply(calc_sport_trust, axis=1)

        # Recency score
        recency_results = sport_df.apply(calc_recency, axis=1)
        sport_df["actualiteit_jaar"] = [r[0] for r in recency_results]
        sport_df["actualiteit_klasse"] = [r[1] for r in recency_results]

        sport_df.to_csv(sport_csv_path, index=False)
        print(f"  Sportvoorzieningen gevalideerd: {len(sport_df)} records.")
        print(sport_df["betrouwbaarheid"].value_counts())
    else:
        print("  Sport.csv bestaat niet.")

    # 3. Process Recreatief Groen dataset
    print("\n--- STAP 3: Valideren Recreatief Groen ---")
    groen_csv_path = PROCESSED_DIR / "recreatief_groen.csv"
    if groen_csv_path.exists():
        groen_df = pd.read_csv(groen_csv_path)
        groen_pts = gpd.GeoDataFrame(
            groen_df,
            geometry=gpd.points_from_xy(groen_df["groen_lon"], groen_df["groen_lat"]),
            crs="EPSG:4326"
        ).to_crs("EPSG:28992")

        # Buffers for spatial matches (50m)
        groen_pts_buffered = groen_pts.copy()
        groen_pts_buffered["geometry"] = groen_pts.geometry.buffer(50.0)

        # Match with BRT
        # Filters: park, natuurreservaat, volkstuin, begraafplaats, dierentuin, recreatieterrein
        groen_brt = brt_gdf[brt_gdf["typefunctioneelgebied"].isin([
            "park", "natuurreservaat", "volkstuin", "begraafplaats", "dierentuin", "recreatieterrein"
        ])].copy()
        joined_brt = gpd.sjoin(groen_pts_buffered, groen_brt, how="left", predicate="intersects")
        
        # Match with BGT
        # Filters: park, volkstuin, begraafplaats, dierentuin, natuurgebied, recreatieterrein, speelvoorziening
        groen_bgt = bgt_gdf[bgt_gdf["plus_type"].isin([
            "park", "volkstuin", "begraafplaats", "dierentuin", "natuurgebied", "recreatieterrein", "speelvoorziening"
        ])].copy()
        joined_bgt = gpd.sjoin(groen_pts_buffered, groen_bgt, how="left", predicate="intersects")

        # Match with Natura 2000 & NNN (Nature)
        joined_n2k = gpd.sjoin(groen_pts_buffered, n2k_gdf, how="left", predicate="intersects")
        joined_nnn = gpd.sjoin(groen_pts_buffered, nnn_gdf, how="left", predicate="intersects")

        # Add columns
        groen_df["brt_match"] = joined_brt.groupby(joined_brt.index)["typefunctioneelgebied"].first().notna()
        groen_df["brt_type"] = joined_brt.groupby(joined_brt.index)["typefunctioneelgebied"].first().fillna("")
        groen_df["brt_name"] = joined_brt.groupby(joined_brt.index)["naamnl"].first().fillna("")
        
        # Get BRT Year
        joined_brt["brt_date"] = joined_brt["bronactualiteit"].fillna(joined_brt["tijdstipregistratie"]).fillna("")
        joined_brt["brt_year"] = joined_brt["brt_date"].map(get_year_from_val)
        groen_df["brt_jaar"] = joined_brt.groupby(joined_brt.index)["brt_year"].first()
        
        groen_df["bgt_match"] = joined_bgt.groupby(joined_bgt.index)["plus_type"].first().notna()
        groen_df["bgt_type"] = joined_bgt.groupby(joined_bgt.index)["plus_type"].first().fillna("")

        # Get BGT Year
        joined_bgt["bgt_date"] = joined_bgt["tijdstip_registratie"].fillna(joined_bgt["creation_date"]).fillna("")
        joined_bgt["bgt_year"] = joined_bgt["bgt_date"].map(get_year_from_val)
        groen_df["bgt_jaar"] = joined_bgt.groupby(joined_bgt.index)["bgt_year"].first()

        groen_df["prov_recreatie_match"] = False
        groen_df["prov_recreatie_name"] = ""
        
        # Combined Nature match (N2K or NNN)
        n2k_match = joined_n2k.groupby(joined_n2k.index)["NAAM_N2K"].first()
        nnn_match = joined_nnn.groupby(joined_nnn.index)["OBJECTID"].first()
        
        groen_df["prov_natuur_match"] = n2k_match.notna() | nnn_match.notna()
        groen_df["prov_natuur_name"] = n2k_match.fillna("").astype(str) + nnn_match.map(lambda x: " (NNN)" if pd.notna(x) else "").fillna("")

        # Trust score
        def calc_groen_trust(row):
            matches_count = sum([bool(row["brt_match"]), bool(row["bgt_match"]), bool(row["bag_gevalideerd"]), bool(row["prov_natuur_match"])])
            
            if matches_count >= 2 or bool(row["prov_natuur_match"]):
                return "Goud"
            elif matches_count == 1:
                return "Zilver"
            else:
                return "Brons"

        groen_df["betrouwbaarheid"] = groen_df.apply(calc_groen_trust, axis=1)

        # Recency score
        recency_results = groen_df.apply(calc_recency, axis=1)
        groen_df["actualiteit_jaar"] = [r[0] for r in recency_results]
        groen_df["actualiteit_klasse"] = [r[1] for r in recency_results]

        groen_df.to_csv(groen_csv_path, index=False)
        print(f"  Recreatief Groen gevalideerd: {len(groen_df)} records.")
        print(groen_df["betrouwbaarheid"].value_counts())
    else:
        print("  Recreatief_groen.csv bestaat niet.")

    # Write summary
    summary_path = TEMP_DIR / "provincial_validation_summary.txt"
    with open(summary_path, "w", encoding="utf-8") as f:
        f.write("PROVINCIAAL-BREDE VALIDATIERAPPORTAGE FRYSLÂN\n")
        f.write("==================================================\n\n")
        if sport_csv_path.exists():
            f.write("🏃‍♂️ SPORTVOORZIENINGEN:\n")
            f.write(f"  Totaal: {len(sport_df)}\n")
            f.write(sport_df["betrouwbaarheid"].value_counts().to_string() + "\n\n")
        if groen_csv_path.exists():
            f.write("🌳 RECREATIEF GROEN:\n")
            f.write(f"  Totaal: {len(groen_df)}\n")
            f.write(groen_df["betrouwbaarheid"].value_counts().to_string() + "\n")
    print(f"\nRapportage opgeslagen: {summary_path}")
    print("==================================================")
    print("PROVINCIAAL-BREDE VALIDATIE VOLTOOID!")
    print("==================================================")

if __name__ == "__main__":
    main()
