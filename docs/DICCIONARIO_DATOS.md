# Diccionario de datos

Unidades: FRP en megavatios (MW); distancias en kilómetros; horas en UTC; coordenadas en grados decimales WGS84.

## 1. Datos crudos (no versionados; ver `docs/PROCEDENCIA_Y_LICENCIAS.md`)

`datos/crudos/modis_2019_Bolivia.csv` y `datos/crudos/viirs-snpp_2019_Bolivia.csv` tienen el formato CSV de la API de área de FIRMS. Columnas usadas:

| Columna | Tipo | Descripción | Uso en el estudio |
|---|---|---|---|
| `latitude`, `longitude` | real | Centro del píxel de la detección | Posición del fuego |
| `acq_date`, `acq_time` | fecha, HHMM | Fecha y hora de adquisición (UTC) | Reconstrucción de pasadas |
| `satellite` | texto | Plataforma (`Aqua`/`Terra` o `A`/`T` en MODIS; `N` en S-NPP) | Se conserva solo Aqua y S-NPP |
| `scan`, `track` | real (km) | Tamaño del píxel a lo largo del barrido y de la traza | Geometría; validación del modelo orbital |
| `frp` | real (MW) | Potencia radiativa del fuego del píxel | Variable de agrupación (suma por evento) |
| `confidence` | entero 0–100 (MODIS) / `l`,`n`,`h` (VIIRS) | Confianza de la detección | VIIRS `l` se excluye en la base |
| `type` | entero | 0 = vegetación presunta; 1 volcán; 2 fuente estática; 3 costa | Se conserva solo `type = 0` |
| `daynight` | `D`/`N` | Pasada diurna o nocturna | Estratificación |
| `version` | texto | Colección y procesamiento del producto | Procedencia |
| `brightness`, `bright_t31` (MODIS); `bright_ti4`, `bright_ti5` (VIIRS) | real (K) | Temperaturas de brillo | No se usan |

`datos/cobertura/MYD14_granulos.json`: huellas de los gránulos MYD14 (Aqua, 5 min) devueltas por NASA CMR. Estructura: `consulta` (colección, bbox y fechas pedidas) y `granulos`, una entrada por gránulo con `granulo` (identificador del producto), `version`, `inicio`, `fin` (UTC), `daynight` y `poligonos` (vértices lon/lat de la huella).

## 2. Tabla analítica principal: `resultados/eventos_base.csv`

Una fila por **evento de fuego VIIRS por pasada** (configuración base). 46 487 filas.

| Columna | Tipo | Descripción |
|---|---|---|
| `evento` | entero | Identificador del evento (componente conexa DBSCAN, eps = 0.75 km, dentro de una pasada) |
| `pasada` | texto | Pasada S-NPP reconstruida (`V0`, `V1`, …; hueco ≥ 20 min entre detecciones) |
| `t_pasada` | fecha-hora UTC | Hora de la pasada VIIRS |
| `fecha` | fecha | Día de la pasada (bloque del bootstrap por días) |
| `daynight` | `D`/`N` | Pasada diurna o nocturna |
| `n_pix` | entero | Número de píxeles VIIRS del evento |
| `frp_sum` | real (MW) | FRP del evento = suma del FRP de sus píxeles (la potencia es aditiva) |
| `frp_max` | real (MW) | FRP del píxel más intenso |
| `lat`, `lon` | real | Centroide del evento |
| `viirs_scan_media` | real (km) | Tamaño medio del píxel VIIRS a lo largo del barrido |
| `detectado` | lógico | **Ŷ**: alguna detección MODIS Aqua de la órbita pareada solapa el evento (ecuación 5) |
| `observable` | lógico | El centroide cae dentro de la huella de un gránulo MYD14 de la órbita pareada; solo los observables entran en la TPR |
| `modis_scan_est`, `modis_track_est` | real (km) | Tamaño del píxel MODIS en ese punto según el modelo orbital (no depende de que MODIS detecte) |
| `dist_nadir_km` | real (km) | Distancia transversal a la traza de Aqua |
| `orbita` | texto | Órbita Aqua pareada (`A0`, `A1`, …) |
| `granulo` | texto | Gránulo MYD14 que contiene el evento |
| `dt_min` | real (min) | Desfase entre la órbita Aqua y la pasada S-NPP pareadas (t_Aqua − t_VIIRS; positivo: Aqua después) |
| `grupo_frp` | texto | Cuartil de FRP con cortes fijos 3.43 / 7.60 / 21.49 MW (Q1 menor … Q4 mayor) |
| `estrato_scan` | texto | Estrato de geometría MODIS según `modis_scan_est`: ≤ 1.5 km (cerca del nadir), 1.5–3 km, > 3 km (borde de franja); vacío si el evento no es observable |

## 3. Resultados derivados (`resultados/`)

| Archivo | Una fila por | Columnas clave |
|---|---|---|
| `tpr_frp_base.csv` | cuartil de FRP | `n_eventos`, `detectados`, `TPR`, `IC95_bajo`, `IC95_alto` (bootstrap por días) |
| `tpr_frp_por_scan.csv` | estrato de scan × cuartil | ídem |
| `tpr_dianoche.csv` | día / noche | ídem |
| `inferencia_contraste.csv` | esquema de bootstrap (día, celda, bidireccional) | `TPR_Q1…Q4`, `C` = TPR(Q4) − TPR(Q1), `razon`, `monotono`, `C_IC95_bajo/alto`, `material` (límite inferior > δ = 0.10) |
| `inferencia_resumen.json` | — | Mantel-Haenszel intra-estrato, permutación estratificada (`p_valor`), cortes y δ |
| `sensibilidad.csv` | configuración (22) | parámetros (`regla`, `k`, `eps_cluster_km`, `gap_pasada_min`, `excluir_viirs_baja_conf`), `C` y su IC, `material`, `robusta` |
| `sensibilidad_subconjuntos.csv` | subconjunto (día/noche, mes, estrato de scan) | ídem |
| `diag_*.csv` | diagnóstico | Observabilidad (A3), desfase `dt`, día/noche, modelo logístico (`OR` e IC), FRP₅₀ |
| `mitigacion_*.csv/json` | recorte, prueba temporal o decil | IPW: `DVT_sin`, `DVT_IPW`, `ESS_*`, calibración (`P_media` vs `observada`) |
| `territorio_*.csv/json` | clase de cobertura / municipio / cuartil | `TPR` e IC, `TPR_esperada_por_FRP`, `residuo`, OR del logit |
| `validacion_instrumento.csv` | réplica Monte Carlo sintética | `C_verdadero`, `C_estimado`, IC, `cubre` |
| `comparacion_observabilidad.csv` | criterio (proxy / huella) | eventos incluidos, sesgo de selección por FRP |
| `manifiesto_entorno.json` | — | Versiones, commit, consulta FIRMS y SHA-256 de los datos crudos |
| `CHECKSUMS.sha256` | archivo | SHA-256 de cada archivo de `resultados/` y `figuras/` |

## 4. Datos de la gobernanza (`gobernanza/`)

`esquema_registro.json` (JSON Schema) define cada entrada del registro de auditoría: `id`, `tipo` (emisión, asignación, acceso a catastro, verificación, notificación, apelación, decisión, cierre), `alerta_id`, `actor`, `rol`, `marca_tiempo`, `datos`, `hash_anterior`, `hash`. Los datos personales (titular, predio) **no** entran al registro: viven en la bóveda con retención de 30 días (alerta descartada) o 365 días (caso cerrado).
