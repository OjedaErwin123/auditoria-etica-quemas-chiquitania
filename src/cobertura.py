"""
Cobertura real de MODIS Aqua a partir del catálogo CMR de la NASA.

Problema que resuelve (observación crítica de la revisión): antes, un evento
se consideraba "observable" por MODIS si había una DETECCIÓN MODIS a menos de
150 km. Eso hacía depender la inclusión en el análisis del resultado del
propio sensor evaluado (sesgo de selección), y además se forzaba a observable
todo evento detectado.

Ahora la observabilidad se define con la huella real de cada gránulo del
producto MYD14 (MODIS/Aqua Thermal Anomalies/Fire, 5 min L2 swath): el
catálogo CMR publica, para cada gránulo, su intervalo de adquisición y el
polígono de terreno que cubre. Un gránulo existe y tiene huella aunque MODIS
no haya detectado ningún fuego en él. La consulta es pública (sin login).

    Evento observable  <=>  su centroide está dentro de la huella de un gránulo
                            MYD14 de la pasada Aqua pareada con la pasada VIIRS.

Lo que esta cobertura NO resuelve: nubes y humo densos. Un píxel dentro de la
huella pero cubierto por nubes tampoco es observable en la práctica. Se
mantiene como limitación declarada (A5) y afecta a ambos sensores.
"""
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from matplotlib.path import Path as MplPath

CMR = "https://cmr.earthdata.nasa.gov/search/granules.umm_json"


def _geometria(umm):
    geo = umm.get("SpatialExtent", {}).get("HorizontalSpatialDomain", {}).get("Geometry", {})
    polys = []
    # Se marca el tipo para poder advertir si el catálogo solo da rectángulos
    for gp in geo.get("GPolygons", []) or []:
        pts = gp.get("Boundary", {}).get("Points", [])
        polys.append([[p["Longitude"], p["Latitude"]] for p in pts])
    for br in geo.get("BoundingRectangles", []) or []:
        w, e = br["WestBoundingCoordinate"], br["EastBoundingCoordinate"]
        s, n = br["SouthBoundingCoordinate"], br["NorthBoundingCoordinate"]
        polys.append([[w, s], [e, s], [e, n], [w, n], [w, s], ["RECT"]])
    return polys


def consultar_granulos(short_name, bbox, inicio, fin, page_size=2000, pausa_s=0.5):
    """Todos los gránulos de 'short_name' que intersectan bbox en [inicio, fin]."""
    params = {
        "short_name": short_name,
        "bounding_box": f"{bbox['lon_min']},{bbox['lat_min']},{bbox['lon_max']},{bbox['lat_max']}",
        "temporal": f"{inicio}T00:00:00Z,{fin}T23:59:59Z",
        "page_size": page_size,
    }
    headers, filas = {"Client-Id": "auditoria-etica-quemas"}, []
    while True:
        r = requests.get(CMR, params=params, headers=headers, timeout=180)
        r.raise_for_status()
        items = r.json().get("items", [])
        for it in items:
            umm = it["umm"]
            rng = umm.get("TemporalExtent", {}).get("RangeDateTime", {})
            filas.append(dict(
                granulo=umm.get("GranuleUR"),
                version=it.get("meta", {}).get("collection-concept-id"),
                inicio=rng.get("BeginningDateTime"),
                fin=rng.get("EndingDateTime"),
                daynight=(umm.get("DataGranule", {}) or {}).get("DayNightFlag"),
                poligonos=_geometria(umm),
            ))
        sa = r.headers.get("CMR-Search-After")
        if not items or not sa:
            break
        headers["CMR-Search-After"] = sa
        time.sleep(pausa_s)
    return filas


