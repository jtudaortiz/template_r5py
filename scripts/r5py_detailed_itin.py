import argparse
import datetime
import re
import shutil
import subprocess
from pathlib import Path
import geopandas as gpd
import pandas as pd
from shapely.geometry import Point


# ---------------------------------------------------------------------------
# RUTAS [relativas a la ubicación del script ~/.../proyecto/scripts/script.py] Y PARAMS
# ---------------------------------------------------------------------------
RAIZ = Path(__file__).resolve().parent.parent  # ~/toolbox/projects/proyecto

CSV_PARES = RAIZ / "zones" / "zonas_combinados_car_leg.csv"

OSM_ORIGEN = RAIZ / "osm" / "spain-latest.osm.pbf"
OSM_RECORTADO = RAIZ / "osm" / "recorte.osm.pbf"

GTFS_CERCANIAS_MAD = RAIZ / "gtfs" / "raw" / "fomento_transit.zip"
GTFS_RENFE_MD_LD_AVE = RAIZ / "gtfs" / "raw" / "google_transit.zip"
GTFS_EMT_MAD = RAIZ / "gtfs" / "tratados" / "google_transit_M6_fixed.zip" # eliminado frecuencies
GTFS_METRO_MAD = RAIZ / "gtfs" / "tratados" / "google_transit_M4_fixed.zip" # cambio fecha; creación de stop_times con frecuencies
GTFS_BUS_URB_MAD = RAIZ / "gtfs" / "tratados" / "google_transit_M9_fixed.zip" # eliminado frecuencies, feed_info, fare_attributes y fare_rules
GTFS_METRO_LIG_MAD = RAIZ / "gtfs" / "tratados" / "google_transit_M10_fixed.zip" # eliminado frecuencies
GTFS_BUS_INTER_MAD = RAIZ / "gtfs" / "tratados" / "google_transit_M89_fixed.zip" # eliminado frecuencies y feed_info


GTFS = [
    GTFS_RENFE_MD_LD_AVE, GTFS_METRO_MAD, GTFS_CERCANIAS_MAD, GTFS_EMT_MAD,
    GTFS_BUS_URB_MAD, GTFS_METRO_LIG_MAD, GTFS_BUS_INTER_MAD,
]

# Params
BUFFER_METROS = 60000
CRS_PROYECTADO = "EPSG:25830"

DEPARTURE = datetime.datetime(2026, 8, 10, 8, 0)

CSV_SEP_OUT = ";"
CSV_DECIMAL_OUT = ","

# ---------------------------------------------------------------------------
# CARGA CENTROIDES (csv) - CREA origins Y destinations
# ---------------------------------------------------------------------------
# Archivo input con columnas "id_ori", "id_des", "lon_ori", "lat_ori", "lon_des", "lat_des"

parser = argparse.ArgumentParser(description="Route paired origins and destinations with r5py.")
parser.add_argument("--demo", action="store_true", help="Use the included Helsinki pairs and r5py sample data.")
parser.add_argument("--car", action="store_true", help="Use car routing without loading GTFS into the network.")
parser.add_argument("--check", action="store_true", help="Validate local inputs only. No routing or downloads.")
args, extra = parser.parse_known_args()
# Keep r5py JVM options, but catch mistyped workflow flags before writing files.
for flag in extra:
    if flag.startswith("-") and flag.split("=")[0] not in {
        "--max-memory", "--r5-classpath", "--temporary-directory", "--verbose"
    }:
        parser.error(f"Unknown option: {flag}")

OUT = RAIZ / "outputs"
if args.demo:
    CSV_PARES = RAIZ / "examples" / "helsinki.csv"
    DEPARTURE = datetime.datetime(2022, 2, 22, 8, 30)
    OUT = OUT / "demo"
if args.car:
    GTFS = []
    OUT = OUT / "car"

required = [CSV_PARES]
if not args.demo:
    required.extend(GTFS)
    if not OSM_RECORTADO.is_file():
        required.append(OSM_ORIGEN)
missing = [str(p) for p in required if not p.is_file()]
if missing:
    parser.error("Missing files / Faltan archivos:\n" + "\n".join(missing)
                 + "\nTry --demo or edit CSV_PARES, OSM_ORIGEN and GTFS.")
if not args.demo and not shutil.which("osmium"):
    parser.error("Install osmium-tool or use --demo.")

