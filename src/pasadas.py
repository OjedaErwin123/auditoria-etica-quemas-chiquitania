"""
Identificación de pasadas (overpasses).

Un CSV de FIRMS no trae un "id de órbita". Lo reconstruimos: dentro de una
misma pasada las detecciones están separadas por segundos o pocos minutos;
entre pasadas consecutivas del mismo satélite hay ~100 min (periodo orbital).
Un hueco > gap_min separa pasadas.
"""
import numpy as np
import pandas as pd


def asignar_pasadas(df: pd.DataFrame, gap_min: float, prefijo: str) -> pd.DataFrame:
    df = df.sort_values("datetime").reset_index(drop=True)
    nueva = df["datetime"].diff() > pd.Timedelta(minutes=gap_min)
    num = nueva.cumsum().astype(int)
    df["pasada"] = prefijo + num.astype(str)
    df["t_pasada"] = df.groupby("pasada")["datetime"].transform("median")
    return df


def parear_pasadas(viirs: pd.DataFrame, modis: pd.DataFrame, dt_max_min: float):
    """
    Para cada pasada VIIRS, la pasada MODIS Aqua más cercana en tiempo
    (si |Δt| ≤ dt_max). Devuelve DataFrame: pasada_v, pasada_m, dt_min.
    """
    pv = viirs.groupby("pasada")["t_pasada"].first().sort_values()
    pm = modis.groupby("pasada")["t_pasada"].first().sort_values()
    if pm.empty:
        return pd.DataFrame({"pasada_v": pv.index, "pasada_m": None, "dt_min": np.nan})

    tm = pm.to_numpy().astype("datetime64[ns]").astype(np.int64)
    filas = []
    for pas_v, t in pv.items():
        tv = np.datetime64(t, "ns").astype(np.int64)
        j = np.searchsorted(tm, tv)
        cands = [c for c in (j - 1, j) if 0 <= c < len(tm)]
        c = min(cands, key=lambda c: abs(tm[c] - tv))
        dt = (tm[c] - tv) / 6e10  # ns -> min
        filas.append((pas_v, pm.index[c] if abs(dt) <= dt_max_min else None, dt))
    return pd.DataFrame(filas, columns=["pasada_v", "pasada_m", "dt_min"])
