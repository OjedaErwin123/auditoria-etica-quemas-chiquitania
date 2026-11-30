"""
Unidad de análisis: EVENTO DE FUEGO POR PASADA.

Píxeles VIIRS de una misma pasada que están a ≤ eps km (conectividad de
DBSCAN con min_samples=1, es decir, componentes conexas por distancia) forman
un evento. Un píxel aislado también es un evento.

Justificación: el sistema auditado dispara una alerta si detecta AL MENOS UN
píxel, así que la pregunta relevante es "¿se enteró el sistema de este fuego?",
no "¿qué fracción del área vio?".
"""
import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

from config import R_TIERRA_KM


def formar_eventos(viirs: pd.DataFrame, eps_km: float) -> pd.DataFrame:
    viirs = viirs.reset_index(drop=True).copy()
    etiquetas = np.empty(len(viirs), dtype=np.int64)
    offset = 0
    for _, pos in viirs.groupby("pasada").indices.items():
        if len(pos) == 1:
            lab = np.array([0])
        else:
            coords = np.radians(viirs.loc[pos, ["latitude", "longitude"]].to_numpy())
            lab = DBSCAN(
                eps=eps_km / R_TIERRA_KM, min_samples=1,
                metric="haversine", algorithm="ball_tree",
            ).fit_predict(coords)
        etiquetas[pos] = lab + offset
        offset += lab.max() + 1
    viirs["evento"] = etiquetas
    return viirs


def tabla_eventos(viirs_px: pd.DataFrame) -> pd.DataFrame:
    """
    Atributos por evento. FRP es potencia (MW) y la potencia es aditiva,
    por eso FRP_evento = Σ FRP de sus píxeles tiene sentido físico.
    """
    g = viirs_px.groupby("evento")
    ev = g.agg(
        pasada=("pasada", "first"),
        t_pasada=("t_pasada", "first"),
        fecha=("fecha", "first"),
        daynight=("daynight", "first"),
        n_pix=("latitude", "size"),
        frp_sum=("frp", "sum"),
        frp_max=("frp", "max"),
        lat=("latitude", "mean"),
        lon=("longitude", "mean"),
        viirs_scan_media=("scan", "mean"),
    )
    return ev