pares_df = pd.read_csv(CSV_PARES, sep=";", decimal=",", dtype={"id_ori": str, "id_des": str})
coords = ["lon_ori", "lat_ori", "lon_des", "lat_des"]
for col in ["id_ori", "id_des", *coords]:
    if col not in pares_df:
        parser.error(f"Missing column {col}. Use ; as the separator and see examples/helsinki.csv.")
    if pares_df.empty or pares_df[col].isna().any():
        parser.error(f"Empty input or missing value in {col}.")
for col in coords:
    limit = 90 if col.startswith("lat") else 180
    values = pd.to_numeric(pares_df[col], errors="coerce")
    if not values.between(-limit, limit).all():
        parser.error(f"Invalid coordinate in {col}. Use WGS84 and decimal commas.")
    pares_df[col] = values
if args.check:
    print(f"OK: {len(pares_df)} rows, {len(pares_df.drop_duplicates(coords))} unique OD pairs.")
    raise SystemExit(0)

import r5py

if args.demo:
    print("Helsinki: loading sample data / cargando datos de ejemplo...", flush=True)
    import r5py.sampledata.helsinki as helsinki
    OSM_RECORTADO = helsinki.osm_pbf
    GTFS = [] if args.car else [helsinki.gtfs]

OUT.mkdir(exist_ok=True, parents=True)
OUT_ZONAS_CSV = OUT / "zonas_r5py.csv"
OUT_ITIN_COMP_PARCIALES = OUT / "parciales"
OUT_ITINERARIOS_BEST_GEOJSON = OUT / "itinerarios_best.geojson"
OUT_ITINERARIOS_BEST_CSV = OUT / "itinerarios_best.csv"
OUT_OD_BEST_TIME_DIST = OUT / "od_best_time_dist.csv"

columnas_deduplicar = coords
pares_unicos = (
    pares_df
    .drop_duplicates(subset=columnas_deduplicar)
    .reset_index(drop=True)
    .copy()
)

# id único del par OD
pares_unicos["par_id"] = "od_" + pares_unicos.index.astype(str)

pares_unicos["origin_id"] = "o" + pares_unicos.index.astype(str)
pares_unicos["destination_id"] = "d" + pares_unicos.index.astype(str)

origins = gpd.GeoDataFrame(
    {"id": pares_unicos["origin_id"]},
    geometry=gpd.points_from_xy(pares_unicos["lon_ori"], pares_unicos["lat_ori"]),
    crs="EPSG:4326",
)
destinations = gpd.GeoDataFrame(
    {"id": pares_unicos["destination_id"]},
    geometry=gpd.points_from_xy(pares_unicos["lon_des"], pares_unicos["lat_des"]),
    crs="EPSG:4326",
)

print(f"Cargados {len(pares_unicos)} pares origen-destino.")
pares_unicos.to_csv(OUT_ZONAS_CSV, index=False, sep=CSV_SEP_OUT, decimal=CSV_DECIMAL_OUT)
print(f"Tabla de pares únicos guardada en: {OUT_ZONAS_CSV}")



