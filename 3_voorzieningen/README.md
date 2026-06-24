# Voorzieningen

Deze map bevat scripts voor het verwerken van voorzieningen.

Voorzieningen worden binnen het Daily Urban System-project gebruikt voor
bereikbaarheidsanalyses. De eerste uitgewerkte voorziening is de supermarkt.

Volgorde van het ophalen en verwerken van de supermarkten:

* het downloaden van OSM-supermarkten;
* validatie met BAG-panden;
* selectie van grote supermarkten;
* bereikbaarheidsanalyses vanaf woonpanden.

## Scripts

| Script                     | Functie                                               |
| -------------------------- | ----------------------------------------------------- |
| `supermarkt/download.py`   | Downloadt OSM-supermarkten via Overpass              |
| `supermarkt/supermarkt.py` | Valideert OSM-supermarkten met BAG-panden            |
| `supermarkt/filter.py`     | Selecteert grote supermarkten uit de gevalideerde set |

## Input

De ruwe supermarktbron staat in:

```text
3_voorzieningen/raw/supermarkt.geojson
```

Deze GeoJSON kan worden gemaakt met:

```bash
python3 3_voorzieningen/supermarkt/download.py
```

Voor de BAG-validatie is ook de BAG-pandlaag per jaar nodig:

```text
2_bag/bag_frl_xml/per_jaar/pnd_fryslan_2026.geojson
```

## Workflow

### 1. Supermarkten downloaden

Run:

```bash
python3 3_voorzieningen/supermarkt/download.py
```

Output:

```text
3_voorzieningen/raw/supermarkt.geojson
```

Het script gebruikt een Overpass-query voor actuele OSM-supermarkten in
Fryslân. De query staat in `supermarkt/download.py`.

### 2. Supermarkten valideren

Run:

```bash
python3 3_voorzieningen/supermarkt/supermarkt.py --jaar 2026
```

Zonder `--jaar` gebruikt het script de waarde van `JAAR` bovenin
`supermarkt/supermarkt.py`.

Input:

```text
3_voorzieningen/raw/supermarkt.geojson
2_bag/bag_frl_xml/per_jaar/pnd_fryslan_2026.geojson
```

Output:

```text
0_layers/processed/3_voorzieningen/supermarkt/supermarkten.gpkg
3_voorzieningen/processed/supermarkten.csv
```

Voor de BAG-koppeling worden panden met status `Pand in gebruik` en
`Verbouwing pand` meegenomen. Supermarkten in een tijdelijk als verbouwing
geregistreerd pand blijven daardoor gekoppeld aan het juiste BAG-object.

De BAG-pandlaag zelf wordt gemaakt in `2_bag/`. Voor `pnd_fryslan_2026.geojson`
wordt de peildatum 31 december 2026 gebruikt. Daardoor komen panden mee die in
de loop van 2026 in gebruik zijn genomen. Dit is nodig voor actuele OSM-
supermarkten waarvan het BAG-pand op 1 januari nog bijvoorbeeld `Bouw gestart`
of `Pand in gebruik (niet ingemeten)` was.

De validatie gebruikt geen adresfallback. Een supermarkt wordt alleen BAG-
gevalideerd als het OSM-punt geometrisch aan een BAG-pand gekoppeld kan worden.
Eerst wordt gekeken of het punt in een pand valt. Als dat niet lukt, wordt het
dichtstbijzijnde pand binnen 50 meter gebruikt.

### 3. Grote supermarkten selecteren

Run:

```bash
python3 3_voorzieningen/supermarkt/filter.py
```

Input:

```text
3_voorzieningen/processed/supermarkten.csv
0_layers/processed/3_voorzieningen/supermarkt/supermarkten.gpkg
```

Output:

```text
3_voorzieningen/processed/supermarkten_groot.csv
0_layers/processed/3_voorzieningen/supermarkt/supermarkten_groot.gpkg
```

## Inhoud van de output

### `supermarkten.gpkg`

Bevat de OSM-supermarkten met BAG-validatie.
De BAG-koppeling gebeurt geometrisch:

1. OSM-punt valt binnen een BAG-pand (`within`).
2. OSM-punt ligt binnen 50 meter van een BAG-pand (`nearest`).

`within` heeft voorrang. Alleen supermarkten zonder pandmatch krijgen de
bredere `nearest`-zoekactie. De afstand van 50 meter vangt OSM-punten op die
naast of op het parkeerterrein van de supermarkt zijn geplaatst, terwijl het
BAG-pand zelf iets verder ligt. De afstand kan bij het runnen worden aangepast
met `--max-afstand-meter`.

Belangrijke kolommen:

* `supermarkt_id`
* `supermarkt_lon`
* `supermarkt_lat`
* `pand_id`
* `bag_match_type`
* `bag_afstand_meter`
* `bag_gevalideerd`

Waarden in `bag_match_type`:

* `within`: OSM-punt ligt in het BAG-pand.
* `nearest`: OSM-punt ligt binnen de maximale afstand van het BAG-pand.
* `geen_match`: geen betrouwbare BAG-koppeling.

### `supermarkten_groot.gpkg`

Bevat alleen de supermarkten die meetellen in de bereikbaarheidsanalyse.
Een voorziening moet daarvoor `shop = supermarket` hebben, BAG-gevalideerd zijn
en passen bij een keten uit de selectielijst.

De selectie staat in `supermarkt/filter.py` in:

```text
GROTE_SUPERMARKT_KETENS
```

Pas deze lijst aan als een keten wel of niet moet meetellen.

## Gebruik in vervolgprocessen

De output wordt gebruikt door:
* multimodale bereikbaarheidsanalyse;
* kaartlagen voor bereikbaarheid per buurt.

De belangrijkste vervolglaag is:

```text
0_layers/processed/3_voorzieningen/supermarkt/supermarkten_groot.gpkg
```

## Structuur

```text
3_voorzieningen/
├── supermarkt/
│   ├── download.py
│   ├── supermarkt.py
│   └── filter.py
├── raw/
│   └── supermarkt.geojson
└── processed/
    ├── supermarkten.csv
    └── supermarkten_groot.csv
```

## Bronnen

* [Overpass Turbo](https://overpass-turbo.eu/)
* [OpenStreetMap tag: shop=supermarket](https://wiki.openstreetmap.org/wiki/Tag:shop%3Dsupermarket)
