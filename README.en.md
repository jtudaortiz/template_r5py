# Project template for travel time and distance matrices with r5py

[Español](README.md) · **English**

Calculate detailed public transport or car itineraries for a list of origin–destination (OD) pairs using [r5py](https://r5py.readthedocs.io/), an OpenStreetMap extract and, for public transport, one or more GTFS feeds.

---

## System requirements (outside the virtual environment)

Install these once per machine or WSL distribution.

- **WSL2 with Ubuntu** or native Linux.
- **JDK 21 or later**. r5py requires Java.
  ```bash
  sudo apt install openjdk-21-jdk -y
  java -version
  ```
- **osmium-tool** for clipping OSM extracts.
  ```bash
  sudo apt install osmium-tool -y
  osmium --version
  ```

---

## Getting started

Run these commands from the project root.

```bash
./setup.sh
source .venv/bin/activate
```

This creates the `.venv/` virtual environment and installs the dependencies listed in `requirements.txt`.

---

## Folder structure

```
.
├── aux_files/         # Supporting files such as surveys and lookup tables
├── gtfs/
│   ├── raw/           # Original GTFS feeds as downloaded
│   └── tratados/      # Corrected feeds with expanded frequencies or empty tables removed
├── osm/               # OpenStreetMap extracts (.osm.pbf)
├── outputs/           # Generated results, excluded from Git
│   └── parciales/     # DetailedItineraries checkpoints, one per batch
├── scripts/           # Processing scripts
├── zones/             # CSV files with the OD pairs to route
├── requirements.txt
├── setup.sh
├── README.md          # Spanish
└── README.en.md       # English
```

The template leaves `gtfs/`, `osm/`, `outputs/` and `zones/` empty except for placeholder files. Add your own data locally. Large input files and generated results stay out of Git.

---

## Files to prepare before running the script

### 1. OpenStreetMap extract — `osm/`

The script clips the network to a bounding box around your study points. First download a source extract. The default configuration uses the Geofabrik extract for Spain.

```bash
cd osm/
wget https://download.geofabrik.de/europe/spain-latest.osm.pbf
cd ..
```

For a different study area, choose an extract from the [Geofabrik download index](https://download.geofabrik.de/). A smaller regional extract can shorten clipping and network build times. Make sure it covers the full routes.

The script applies the configured buffer and creates `osm/recorte.osm.pbf` automatically. If this file already exists, the script reuses it.

### 2. GTFS feeds — `gtfs/raw/` and `gtfs/tratados/`

Place the original GTFS ZIP files in `gtfs/raw/`. If you need to expand `frequencies.txt` into explicit timetables or remove empty tables that prevent r5py from loading a feed, save the corrected ZIP files in `gtfs/tratados/`.

For **car-only routing**, use `--car`. The script builds the network from OSM alone.

### 3. CSV of origin–destination pairs — `zones/`

Include at least these columns.

| Column | Description |
|---|---|
| `id_ori` | Origin zone identifier |
| `id_des` | Destination zone identifier |
| `lon_ori`, `lat_ori` | Origin longitude and latitude (WGS84, `EPSG:4326`) |
| `lon_des`, `lat_des` | Destination longitude and latitude (WGS84, `EPSG:4326`) |

Use **semicolons between fields and commas for decimals**, as in this example.

```
id_ori;id_des;lon_ori;lat_ori;lon_des;lat_des
28019;28006;-3,724355;40,392889;-3,680893;40,434599
```

When multiple rows share the same four coordinates, the script keeps the first row and routes that journey once.

---

## Script configuration (`scripts/r5py_detailed_itin.py`)

Review the following settings before running the script.

| Setting | What it controls |
|---|---|
| `CSV_PARES` | Input CSV in `zones/` |
| `OSM_ORIGEN` | Source OSM extract downloaded in step 1 |
| `GTFS_*` and `GTFS` | Feed paths and the list of feeds to include in the network |
| `BUFFER_METROS` | Buffer in metres around the study points when clipping OSM |
| `DEPARTURE` | Local departure date and time. Choose a date covered by the GTFS service calendars. |
| `BLOQUE_SIZE` | OD pairs per batch. Adjust to fit available memory. |
| `OD_INICIO_CALC` / `OD_FIN_CALC` | First pair to process and end of range (exclusive). Use these to split or resume a run. |
| `transport_modes` in `DetailedItineraries` | `WALK` and `TRANSIT` by default, or `CAR` with `--car` |

For public transport, review `access_modes`, `egress_modes`, `max_time_walking`, `speed_walking`, `speed_cycling`, `max_public_transport_rides` and `departure_time_window`. For car trips, review `max_time_driving`.

---

## Running the script

From the project root, run the following for public transport.

```bash
source .venv/bin/activate
python scripts/r5py_detailed_itin.py
```

Append `--car` for car trips. Append `--check` to validate local inputs without calculating routes.

The script follows these steps.

1. Load the selected OD file from `zones/` and remove duplicate coordinate pairs.
2. Create or reuse `osm/recorte.osm.pbf`.
3. Exclude pairs outside or too close to the edge of the clipped network. If any are excluded, write them to `pares_excluidos_fuera_bbox.csv`.
4. Build the transport network from OSM and, for public transport, GTFS.
5. Calculate detailed itineraries in batches and save checkpoints in `parciales/`. Repeat the command with the same inputs and settings to resume an interrupted run.
6. Merge the saved batches and select the option with the shortest total time for each routed pair.
7. Save the results in `outputs/` for public transport or `outputs/car/` for car trips.
   - `itinerarios_best.csv` and `itinerarios_best.geojson` contain all legs of the selected itinerary.
   - `od_best_time_dist.csv` contains total time in minutes and distance in metres for each routed pair.

---

## Performance notes

- Large GTFS feeds, especially nationwide rail timetables, can exhaust available memory. Inspect `red.transit_layer.routes` and `red.transit_layer.trip_patterns` after building the network to spot unexpected growth when adding a feed.
- If a batch stalls, a single pair may have too many alternatives in a dense network or incorrect coordinates. Reduce `BLOQUE_SIZE` for the affected range to isolate the pair. Keep previous checkpoints separate when changing batch sizes.
- Monitor memory and swap usage with `free -h` or `htop` during long runs.