# ---------------------------------------------------------------------------
# RECORTE OSM
# ---------------------------------------------------------------------------
if not args.demo:
    if not OSM_RECORTADO.exists():
        print("OSM recortado no encontrado, generando")

        todos_los_puntos = pd.concat(
            [origins[["geometry"]], destinations[["geometry"]]], ignore_index=True
        )
        todos_los_puntos = gpd.GeoDataFrame(todos_los_puntos, crs="EPSG:4326")

        puntos_metricos = todos_los_puntos.to_crs(CRS_PROYECTADO)
        puntos_con_buffer = puntos_metricos.buffer(BUFFER_METROS)
        minx, miny, maxx, maxy = puntos_con_buffer.total_bounds

        esquina_min = gpd.GeoSeries([Point(minx, miny)], crs=CRS_PROYECTADO).to_crs("EPSG:4326").iloc[0]
        esquina_max = gpd.GeoSeries([Point(maxx, maxy)], crs=CRS_PROYECTADO).to_crs("EPSG:4326").iloc[0]
        lon_min, lat_min = esquina_min.x, esquina_min.y
        lon_max, lat_max = esquina_max.x, esquina_max.y

        print(f"  Bounding box (buffer {BUFFER_METROS} m): "
              f"{lon_min:.5f},{lat_min:.5f},{lon_max:.5f},{lat_max:.5f}")

        OSM_RECORTADO.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [
                "osmium", "extract",
                "--strategy", "complete_ways",
                "-b", f"{lon_min},{lat_min},{lon_max},{lat_max}",
                str(OSM_ORIGEN),
                "-o", str(OSM_RECORTADO),
                "--overwrite",
            ],
            check=True,
        )
        print(f"  Extracto guardado en: {OSM_RECORTADO}")
    else:
        print(f"Extracto OSM recortado ya existe, reutilizando: {OSM_RECORTADO}")



    # ---------------------------------------------------------------------------
    # FILTRAR PARES CUYOS PUNTOS CAEN FUERA DEL EXTRACTO OSM RECORTADO
    # (no se reindexan par_id/origin_id/destination_id: se conservan tal cual
    # para no invalidar los bloques ya calculados)
    # ---------------------------------------------------------------------------

    def obtener_bbox_osm(ruta_pbf):
        """Lee el bounding box real de un archivo .osm.pbf usando osmium fileinfo."""
        resultado = subprocess.run(
            ["osmium", "fileinfo", "-e", str(ruta_pbf)],
            capture_output=True, text=True, check=True,
        )
        salida = resultado.stdout

        # osmium fileinfo -e imprime algo como:
        #   Bounding box: (-3.99931,40.19942,-3.35881,40.71025)
        match = re.search(
            r"Bounding box:\s*\(([-\d.]+),([-\d.]+),([-\d.]+),([-\d.]+)\)", salida
        )
        if not match:
            raise ValueError(f"No se pudo extraer el bounding box de la salida de osmium:\n{salida}")

        lon_min, lat_min, lon_max, lat_max = map(float, match.groups())
        return lon_min, lat_min, lon_max, lat_max


    lon_min_osm, lat_min_osm, lon_max_osm, lat_max_osm = obtener_bbox_osm(OSM_RECORTADO)
    print(f"Bounding box real del extracto OSM: "
          f"lon [{lon_min_osm:.5f}, {lon_max_osm:.5f}], lat [{lat_min_osm:.5f}, {lat_max_osm:.5f}]")

    # margen de seguridad interior: puntos muy pegados al borde del extracto pueden
    # quedarse sin vías de acceso cercanas, aunque estén técnicamente "dentro"
    MARGEN_SEGURIDAD_GRADOS = 0.001  # aprox. 100 m

    dentro_bbox = (
        (pares_unicos["lon_ori"] >= lon_min_osm + MARGEN_SEGURIDAD_GRADOS)
        & (pares_unicos["lon_ori"] <= lon_max_osm - MARGEN_SEGURIDAD_GRADOS)
        & (pares_unicos["lat_ori"] >= lat_min_osm + MARGEN_SEGURIDAD_GRADOS)
        & (pares_unicos["lat_ori"] <= lat_max_osm - MARGEN_SEGURIDAD_GRADOS)
        & (pares_unicos["lon_des"] >= lon_min_osm + MARGEN_SEGURIDAD_GRADOS)
        & (pares_unicos["lon_des"] <= lon_max_osm - MARGEN_SEGURIDAD_GRADOS)
        & (pares_unicos["lat_des"] >= lat_min_osm + MARGEN_SEGURIDAD_GRADOS)
        & (pares_unicos["lat_des"] <= lat_max_osm - MARGEN_SEGURIDAD_GRADOS)
    )

    pares_fuera_bbox = pares_unicos[~dentro_bbox]
    if not pares_fuera_bbox.empty:
        print(f"{len(pares_fuera_bbox)} pares excluidos por caer fuera del extracto OSM "
              f"(o demasiado cerca del borde):")
        print(pares_fuera_bbox[["par_id", "lon_ori", "lat_ori", "lon_des", "lat_des"]])

        OUT_PARES_EXCLUIDOS = OUT / "pares_excluidos_fuera_bbox.csv"
        pares_fuera_bbox.to_csv(
            OUT_PARES_EXCLUIDOS, index=False, sep=CSV_SEP_OUT, decimal=CSV_DECIMAL_OUT
        )
        print(f"Registro guardado en: {OUT_PARES_EXCLUIDOS}")
    else:
        print("Todos los pares caen dentro del extracto OSM recortado.")

    # filtrado SIN reindexar: se conservan par_id/origin_id/destination_id originales
    pares_unicos = pares_unicos[dentro_bbox].reset_index(drop=True)

    # origins/destinations deben regenerarse a partir del pares_unicos ya filtrado,
    # pero usando los mismos origin_id/destination_id que ya tenían asignados
    origins = gpd.GeoDataFrame(
        {"id": pares_unicos["origin_id"]},
        geometry=gpd.points_from_xy(pares_unicos["lon_ori"], pares_unicos["lat_ori"]),
        crs="EPSG:4326",
    )
    destinations = gpd.GeoDataFrame(
        {"id": pares_unicos["destination_id"]},
        geometry=gpd.points_from_xy(pares_unicos["lon_des"], pares_unicos["lat_des"]),
        crs="EPSG:4326",
    )

    print(f"Pares tras filtrado: {len(pares_unicos)}")

    # ---------------------------------------------------------------------------
