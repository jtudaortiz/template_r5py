# Calcula itinerarios entre pares origen-destino con r5py

[English](README.md) · [CSV de ejemplo](examples/helsinki.csv) · [Script](scripts/r5py_detailed_itin.py)

Cada fila del CSV pide un trayecto. Si indicas A → B y A → C, obtendrás esos dos recorridos. Puedes consultar el tiempo y la distancia en Excel o abrir los tramos en QGIS.

![Desde Helsinki Central. Ópera 7 min en coche y 13 en transporte público. Sörnäinen 13 y 12 min respectivamente.](examples/helsinki.svg)

## Primera prueba con dos viajes en Helsinki

El ejemplo va de la estación central a la Ópera y a Sörnäinen. Usa [datos de ejemplo de r5py](https://github.com/r5py/r5py.sampledata.helsinki) del 22 de febrero de 2022 a las 08:30. Conserva esa fecha para que coincida con los horarios. No necesitas descargar archivos de Madrid ni instalar Osmium para la prueba.

### 1. Instala el entorno una vez

Abre una terminal de Linux o de Ubuntu en WSL2. Probado con Python 3.12 y Java 21. En Ubuntu 24.04 puedes instalar los requisitos con las dos primeras líneas.

```bash
sudo apt update
sudo apt install git python3 python3-venv openjdk-21-jdk
git clone https://github.com/jtudaortiz/template_r5py.git
cd template_r5py
bash setup.sh
```

### 2. Prueba primero en coche

Ejecuta estos comandos desde la carpeta del repositorio. Repite la primera línea cada vez que abras una terminal.

```bash
source .venv/bin/activate
python scripts/r5py_detailed_itin.py --demo --check
python scripts/r5py_detailed_itin.py --demo --car
head -n 3 outputs/demo/car/od_best_time_dist.csv
```

La comprobación debe indicar **2 filas y 2 pares únicos**. El primer cálculo descarga el motor R5 y los datos de ejemplo desde GitHub. Puede tardar unos minutos. El paquete puede actualizar la caché en ejecuciones posteriores.

| Par | Destino | Distancia en coche | Tiempo en coche |
| --- | --- | ---: | ---: |
| od_0 | Ópera | 1.662 m | 7 min |
| od_1 | Sörnäinen | 4.293 m | 13 min |

Son resultados de referencia de esta prueba, no tiempos observados en la calle.

### 3. Compara con transporte público

```bash
python scripts/r5py_detailed_itin.py --demo
head -n 3 outputs/demo/od_best_time_dist.csv
```

El gráfico muestra tiempos modelizados en una ventana de salida de 30 minutos, sin aparcamiento ni espera previa al primer tramo.

Consulta los resultados en `outputs/demo/` y los de coche en `outputs/demo/car/`. Los CSV usan punto y coma y coma decimal.

| Archivo | Cómo usarlo |
| --- | --- |
| `od_best_time_dist.csv` | Consulta metros y minutos por par con ruta. |
| `zonas_r5py.csv` | Cruza por `par_id` para recuperar los identificadores de origen y destino. |
| `itinerarios_best.geojson` | Arrástralo a QGIS y aplica simbología categorizada por `transport_mode`. |
| `itinerarios_best.csv` | Revisa cada tramo, su tiempo de viaje y su espera. |

El script suma viaje y espera de cada alternativa, redondeando cada componente a minutos antes de sumar. Conserva la opción de menor tiempo entre las devueltas por R5. En distancias cortas puede ganar ir a pie. Un par sin ruta no equivale a un viaje de cero minutos.

## Usa tus propios datos

1. **Pares OD.** Copia [el ejemplo](examples/helsinki.csv) en `zones/trips.csv`. Sustituye sus filas, conserva la cabecera y escribe primero la longitud y después la latitud en WGS84. Usa punto y coma entre campos y coma decimal. Si se repiten las cuatro coordenadas, solo se conserva la primera fila, aunque cambien los identificadores.
2. **Red viaria.** Instala `sudo apt install osmium-tool`. Descarga un [extracto de Geofabrik](https://download.geofabrik.de/) que cubra los trayectos completos y guárdalo en `osm/`. Elige un extracto regional cuando sea suficiente.
3. **Rutas.** En la cabecera del [script](scripts/r5py_detailed_itin.py), indica `CSV_PARES = RAIZ / "zones" / "trips.csv"` y ajusta `OSM_ORIGEN` al nombre del extracto. Para Madrid puedes mantener `EPSG:25830`. Fuera de su ámbito, adapta `CRS_PROYECTADO` a un sistema métrico local. El margen inicial del recorte es de 60 km.
4. **Modo.** Para coche ejecuta las dos líneas siguientes. Para transporte público sustituye la lista completa de `GTFS` por tus archivos, por ejemplo `GTFS = [RAIZ / "gtfs" / "raw" / "ciudad.zip"]`. Ajusta `DEPARTURE` al día y hora local con servicio y quita `--car` de ambas líneas.

```bash
python scripts/r5py_detailed_itin.py --car --check
python scripts/r5py_detailed_itin.py --car
```

Las salidas van a `outputs/car/` para coche y a `outputs/` para transporte público. Sin argumentos se conserva la configuración de Madrid con siete GTFS. Puedes guardar originales en `gtfs/raw/` y versiones corregidas en `gtfs/tratados/`. El script no corrige los GTFS automáticamente.

## Procesa más pares o reanuda un cálculo

- **Límite inicial.** Se calculan los primeros 1.000 pares únicos tras el filtrado, en bloques de 10. Ajusta `OD_INICIO_CALC` (incluido), `OD_FIN_CALC` (excluido) y `BLOQUE_SIZE` antes del bucle de cálculo. Para probar cinco pares usa 0 y 5.
- **Interrupción.** Con los mismos datos y ajustes, repite el comando. Se omiten bloques con GeoJSON existente. Al final se combinan todos los bloques de `parciales/`, incluso los de rangos anteriores.
- **Cambio de escenario.** Antes de cambiar datos, orden de filas, horarios, parámetros o tamaño de bloque, mueve los resultados anteriores, incluida la carpeta `parciales/`, a otra ubicación. Si cambia el área, el extracto o el margen, mueve también `osm/recorte.osm.pbf`. Ambos modos comparten el recorte. La demo recalcula sus propios bloques.

## Si algo falla

| Síntoma | Qué revisar |
| --- | --- |
| Faltan archivos de Madrid | Usa `--demo` o ajusta las rutas. `--check` comprueba los archivos locales y la estructura del CSV. La cobertura de la red y el calendario se revisan aparte. |
| Error de Java o descarga | Comprueba `java -version` y el acceso HTTPS a GitHub. Consulta la [instalación de r5py](https://r5py.readthedocs.io/latest/user-guide/installation/installation.html). |
| Faltan pares | Revisa los duplicados, el límite de 1.000 y, si existe, `pares_excluidos_fuera_bbox.csv`. Comprueba la proximidad a la red y el servicio del día elegido. |
| Se agota la memoria | Prueba un solo GTFS local y un extracto menor. Para aislar un par conflictivo, reduce el bloque y usa una carpeta de resultados limpia. |

Red viaria © [colaboradores de OpenStreetMap](https://www.openstreetmap.org/copyright). Transporte público de Helsinki de HSL mediante el paquete de ejemplo de r5py.
