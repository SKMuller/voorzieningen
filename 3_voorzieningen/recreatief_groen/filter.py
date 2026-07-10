# %% Stap 1: imports
from pathlib import Path
import pandas as pd
import geopandas as gpd

# %% Stap 2: paden
BASE_DIR = Path(__file__).resolve().parents[2]
VOORZIENINGEN_DIR = BASE_DIR / "3_voorzieningen"
PROCESSED_DIR = VOORZIENINGEN_DIR / "processed"
INPUT_CSV = PROCESSED_DIR / "recreatief_groen.csv"
INPUT_GPKG = (
    BASE_DIR
    / "0_layers"
    / "processed"
    / "3_voorzieningen"
    / "recreatief_groen"
    / "recreatief_groen.gpkg"
)
OUTPUT_CSV = PROCESSED_DIR / "recreatief_groen_groot.csv"
OUTPUT_GPKG = (
    BASE_DIR
    / "0_layers"
    / "processed"
    / "3_voorzieningen"
    / "recreatief_groen"
    / "recreatief_groen_groot.gpkg"
)


# %% Stap 3: instellingen
# Uitsluiten van privé-eigendom en niet-toegankelijk groen
UITSLUITEN_NAAM_BEVAT = [
    "privé",
    "private",
    "achtertuin",
    "volkstuinvereniging", # volkstuinen zijn vaak afgesloten percelen voor individuele huurders
]

# %% Stap 4: filterfuncties
def normaliseer_tekst(waarde):
    if pd.isna(waarde):
        return ""
    return str(waarde).strip().lower()


def is_geschikt_groen(row):
    # Check access tags
    access = normaliseer_tekst(row.get("access"))
    if access in ["private", "no", "members_only"]:
        return False
        
    # Check private tag
    private = normaliseer_tekst(row.get("private"))
    if private in ["yes", "true"]:
        return False
        
    # Check garden type
    garden_type = normaliseer_tekst(row.get("garden:type")) or normaliseer_tekst(row.get("garden_type"))
    if garden_type in ["private", "residential"]:
        return False

    name = normaliseer_tekst(row.get("name"))
    for uitsluiten in UITSLUITEN_NAAM_BEVAT:
        if uitsluiten in name:
            return False

    # Check matches
    match_type = normaliseer_tekst(row.get("match_type"))
    
    # We sluiten private tuinen (gardens zonder naam of specifiek gemarkeerd als privé) uit
    # Als een tuin geen naam heeft en leisure=garden is, is het vaak een voortuin/achtertuin van een huis.
    # Openbare tuinen hebben in OSM vaak een naam of leisure=park tags.
    if match_type == "leisure_garden" and name == "":
        return False

    # Toegestane types
    geldige_types = {
        "leisure_park",
        "landuse_recreation_ground",
        "leisure_garden",
        "leisure_playground",
        "boundary_national_park",
        "leisure_nature_reserve"
    }

    if match_type in geldige_types:
        return True

    return False


def filter_recreatief_groen(df, csv_df=None):
    df = df.copy()
    
    # Merge validation columns if csv_df is provided
    if csv_df is not None and "groen_id" in df.columns and "groen_id" in csv_df.columns:
        geom = df.geometry
        df["groen_id"] = df["groen_id"].astype(str)
        csv_df_temp = csv_df.copy()
        csv_df_temp["groen_id"] = csv_df_temp["groen_id"].astype(str)
        cols_to_use = csv_df_temp.columns.difference(df.columns).tolist() + ["groen_id"]
        df = df.merge(csv_df_temp[cols_to_use], on="groen_id", how="left")
        df.geometry = geom

    df["is_openbaar"] = df.apply(
        is_geschikt_groen,
        axis=1,
    )

    if "bronnen" in df.columns:
        valid_registry = df["bronnen"].apply(
            lambda x: pd.notna(x) and len([s for s in str(x).split(",") if s.strip() and s.strip() != "osm"]) > 0
        )
    elif "betrouwbaarheid" in df.columns:
        valid_registry = df["bag_gevalideerd"].astype(bool) | df["betrouwbaarheid"].isin(["Goud", "Zilver"])
    else:
        valid_registry = df["bag_gevalideerd"].astype(bool)

    valid_mask = valid_registry & (
        (df["bag_match_type"] == "within") |
        ((df["bag_match_type"] == "nearest") & (df["bag_afstand_meter"] <= 50.0))
    )

    return df[
        df["is_openbaar"] & valid_mask
    ].copy()


# %% Stap 5: workflow uitvoeren
def main():
    groen = pd.read_csv(INPUT_CSV, dtype={"pand_id": "string"})

    print(f"Aantal recreatief groen features totaal: {len(groen)}")

    groot_groen = filter_recreatief_groen(groen)

    # Schrijf CSV
    groot_groen.to_csv(OUTPUT_CSV, index=False)

    # Schrijf GPKG
    groen_gpkg = gpd.read_file(INPUT_GPKG, layer="recreatief_groen")
    groot_groen_gpkg = filter_recreatief_groen(groen_gpkg, csv_df=groen)
    groot_groen_gpkg.to_file(
        OUTPUT_GPKG,
        layer="recreatief_groen_groot",
        driver="GPKG",
    )

    print("\nSelectie recreatief groen:")
    print(f"Aantal geselecteerd: {len(groot_groen)}")
    print(f"Percentage behouden: {len(groot_groen)/len(groen)*100:.1f}%")
    
    if "match_type" in groot_groen.columns:
        print("\nVerdeling per type:")
        print(groot_groen["match_type"].fillna("(leeg)").value_counts().to_string())

    print(f"\nOpgeslagen: {OUTPUT_CSV}")
    print(f"Opgeslagen: {OUTPUT_GPKG}")


if __name__ == "__main__":
    main()