if pares_unicos.empty:
    parser.error("All OD pairs are outside the extract. Check coordinates and osm/recorte.osm.pbf.")

# CONSTRUIR RED
# ---------------------------------------------------------------------------
print(f"Construyendo TransportNetwork - [{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]")
red = r5py.TransportNetwork(str(OSM_RECORTADO), [str(p) for p in GTFS])
print("Red construida.")

# ---------------------------------------------------------------------------
# ITINERARIOS DETALLADOS POR BLOQUES DE PARES OD
# ---------------------------------------------------------------------------
BLOQUE_SIZE = 10
OD_INICIO_CALC = 0
OD_FIN_CALC = 1000

OUT_ITIN_COMP_PARCIALES.mkdir(parents=True, exist_ok=True)

total_pares = len(pares_unicos)
OD_FIN_CALC = min(OD_FIN_CALC, total_pares)  # nunca te pases del total disponible

print(f"Total de pares: {total_pares}. Procesando pares {OD_INICIO_CALC} a {OD_FIN_CALC} en bloques de {BLOQUE_SIZE}.")

id_lookup = pares_unicos.set_index(["origin_id", "destination_id"])["par_id"]

bloques = []
inicio = OD_INICIO_CALC
while inicio < OD_FIN_CALC:
    fin = min(inicio + BLOQUE_SIZE, OD_FIN_CALC)

    archivo_parcial_geojson = OUT_ITIN_COMP_PARCIALES / f"itinerarios_{inicio}_{fin}.geojson"
    archivo_parcial_csv = OUT_ITIN_COMP_PARCIALES / f"itinerarios_{inicio}_{fin}.csv"

    bloques.append(archivo_parcial_geojson)
    if not args.demo and archivo_parcial_geojson.exists():
        print(f"Bloque {inicio}-{fin} ya existe, se omite.")
        inicio = fin
        continue

    print(f"Calculando bloque {inicio}-{fin} de {total_pares} "
          f"- [{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]")

    origins_bloque = origins.iloc[inicio:fin].reset_index(drop=True)
    destinations_bloque = destinations.iloc[inicio:fin].reset_index(drop=True)

    itinerarios_bloque = r5py.DetailedItineraries(
        transport_network=red,
        origins=origins_bloque,
        destinations=destinations_bloque,
        force_all_to_all=False,
        departure=DEPARTURE,
        transport_modes=([r5py.TransportMode.CAR] if args.car else
                         [r5py.TransportMode.WALK, r5py.TransportMode.TRANSIT]),
        **({} if args.car else dict(access_modes=[r5py.TransportMode.WALK],
                                    egress_modes=[r5py.TransportMode.WALK])),
        max_time=datetime.timedelta(hours=2),
        max_time_walking=datetime.timedelta(minutes=30),
        max_time_cycling=None,
        max_time_driving=datetime.timedelta(minutes=180),
        speed_walking=4.8,
        speed_cycling=15,
        max_public_transport_rides=4,
        departure_time_window=datetime.timedelta(minutes=30),
        snap_to_network=True,
    )

    if itinerarios_bloque.empty:
        parser.error(f"No routes for block {inicio}-{fin}. Check coordinates, modes and service date.")
    itinerarios_bloque["par_id"] = itinerarios_bloque.set_index(["from_id", "to_id"]).index.map(id_lookup)
    itinerarios_bloque["transport_mode"] = itinerarios_bloque["transport_mode"].astype(str)
    itinerarios_bloque["travel_time_min"] = itinerarios_bloque["travel_time"].apply(lambda t: round(t.total_seconds() / 60.0, 0))
    itinerarios_bloque["wait_time_min"] = itinerarios_bloque["wait_time"].apply(lambda t: round(t.total_seconds() / 60.0, 0) if pd.notna(t) else 0)
    itinerarios_bloque["total_time_leg_min"] = (itinerarios_bloque["travel_time_min"] + itinerarios_bloque["wait_time_min"])
    itinerarios_bloque["distance_m"] = itinerarios_bloque["distance"].round(0)
    itinerarios_bloque = itinerarios_bloque.drop(columns=["travel_time", "wait_time", "distance"])

    itinerarios_bloque.to_file(archivo_parcial_geojson, driver="GeoJSON")
    itinerarios_bloque.drop(columns=["geometry"]).to_csv(archivo_parcial_csv, index=False, sep=CSV_SEP_OUT, decimal=CSV_DECIMAL_OUT)

    print(f"Bloque {inicio}-{fin} guardado en: {archivo_parcial_geojson.name} / {archivo_parcial_csv.name}")

    inicio = fin

