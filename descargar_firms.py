"""
Descarga automática desde la API de FIRMS (área + fecha).

Endpoint: /api/area/csv/[MAP_KEY]/[SOURCE]/[AREA]/[DAY_RANGE]/[DATE]
  AREA = oeste,sur,este,norte
  DAY_RANGE: el servidor acepta 1..5 (verificado: "Invalid day range. Expects [1..5]").
Fuentes: MODIS_SP (Terra + Aqua; el filtro de Aqua se aplica después)
         VIIRS_SNPP_SP

Robustez:
  - Cada bloque se guarda en datos/crudos/_bloques/ apenas llega. Si Colab se
    desconecta, al volver a ejecutar se saltan los bloques ya descargados.
  - Reintentos con espera creciente ante errores de red o 5xx.
  - Si el servidor rechaza un bloque (400), se divide a la mitad.

La MAP_KEY es gratuita: https://firms.modaps.eosdis.nasa.gov/api/map_key/
NO la escribas en el código: pásala en tiempo de ejecución.
"""
import io
import time

import pandas as pd
import requests

import config as C

BASE = "https://firms.modaps.eosdis.nasa.gov"
URL = BASE + "/api/area/csv/{key}/{fuente}/{area}/{dias}/{fecha}"
MAX_DIAS = 5
DIR_BLOQUES = C.DIR_DATOS / "_bloques"


def _area(bbox):
    return f"{bbox['lon_min']},{bbox['lat_min']},{bbox['lon_max']},{bbox['lat_max']}"


def _get(url, intentos=4, espera_s=5):
    for i in range(intentos):
        try:
            r = requests.get(url, timeout=180)
            if r.status_code < 500:
                return r
            motivo = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            motivo = type(e).__name__
        if i < intentos - 1:
            print(f"    {motivo}; reintento {i + 1}/{intentos - 1} en {espera_s * 2 ** i} s")
            time.sleep(espera_s * 2 ** i)
    raise RuntimeError(f"FIRMS no respondió tras {intentos} intentos ({motivo}).")


def _pedir(map_key, fuente, area, ini, n, pausa_s):
    """Pide n días desde ini; cachea el bloque en disco; divide si recibe 400."""
    cache = DIR_BLOQUES / f"{fuente}_{area.replace(',', '_')}_{ini:%Y%m%d}_{n}.csv"
    if cache.exists():
        print(f"  {fuente} {ini.date()} (+{n} d): ya descargado")
        return [pd.read_csv(cache)]

    url = URL.format(key=map_key, fuente=fuente, area=area, dias=n, fecha=f"{ini:%Y-%m-%d}")
    r = _get(url)
    texto = r.text.strip()
    time.sleep(pausa_s)

    if r.status_code == 400 and n > 1:
        m = n // 2
        return (_pedir(map_key, fuente, area, ini, m, pausa_s)
                + _pedir(map_key, fuente, area, ini + pd.Timedelta(days=m), n - m, pausa_s))
    if r.status_code != 200 or not texto.lower().startswith("latitude"):
        raise RuntimeError(
            f"FIRMS respondió {r.status_code} ({fuente}, {ini.date()}, {n} días). "
            f"Mensaje del servidor: {texto[:300]!r}"
        )
    df = pd.read_csv(io.StringIO(texto))
    DIR_BLOQUES.mkdir(parents=True, exist_ok=True)
    df.to_csv(cache, index=False)
    print(f"  {fuente} {ini.date()} (+{n} d): {len(df)} filas")
    return [df]


def descargar(map_key, fuente, bbox=C.BBOX, inicio=C.FECHA_INICIO, fin=C.FECHA_FIN,
              dias_por_bloque=MAX_DIAS, pausa_s=1.0):
    area = _area(bbox)
    fin_ts = pd.Timestamp(fin)
    partes = []
    for ini in pd.date_range(inicio, fin_ts, freq=f"{dias_por_bloque}D"):
        n = min(dias_por_bloque, (fin_ts - ini).days + 1)
        partes += _pedir(map_key, fuente, area, ini, n, pausa_s)
    return pd.concat(partes, ignore_index=True).drop_duplicates()


def descargar_todo(map_key, forzar=False):
    """Descarga MODIS_SP y VIIRS_SNPP_SP. Salta las fuentes ya completas."""
    C.DIR_DATOS.mkdir(parents=True, exist_ok=True)
    for fuente, ruta in (("MODIS_SP", C.ARCHIVO_MODIS), ("VIIRS_SNPP_SP", C.ARCHIVO_VIIRS)):
        if forzar and DIR_BLOQUES.exists():
            for f in DIR_BLOQUES.glob(f"{fuente}_*.csv"):
                f.unlink()
        if ruta.exists() and not forzar:
            print(f"{fuente}: {ruta.name} ya existe ({sum(1 for _ in open(ruta)) - 1} filas). "
                  "Usa forzar=True para volver a descargar.")
            continue
        print(f"Descargando {fuente}...")
        df = descargar(map_key, fuente)
        df.to_csv(ruta, index=False)
        print(f"  -> {ruta.name}: {len(df)} filas en total")
    verificar()


def descargar_cobertura(forzar=False):
    """
    Huellas de los gránulos MYD14 (MODIS Aqua) desde el catálogo CMR de la NASA.
    Consulta pública: no necesita MAP_KEY ni cuenta Earthdata.
    """
    from src import cobertura as COB
    g = COB.descargar_granulos(C.ARCHIVO_GRANULOS, C.BBOX, C.FECHA_INICIO, C.FECHA_FIN, forzar=forzar)
    if g["es_rectangulo"].any():
        print(f"ADVERTENCIA: {int(g['es_rectangulo'].sum())} gránulos solo tienen rectángulo envolvente; "
              "la cobertura quedaría sobrestimada en esos casos.")
    print(f"Gránulos MYD14 con huella: {len(g)} | día: {int(g['ascendente'].sum())} | "
          f"noche: {int((~g['ascendente']).sum())} | {g['inicio'].min()} → {g['fin'].max()}")
    return g


def verificar():
    """Resumen de lo descargado: filas, satélites, fechas."""
    ok = True
    for nombre, ruta in (("MODIS", C.ARCHIVO_MODIS), ("VIIRS", C.ARCHIVO_VIIRS)):
        if not ruta.exists():
            print(f"FALTA {nombre}: {ruta}")
            ok = False
            continue
        df = pd.read_csv(ruta)
        print(f"{nombre}: {len(df)} filas | {df['acq_date'].min()} → {df['acq_date'].max()} | "
              f"satélites {df['satellite'].value_counts().to_dict()}")
    return ok


def diagnosticar(map_key):
    """Estado de la clave, disponibilidad de datos SP y prueba con 1 día."""
    r = requests.get(f"{BASE}/mapserver/mapkey_status/?MAP_KEY={map_key}", timeout=60)
    print("Estado de la MAP_KEY:", r.status_code, r.text[:300])
    r = requests.get(f"{BASE}/api/data_availability/csv/{map_key}/all", timeout=60)
    print("\nDisponibilidad:", r.status_code)
    print(r.text[:1200])
    area = _area(C.BBOX)
    for fuente in ("MODIS_SP", "VIIRS_SNPP_SP"):
        r = requests.get(URL.format(key=map_key, fuente=fuente, area=area, dias=1,
                                    fecha="2019-08-15"), timeout=120)
        print(f"\nPrueba {fuente}, 1 día:", r.status_code, repr(r.text[:300]))
