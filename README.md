# Route origin–destination pairs with r5py

[Guía en español](README.es.md) · [Sample CSV](examples/helsinki.csv) · [Routing script](scripts/r5py_detailed_itin.py)

Start with a list of trips. Get a **travel time and distance for each routed pair** and a **GeoJSON layer of the selected routes** for QGIS. Each row specifies one trip. Two rows request two journeys, even if they share an origin.

![Helsinki from Central Station. Opera 7 min by car and 13 by transit. Sörnäinen 13 and 12 min respectively.](examples/helsinki.svg)

## Try two trips in Helsinki

The example starts at Helsinki Central Station and goes to the Opera and Sörnäinen. It uses [r5py sample data](https://github.com/r5py/r5py.sampledata.helsinki) for **22 February 2022 at 08:30**. Leave the date unchanged. You do not need Madrid files or an OSM clipping tool for this example.

### 1. Install once

Use a Linux terminal or Ubuntu under WSL2. Tested with Python 3.12 and Java 21. On Ubuntu 24.04, install any missing tools first.

```bash
sudo apt update
sudo apt install git python3 python3-venv openjdk-21-jdk
git clone https://github.com/jtudaortiz/template_r5py.git
cd template_r5py
bash setup.sh
```

### 2. Run from the repository folder

```bash
source .venv/bin/activate
python scripts/r5py_detailed_itin.py --demo --check
python scripts/r5py_detailed_itin.py --demo --car
head -n 3 outputs/demo/car/od_best_time_dist.csv
```

The check should report **2 rows, 2 unique OD pairs**. The first routing run downloads the R5 engine and sample files from GitHub and builds the network. Allow time for this step. Downloads may refresh on later runs.

### 3. Read the results

Look in `outputs/demo/car/`. The summary should contain a header and two rows, `od_0` and `od_1`.

| Open this file | What it tells you |
| --- | --- |
| `od_best_time_dist.csv` | Distance in metres and total time in minutes for each routed pair. |
| `zonas_r5py.csv` | Join on `par_id` to recover your original zone IDs. |
| `itinerarios_best.geojson` | Drag this into QGIS and colour by `transport_mode` to see the legs of each journey. |
| `itinerarios_best.csv` | Inspect each leg, including travel and waiting times, without geometry. |

For a public transport comparison, run the following command. Results go to `outputs/demo/` so you can keep both runs.

```bash
python scripts/r5py_detailed_itin.py --demo
head -n 3 outputs/demo/od_best_time_dist.csv
```

The chart shows a sample run. These are modelled times within a 30-minute departure window, excluding parking and any wait before the first leg.

## Bring your own data

1. **Prepare the pairs.** Copy [helsinki.csv](examples/helsinki.csv) to `zones/trips.csv`. Replace the rows with your own IDs and WGS84 coordinates. Keep the header, semicolons and decimal commas. Longitude comes first. Identical coordinate pairs keep only the first row, even if the IDs differ.
2. **Get a street network.** Install `osmium-tool` and save a [Geofabrik extract](https://download.geofabrik.de/) covering the full journeys under `osm/`. Choose a regional file where possible.
3. **Configure the [script](scripts/r5py_detailed_itin.py).** Set `CSV_PARES = RAIZ / "zones" / "trips.csv"` and point `OSM_ORIGEN` to your file. The default projected CRS is for central Spain. Elsewhere, set `CRS_PROYECTADO` to a suitable local metric CRS. The default buffer is 60 km.
4. **Choose a mode.** For car trips, keep `--car` in both commands below. For public transport, replace the entire `GTFS` list with your ZIP paths, for example `GTFS = [RAIZ / "gtfs" / "raw" / "city.zip"]`. Set `DEPARTURE` to a local service date and time covered by the feed and remove `--car` from both commands.

```bash
python scripts/r5py_detailed_itin.py --car --check
python scripts/r5py_detailed_itin.py --car
```

Car results go to `outputs/car/`. Public transport results go to `outputs/`. Without flags the script retains the Madrid configuration, which expects seven local GTFS files. Use the demo for a first run.

## Before a larger run

- **Scope.** The default run covers the first 1,000 unique pairs left after filtering, in blocks of 10. Set `OD_INICIO_CALC` (inclusive), `OD_FIN_CALC` (exclusive) and `BLOQUE_SIZE` near the routing loop. Start small.
- **Resume.** For the same inputs and settings, repeat the command. Completed GeoJSON blocks in `parciales/` are reused. The final export combines **all** blocks there, including previously completed ranges.
- **Change scenarios.** Archive the previous results including `parciales/` before changing data, row order, departure time, block size or routing settings. Move `osm/recorte.osm.pbf` aside if the area, source or buffer changes. Both modes share this clip. The demo recalculates its own blocks.
- **Interpretation.** The script picks the lowest sum of leg travel and wait times among returned options. It rounds each component to whole minutes before adding. Walking alone may win. Missing routes are not zero-minute trips.

## Troubleshooting

| Symptom | First check |
| --- | --- |
| Missing Madrid files | Add `--demo` or change the paths. `--check` checks local file presence and CSV structure, not network coverage or GTFS calendars. |
| Java or download error | Run `java -version` and check HTTPS access to GitHub through your network. See [r5py installation](https://r5py.readthedocs.io/latest/user-guide/installation/installation.html). |
| Fewer results than rows | Check duplicates, the 1,000-pair limit, and `pares_excluidos_fuera_bbox.csv` if created. Check service times and nearby streets for unmatched pairs. |
| Out of memory | Start with one local feed and a smaller extract. Reduce block size for routing, then restart in a fresh output folder. |

Street data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Helsinki public transport data from HSL via the r5py sample package.