print(f"Bloques procesados - [{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]")

# ---------------------------------------------------------------------------
# UNIR TODOS LOS BLOQUES (GeoJSON) EN UN ÚNICO GEODATAFRAME DE ITINERARIOS
# ---------------------------------------------------------------------------
archivos_parciales_geojson = bloques if args.demo else sorted(OUT_ITIN_COMP_PARCIALES.glob("itinerarios_*.geojson"))
print(f"Uniendo {len(archivos_parciales_geojson)} archivos GeoJSON parciales...")

itinerarios = pd.concat(
    [gpd.read_file(archivo) for archivo in archivos_parciales_geojson],
    ignore_index=True,
)
itinerarios = gpd.GeoDataFrame(itinerarios, crs="EPSG:4326")

print(f"Total de filas de itinerarios combinadas: {len(itinerarios)}")
# ---------------------------------------------------------------------------
# SELECCIÓN MEJOR OPCIÓN (menor tiempo total)
# ---------------------------------------------------------------------------
tiempo_por_opcion = (
    itinerarios
    .groupby(["from_id", "to_id", "option"])["total_time_leg_min"]
    .sum()
    .reset_index()
    .rename(columns={"total_time_leg_min": "tiempo_total_opcion_min"})
)

mejor_opcion_id = (
    tiempo_por_opcion
    .loc[tiempo_por_opcion.groupby(["from_id", "to_id"])["tiempo_total_opcion_min"].idxmin()]
    [["from_id", "to_id", "option", "tiempo_total_opcion_min"]]
)
print("Mejor opción calculada.")

# Filtrar itinerarios a solo la mejor opción de cada par (todas sus patas)
mejor_opcion = itinerarios.merge(
    mejor_opcion_id[["from_id", "to_id", "option"]],
    on=["from_id", "to_id", "option"],
    how="inner",
).copy()

# --- Exportar CSV: solo la mejor opción, sin geometría ---
mejor_opcion.drop(columns=["geometry"]).to_csv(
    OUT_ITINERARIOS_BEST_CSV, index=False, sep=CSV_SEP_OUT, decimal=CSV_DECIMAL_OUT
)
print(f"Itinerarios (mejor opción, CSV) guardados en: {OUT_ITINERARIOS_BEST_CSV}")

# --- Exportar GeoJSON: solo la mejor opción, con geometría ---
mejor_opcion_geo = gpd.GeoDataFrame(mejor_opcion, crs="EPSG:4326")
mejor_opcion_geo.to_file(OUT_ITINERARIOS_BEST_GEOJSON, driver="GeoJSON")
print(f"Rutas (mejor opción, GeoJSON) guardadas en: {OUT_ITINERARIOS_BEST_GEOJSON} - "
      f"[{datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}]")

# ---------------------------------------------------------------------------
# ARCHIVO RESUMEN - 1 fila por par (menor tiempo total)
# ---------------------------------------------------------------------------
distancia_por_par = (
    mejor_opcion.groupby("par_id")["distance_m"].sum().reset_index()
    .rename(columns={"distance_m": "distancia_total_m"})
)

od_best_time_distance = mejor_opcion_id.merge(
    itinerarios[["from_id", "to_id", "par_id"]].drop_duplicates(),
    on=["from_id", "to_id"],
    how="left",
).merge(
    distancia_por_par, on="par_id", how="left"
)[["par_id", "distancia_total_m", "tiempo_total_opcion_min"]].rename(
    columns={"tiempo_total_opcion_min": "tiempo_total_min"}
)
od_best_time_distance["distancia_total_m"] = od_best_time_distance["distancia_total_m"].round(0)
od_best_time_distance["tiempo_total_min"] = od_best_time_distance["tiempo_total_min"].round(0)

od_best_time_distance.to_csv(
    OUT_OD_BEST_TIME_DIST, index=False, sep=CSV_SEP_OUT, decimal=CSV_DECIMAL_OUT
)
print(f"Resumen de distancias guardado en: {OUT_OD_BEST_TIME_DIST}")
print(od_best_time_distance.head())