def descargar_granulos(ruta_cache, bbox, inicio, fin, short_name="MYD14", forzar=False):
    """Descarga y guarda en caché (JSON) los gránulos MYD14. Devuelve DataFrame."""
    ruta_cache = Path(ruta_cache)
    clave = dict(short_name=short_name, bbox=bbox, inicio=inicio, fin=fin)
    if ruta_cache.exists() and not forzar:
        cache = json.loads(ruta_cache.read_text())
        if cache.get("consulta") == clave:
            return a_dataframe(cache["granulos"])
        print("La caché corresponde a otra consulta; se vuelve a descargar.")
    filas = consultar_granulos(short_name, bbox, inicio, fin)
    ruta_cache.parent.mkdir(parents=True, exist_ok=True)
    ruta_cache.write_text(json.dumps({"consulta": clave, "granulos": filas}))
    df = a_dataframe(filas)
    print(f"{short_name}: {len(filas)} registros CMR -> {len(df)} gránulos únicos con huella")
    return df


def cargar_granulos(ruta_cache):
    cache = json.loads(Path(ruta_cache).read_text())
    return a_dataframe(cache["granulos"])


def a_dataframe(filas):
    df = pd.DataFrame(filas)
    if df.empty:
        return df
    df["inicio"] = pd.to_datetime(df["inicio"], utc=True).dt.tz_localize(None)
    df["fin"] = pd.to_datetime(df["fin"], utc=True).dt.tz_localize(None)
    df = df[df["poligonos"].map(len) > 0].copy()
    # Rectángulos envolventes (si el catálogo no trae el contorno del barrido)
    df["es_rectangulo"] = df["poligonos"].map(lambda ps: any(p and p[-1] == ["RECT"] for p in ps))
    df["poligonos"] = df["poligonos"].map(lambda ps: [p[:-1] if p and p[-1] == ["RECT"] else p for p in ps])
    # El mismo gránulo puede estar en dos proveedores o versiones: uno por instante.
    df = df.sort_values("granulo").drop_duplicates(subset=["inicio"]).sort_values("inicio")
    cen = df["poligonos"].map(lambda ps: _centroide(ps[0]))
    df["lon_c"] = [c[0] for c in cen]
    df["lat_c"] = [c[1] for c in cen]
    # Pasada diurna = ascendente (Aqua cruza el ecuador a las 13:30 hora solar).
    # Si el gránulo no trae Day/Night, se infiere por la hora solar local.
    flag = df["daynight"].fillna("").str.lower()
    mitad = df["inicio"] + (df["fin"] - df["inicio"]) / 2
    hora_solar = (mitad.dt.hour + mitad.dt.minute / 60 + df["lon_c"] / 15) % 24
    df["ascendente"] = np.where(flag.str.startswith("day"), True,
                        np.where(flag.str.startswith("night"), False, hora_solar.between(6, 18)))
    return df.reset_index(drop=True)


def _centroide(pts):
    """Centroide de área (fórmula del polígono) en coordenadas lon/lat."""
    P = np.asarray(pts, float)
    if len(P) > 1 and np.allclose(P[0], P[-1]):
        P = P[:-1]
    x, y = P[:, 0], P[:, 1]
    x2, y2 = np.roll(x, -1), np.roll(y, -1)
    cr = x * y2 - x2 * y
    A = cr.sum() / 2
    if abs(A) < 1e-9:
        return float(x.mean()), float(y.mean())
    return float(((x + x2) * cr).sum() / (6 * A)), float(((y + y2) * cr).sum() / (6 * A))


def orbitas(gran, gap_min=6.0):
    """Agrupa gránulos contiguos (huecos <= gap_min) en pasadas/órbitas Aqua."""
    g = gran.sort_values("inicio").reset_index(drop=True)
    nueva = (g["inicio"] - g["fin"].shift()) > pd.Timedelta(minutes=gap_min)
    g["orbita"] = "A" + nueva.cumsum().astype(str)
    return g


def dentro(granulo_row, lat, lon):
    """Máscara booleana: puntos (lat, lon) dentro de alguna huella del gránulo."""
    pts = np.column_stack([lon, lat])
    m = np.zeros(len(pts), bool)
    for poly in granulo_row["poligonos"]:
        m |= MplPath(np.asarray(poly)).contains_points(pts)
    return m
