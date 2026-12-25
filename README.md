# Plantilla de proyecto: matrices de tiempo/distancia con r5py

**Español** · [English](README.en.md)

Plantilla base para calcular itinerarios detallados (transporte público y/o coche)
entre pares origen-destino, usando [r5py](https://r5py.readthedocs.io/) sobre un
extracto de OpenStreetMap y (opcionalmente) uno o varios feeds GTFS.

---

## Requisitos previos (a nivel de sistema, fuera del entorno virtual)

Estos requisitos se instalan una vez por máquina/distro WSL, no por proyecto:

- **WSL2 con Ubuntu** (o Linux nativo).
- **JDK 21 o superior** (r5py depende de Java):
  ```bash
  sudo apt install openjdk-21-jdk -y
  java -version
  ```
- **osmium-tool** (para recortar extractos OSM):
  ```bash
  sudo apt install osmium-tool -y
  osmium --version
  ```

---

## Puesta en marcha

```bash
./setup.sh
source .venv/bin/activate
```

Esto crea el entorno virtual `.venv/` e instala las dependencias de `requirements.txt`.

---

## Estructura de carpetas

```
.
├── aux_files/        # archivos auxiliares varios (encuestas, tablas de apoyo, etc.)
├── gtfs/
│   ├── raw/           # GTFS originales, sin modificar, tal como se descargan
│   └── tratados/      # GTFS corregidos (frecuencias expandidas, tablas vacías eliminadas, etc.)
├── osm/               # extractos de OpenStreetMap (.osm.pbf)
├── outputs/           # resultados generados por los scripts (no se versionan en git)
│   └── parciales/     # resultados por bloques de DetailedItineraries (checkpoints)
├── scripts/           # scripts de procesamiento
├── zones/             # CSV de pares origen-destino a calcular
├── requirements.txt
├── setup.sh
├── README.md          # Español
└── README.en.md       # Inglés
```

Las carpetas `gtfs/`, `osm/`, `outputs/` y `zones/` están vacías en la plantilla
(solo contienen un `.gitkeep`) — cada proyecto nuevo coloca ahí sus propios datos,
que no se versionan en git por su tamaño.

---

## Archivos que hay que colocar antes de ejecutar el script

### 1. Extracto de OpenStreetMap — `osm/`

El script recorta automáticamente un extracto grande a partir del bounding box de
las zonas de estudio, pero necesita partir de un extracto base ya descargado.
Por defecto se usa el extracto de España completo de Geofabrik:

```bash
cd osm/
wget https://download.geofabrik.de/europe/spain-latest.osm.pbf
cd ..
```

Si el área de estudio es de otro país o región, sustituir la URL por el extracto
correspondiente del [índice de Geofabrik](https://download.geofabrik.de/), o usar
directamente un extracto regional más pequeño si ya existe uno publicado (reduce
el tiempo de recorte y de construcción de la red).

El script genera automáticamente `osm/recorte.osm.pbf` a partir de este archivo
base y del buffer configurado — no hace falta recortarlo a mano.

### 2. Feeds GTFS — `gtfs/raw/` y `gtfs/tratados/`

Colocar los `.zip` de GTFS que se quieran incluir en `gtfs/raw/`. Si algún feed
necesita corrección previa (por ejemplo, expansión de `frequencies.txt` a horarios
explícitos, o eliminación de tablas vacías que impiden que r5py cargue el feed),
el resultado corregido se guarda en `gtfs/tratados/`.

Si el análisis es **solo en coche**, no es necesario ningún GTFS: la
`TransportNetwork` puede construirse únicamente con el extracto OSM.

### 3. CSV de pares origen-destino — `zones/`

Archivo CSV con, como mínimo, las columnas:

| Columna | Descripción |
|---|---|
| `id_ori` | identificador de la zona de origen |
| `id_des` | identificador de la zona de destino |
| `lon_ori`, `lat_ori` | coordenadas del origen (WGS84, `EPSG:4326`) |
| `lon_des`, `lat_des` | coordenadas del destino (WGS84, `EPSG:4326`) |

Formato esperado por el script: separador `;` y coma como separador decimal
(configuración regional española), por ejemplo:

```
id_ori;id_des;lon_ori;lat_ori;lon_des;lat_des
28019;28006;-3,724355;40,392889;-3,680893;40,434599
```

El script deduplica automáticamente pares con coordenadas idénticas antes de
calcular, para no repetir cómputo si varias filas comparten el mismo trayecto físico.

---

## Configuración del script (`scripts/r5py_detailed_itin.py`)

Antes de ejecutar, revisar y ajustar las variables de la cabecera del script:

| Variable | Qué controla |
|---|---|
| `CSV_PARES` | nombre del CSV de zonas a usar, dentro de `zones/` |
| `OSM_ORIGEN` | extracto OSM base descargado (ver punto 1) |
| `GTFS_*` | rutas a los feeds GTFS a incluir en la red (añadir/quitar según el proyecto) |
| `BUFFER_METROS` | margen alrededor de las zonas para el recorte OSM |
| `DEPARTURE` | fecha y hora de salida para el cálculo (debe estar cubierta por el calendario de los GTFS usados) |
| `BLOQUE_SIZE` | nº de pares OD procesados por bloque (ajustar según memoria disponible) |
| `OD_INICIO_CALC` / `OD_FIN_CALC` | rango de pares a procesar en esta ejecución (permite reanudar o trocear el cálculo) |
| `transport_modes` en `DetailedItineraries` | modos a considerar: `WALK`+`TRANSIT` para transporte público, `CAR` para coche |

**Nota sobre modos:** los parámetros `access_modes`, `egress_modes`,
`max_time_walking`, `speed_walking`, `speed_cycling`, `max_public_transport_rides`
y `departure_time_window` solo aplican a itinerarios de transporte público.
Para un análisis solo en coche, se pueden omitir y usar en su lugar
`max_time_driving`.

---

## Ejecución

```bash
source .venv/bin/activate
python scripts/r5py_detailed_itin.py
```

Añade `--car` al comando de Python para calcular en coche sin GTFS. Los resultados se guardan en `outputs/car/`. Añade `--check` para validar los archivos locales sin calcular rutas.

El script:
1. Carga y deduplica los pares OD (`zones/*.csv`).
2. Genera (o reutiliza) el extracto OSM recortado (`osm/recorte.osm.pbf`).
3. Filtra los pares cuyas coordenadas caen fuera del extracto recortado
   (se registran en `outputs/pares_excluidos_fuera_bbox.csv`).
4. Construye la red de transporte (OSM + GTFS).
5. Calcula los itinerarios detallados **por bloques**, guardando checkpoints en
   `outputs/parciales/` — permite reanudar sin recalcular bloques ya hechos si el
   proceso se interrumpe.
6. Une todos los bloques y selecciona la opción de menor tiempo total por par.
7. Exporta:
   - `outputs/itinerarios_best.csv` / `.geojson` — todas las patas de la mejor opción por par.
   - `outputs/od_best_time_dist.csv` — resumen (1 fila por par: tiempo y distancia totales).

---

## Notas de rendimiento

- Combinar varios GTFS de ámbito amplio (por ejemplo, feeds nacionales de media/larga
  distancia) puede disparar el tamaño de la red y provocar agotamiento de memoria.
  Comprobar `red.transit_layer.routes` y `red.transit_layer.trip_patterns` tras
  construir la red para detectar crecimientos anómalos al añadir un feed nuevo.
- Si un bloque concreto se queda colgado sin avanzar, suele deberse a un par OD
  puntual con una explosión combinatoria de itinerarios alternativos (zonas con
  transporte muy denso) o a coordenadas problemáticas. Aislar el bloque reduciendo
  `BLOQUE_SIZE` para ese rango ayuda a identificar el par exacto.
- Vigilar uso de memoria y swap (`free -h`, `htop`) durante ejecuciones largas.