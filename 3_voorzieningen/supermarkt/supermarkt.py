"""
Valideer OSM-supermarkten met BAG-panden.

Input:
- 3_voorzieningen/raw/supermarkt.geojson
- 2_bag/bag_frl_xml/per_jaar/pnd_fryslan_<jaar>.geojson

Output:
- 0_layers/processed/3_voorzieningen/supermarkt/supermarkten.gpkg
- 3_voorzieningen/processed/supermarkten.csv
"""

# %% Stap 1: imports en instellingen
from pathlib import Path
import argparse

import geopandas as gpd
import pandas as pd


BASE_DIR = Path(__file__).resolve().parents[2]
CRS_RD = "EPSG:28992"
CRS_WGS84 = "EPSG:4326"
JAAR = 2026
MAX_AFSTAND_METER = 50.0
GELDIGE_PAND_STATUSSEN = {
    "Pand in gebruik",
    "Verbouwing pand",
}


# %% Stap 2: supermarkten en BAG-panden lezen
def lees_supermarkten():
    input_pad = BASE_DIR / "3_voorzieningen" / "raw" / "supermarkt.geojson"

    if not input_pad.exists():
        raise FileNotFoundError(f"Supermarktbestand niet gevonden: {input_pad}")

    print(f"Lees supermarkten: {input_pad}")
    supermarkten = gpd.read_file(input_pad)

    if supermarkten.crs is None:
        supermarkten = supermarkten.set_crs(CRS_WGS84)

    supermarkten = supermarkten.to_crs(CRS_RD)
    supermarkten = supermarkten[supermarkten.geometry.notna()].copy()
    supermarkten = supermarkten[~supermarkten.geometry.is_empty].copy()

    supermarkten["supermarkt_id"] = range(1, len(supermarkten) + 1)
    supermarkten["supermarkt_lon"] = supermarkten.to_crs(CRS_WGS84).geometry.x.round(8)
    supermarkten["supermarkt_lat"] = supermarkten.to_crs(CRS_WGS84).geometry.y.round(8)

    return supermarkten


def lees_panden(jaar):
    input_pad = (
        BASE_DIR
        / "2_bag"
        / "bag_frl_xml"
        / "per_jaar"
        / f"pnd_fryslan_{jaar}.geojson"
    )

    if not input_pad.exists():
        raise FileNotFoundError(f"BAG-pandbestand niet gevonden: {input_pad}")

    print(f"Lees BAG-panden: {input_pad}")
    panden = gpd.read_file(input_pad)

    if panden.crs is None:
        panden = panden.set_crs(CRS_WGS84)

    panden = panden.to_crs(CRS_RD)
    panden = panden[panden.geometry.notna()].copy()
    panden = panden[~panden.geometry.is_empty].copy()

    if "pand_status" in panden.columns:
        panden = panden[panden["pand_status"].isin(GELDIGE_PAND_STATUSSEN)].copy()

    kolommen = [
        "pand_id",
        "bouwjaar",
        "pand_status",
        "pand_begin_geldigheid",
        "geometry",
    ]
    kolommen = [kolom for kolom in kolommen if kolom in panden.columns]

    return panden[kolommen].copy()


# %% Stap 3: supermarkten aan BAG-panden koppelen
def koppel_binnen_pand(supermarkten, panden):
    print("Koppel supermarkten die binnen een BAG-pand vallen")

    gekoppeld = gpd.sjoin(
        supermarkten,
        panden,
        how="left",
        predicate="within",
    )
    gekoppeld = gekoppeld.drop(columns=["index_right"], errors="ignore")
    gekoppeld["bag_match_type"] = pd.NA
    gekoppeld.loc[gekoppeld["pand_id"].notna(), "bag_match_type"] = "within"
    gekoppeld["bag_afstand_meter"] = 0.0

    return gekoppeld


def koppel_nearest(supermarkten_gekoppeld, panden, max_afstand_meter):
    zonder_match = supermarkten_gekoppeld[
        supermarkten_gekoppeld["pand_id"].isna()
    ].copy()

    if zonder_match.empty:
        return supermarkten_gekoppeld

    print(f"Koppel overige supermarkten aan nearest BAG-pand binnen {max_afstand_meter} m")

    pand_attributen = panden.drop(columns="geometry").copy()
    nearest = gpd.sjoin_nearest(
        zonder_match.drop(
            columns=[
                kolom
                for kolom in pand_attributen.columns
                if kolom in zonder_match.columns
            ],
            errors="ignore",
        ),
        panden,
        how="left",
        max_distance=max_afstand_meter,
        distance_col="bag_afstand_meter",
    )
    nearest = nearest.drop(columns=["index_right"], errors="ignore")
    nearest.loc[nearest["pand_id"].notna(), "bag_match_type"] = "nearest"
    nearest.loc[nearest["pand_id"].isna(), "bag_match_type"] = "geen_match"

    met_match = supermarkten_gekoppeld[
        supermarkten_gekoppeld["pand_id"].notna()
    ].copy()

    kolommen = supermarkten_gekoppeld.columns.union(nearest.columns)
    resultaat = pd.concat(
        [
            met_match.reindex(columns=kolommen),
            nearest.reindex(columns=kolommen),
        ],
        ignore_index=True,
    )
    resultaat = gpd.GeoDataFrame(resultaat, geometry="geometry", crs=CRS_RD)

    return resultaat


# %% Stap 4: validatiestatus toevoegen
def voeg_status_toe(supermarkten):
    supermarkten["bag_gevalideerd"] = supermarkten["pand_id"].notna()
    supermarkten["bag_afstand_meter"] = pd.to_numeric(
        supermarkten["bag_afstand_meter"],
        errors="coerce",
    ).round(2)

    return supermarkten


# %% Stap 5: output schrijven
def schrijf_output(supermarkten):
    output_layers = (
        BASE_DIR
        / "0_layers"
        / "processed"
        / "3_voorzieningen"
        / "supermarkt"
    )
    output_csv = BASE_DIR / "3_voorzieningen" / "processed"
    output_layers.mkdir(parents=True, exist_ok=True)
    output_csv.mkdir(parents=True, exist_ok=True)

    gpkg_pad = output_layers / "supermarkten.gpkg"
    csv_pad = output_csv / "supermarkten.csv"

    supermarkten_wgs84 = supermarkten.to_crs(CRS_WGS84)
    supermarkten_wgs84.to_file(
        gpkg_pad,
        layer="supermarkten",
        driver="GPKG",
    )
    supermarkten_wgs84.drop(columns="geometry").to_csv(csv_pad, index=False)

    print(f"Opgeslagen: {gpkg_pad}")
    print(f"Opgeslagen: {csv_pad}")


# %% Stap 6: workflow uitvoeren
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jaar", type=int, default=JAAR)
    parser.add_argument("--max-afstand-meter", type=float, default=MAX_AFSTAND_METER)
    args = parser.parse_args()

    supermarkten = lees_supermarkten()
    panden = lees_panden(args.jaar)

    gekoppeld = koppel_binnen_pand(supermarkten, panden)
    gekoppeld = koppel_nearest(gekoppeld, panden, args.max_afstand_meter)
    gekoppeld = voeg_status_toe(gekoppeld)

    print(f"Supermarkten totaal: {len(gekoppeld)}")
    print(f"BAG-gevalideerd: {int(gekoppeld['bag_gevalideerd'].sum())}")
    print(f"Geen BAG-match: {int((~gekoppeld['bag_gevalideerd']).sum())}")
    print(gekoppeld["bag_match_type"].value_counts(dropna=False).to_string())

    schrijf_output(gekoppeld)


if __name__ == "__main__":
    main()
