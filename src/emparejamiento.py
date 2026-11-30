"""
Construcción de Ŷ: ¿MODIS Aqua detectó el evento?

Regla de solapamiento de huellas (aprox.: scan ≈ dirección E-O, track ≈ N-S):

  RECTÁNGULO:  |Δx| ≤ k·(s_M + s_V)/2 + ε   y   |Δy| ≤ k·(t_M + t_V)/2 + ε
  CÍRCULO:     √(Δx² + Δy²) ≤ k·(hd_M + hd_V) + ε,   hd = ½√(s² + t²)

Evento detectado ⇔ algún píxel MODIS de la pasada pareada se solapa con
algún píxel VIIRS del evento.

SUPUESTO A3 (observabilidad): FIRMS solo publica detecciones, no la huella
de la franja. No podemos distinguir "MODIS pasó y no vio nada" de "MODIS no
cubrió la zona". Aproximación: un evento es OBSERVABLE si en la pasada pareada
hay al menos una detección MODIS a ≤ r_cobertura km del centroide.
Este supuesto sesga hacia zonas con muchos fuegos; debe declararse y
someterse a sensibilidad (r_cobertura).

Escaneo MODIS estimado: el tamaño de píxel MODIS en el lugar del evento NO
se observa cuando MODIS no detecta. Se estima con el scan de la detección
MODIS más cercana de la misma pasada (el scan varía suavemente a lo largo
del barrido). Es la variable de control de geometría del sensor.
"""
import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from src.geo import a_plano_local, delta_km, semidiagonal

MARGEN_PROYECCION = 1.03  # cubre la variación de cos φ dentro de la zona


def _solapa(dx, dy, sM, tM, sV, tV, regla, k, eps):
    if regla == "rectangulo":
        return (np.abs(dx) <= k * (sM + sV) / 2 + eps) & (np.abs(dy) <= k * (tM + tV) / 2 + eps)
    if regla == "circulo":
        d = np.hypot(dx, dy)
        return d <= k * (semidiagonal(sM, tM) + semidiagonal(sV, tV)) + eps
    raise ValueError(regla)


def emparejar(viirs_px, eventos, modis, pares, p, lat0, lon0):
    """
    Devuelve:
      eventos con columnas: pasada_m, dt_min, detectado, observable,
                            modis_scan_est, modis_track_est
      modis con columna: emparejado (para la métrica secundaria)
    """
    ev = eventos.copy()
    ev["detectado"] = False
    ev["observable"] = False
    ev["modis_scan_est"] = np.nan
    ev["modis_track_est"] = np.nan

    modis = modis.copy()
    modis["emparejado"] = False

    mapa = pares.set_index("pasada_v")
    ev["pasada_m"] = ev["pasada"].map(mapa["pasada_m"])
    ev["dt_min"] = ev["pasada"].map(mapa["dt_min"])

    pos_m_por_pasada = modis.groupby("pasada").indices
    pos_v_por_pasada = viirs_px.groupby("pasada").indices

    hdV_max = semidiagonal(viirs_px["scan"], viirs_px["track"]).max()

    for pas_v, pas_m in mapa["pasada_m"].dropna().items():
        pm = pos_m_por_pasada[pas_m]
        pv = pos_v_por_pasada[pas_v]
        M = modis.iloc[pm]
        V = viirs_px.iloc[pv]

        xyM = a_plano_local(M["latitude"], M["longitude"], lat0, lon0)
        arbol = cKDTree(xyM)

        # --- 1) Detección a nivel de píxel ---
        hdM_max = semidiagonal(M["scan"], M["track"]).max()
        r_busq = (p.k * (hdM_max + hdV_max) + p.eps_geo_km) * MARGEN_PROYECCION
        xyV = a_plano_local(V["latitude"], V["longitude"], lat0, lon0)
        cands = arbol.query_ball_point(xyV, r=r_busq)

        iv = np.repeat(np.arange(len(V)), [len(c) for c in cands])
        im = np.fromiter((j for c in cands for j in c), dtype=np.int64, count=len(iv))
        if len(iv):
            dx, dy = delta_km(
                V["latitude"].to_numpy()[iv], V["longitude"].to_numpy()[iv],
                M["latitude"].to_numpy()[im], M["longitude"].to_numpy()[im],
            )
            ok = _solapa(
                dx, dy,
                M["scan"].to_numpy()[im], M["track"].to_numpy()[im],
                V["scan"].to_numpy()[iv], V["track"].to_numpy()[iv],
                p.regla, p.k, p.eps_geo_km,
            )
            ev_det = np.unique(V["evento"].to_numpy()[iv[ok]])
            ev.loc[ev_det, "detectado"] = True
            modis.loc[M.index[np.unique(im[ok])], "emparejado"] = True

        # --- 2) Observabilidad y geometría MODIS estimada (por centroide) ---
        E = ev.loc[ev["pasada"] == pas_v]
        xyE = a_plano_local(E["lat"], E["lon"], lat0, lon0)
        dist, j = arbol.query(xyE, k=1)
        ev.loc[E.index, "observable"] = dist <= p.r_cobertura_km
        ev.loc[E.index, "modis_scan_est"] = M["scan"].to_numpy()[j]
        ev.loc[E.index, "modis_track_est"] = M["track"].to_numpy()[j]

    # Un evento detectado es observable por definición
    ev["observable"] = ev["observable"] | ev["detectado"]
    return ev, modis
