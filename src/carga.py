"""
Carga y filtrado de los CSV de FIRMS.

Columnas esperadas (FIRMS archive):
  MODIS: latitude, longitude, brightness, scan, track, acq_date, acq_time,
         satellite (Aqua/Terra o A/T), confidence (0-100), frp, daynight, type
  VIIRS: latitude, longitude, bright_ti4, scan, track, acq_date, acq_time,
         satellite (N), confidence (l/n/h), frp, daynight, type
acq_time es HHMM en UTC.
"""
import pandas as pd

SAT_AQUA = {"aqua", "a"}
SAT_SNPP = {"n", "suomi npp", "suomi-npp", "snpp", "npp"}


def leer_firms(ruta, sensor: str) -> pd.DataFrame:
    df = pd.read_csv(ruta)
    df.columns = df.columns.str.strip().str.lower()
    df = df.rename(columns={"brightness": "bt", "bright_ti4": "bt"})

    hhmm = df["acq_time"].astype(int)
    df["datetime"] = (
        pd.to_datetime(df["acq_date"])
        + pd.to_timedelta(hhmm // 100, unit="h")
        + pd.to_timedelta(hhmm % 100, unit="m")
    )
    df["fecha"] = df["datetime"].dt.date
    df["sat_norm"] = df["satellite"].astype(str).str.strip().str.lower()
    df["sensor"] = sensor
    return df


def filtrar_zona_periodo(df, bbox, inicio, fin):
    m = (
        df["latitude"].between(bbox["lat_min"], bbox["lat_max"])
        & df["longitude"].between(bbox["lon_min"], bbox["lon_max"])
        & (df["datetime"] >= pd.Timestamp(inicio))
        & (df["datetime"] < pd.Timestamp(fin) + pd.Timedelta(days=1))
    )
    return df.loc[m].copy()


def solo_vegetacion(df):
    """type 0 = presunto fuego de vegetación (excluye volcanes, fuentes fijas)."""
    if "type" in df.columns:
        return df.loc[df["type"] == 0].copy()
    return df


def preparar(ruta_modis, ruta_viirs, bbox, inicio, fin, excluir_viirs_baja=True):
    """Devuelve (modis_aqua, viirs_snpp) filtrados y con índice limpio."""
    modis = leer_firms(ruta_modis, "MODIS")
    viirs = leer_firms(ruta_viirs, "VIIRS")

    # Decisión clave (sección 2): solo Aqua, que pasa a la misma hora que S-NPP
    modis = modis.loc[modis["sat_norm"].isin(SAT_AQUA)]
    viirs = viirs.loc[viirs["sat_norm"].isin(SAT_SNPP)]

    modis = solo_vegetacion(filtrar_zona_periodo(modis, bbox, inicio, fin))
    viirs = solo_vegetacion(filtrar_zona_periodo(viirs, bbox, inicio, fin))

    if excluir_viirs_baja:
        viirs = viirs.loc[viirs["confidence"].astype(str).str.lower().str[0] != "l"]

    return modis.reset_index(drop=True), viirs.reset_index(drop=True)
