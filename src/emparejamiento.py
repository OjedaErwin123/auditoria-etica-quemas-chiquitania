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


# =====================================================================
# Versión 2 (grupo A de la revisión): cobertura real + geometría orbital
# =====================================================================
from src import cobertura as COB
from src.geometria_orbital import pixel_en_punto


def parear_mutuo(t_viirs: pd.Series, t_modis: pd.Series, dt_max_min: float) -> pd.DataFrame:
    """
    Pareo 1 a 1 entre pasadas VIIRS y órbitas Aqua: se aceptan solo los pares
    que son el vecino temporal más cercano el uno del otro (mutual nearest) y
    con |Δt| <= dt_max. Evita que una misma órbita Aqua se reutilice para dos
    pasadas VIIRS (observación de la revisión: pareo muchos a uno).
    """
    tv = t_viirs.sort_values()
    tm = t_modis.sort_values()
    if tm.empty or tv.empty:
        return pd.DataFrame(columns=["pasada_v", "orbita", "dt_min"])
    av = tv.to_numpy().astype("datetime64[ns]").astype(np.int64)
    am = tm.to_numpy().astype("datetime64[ns]").astype(np.int64)
    # vecino más cercano en cada dirección
    def nn(a, b):
        j = np.clip(np.searchsorted(b, a), 1, len(b) - 1)
        izq, der = b[j - 1], b[j]
        return np.where(np.abs(a - izq) <= np.abs(a - der), j - 1, j)
    v2m = nn(av, am) if len(am) > 1 else np.zeros(len(av), int)
    m2v = nn(am, av) if len(av) > 1 else np.zeros(len(am), int)
    filas = []
    for iv, jm in enumerate(v2m):
        dt = (am[jm] - av[iv]) / 6e10
        if m2v[jm] == iv and abs(dt) <= dt_max_min:
            filas.append((tv.index[iv], tm.index[jm], dt))
    return pd.DataFrame(filas, columns=["pasada_v", "orbita", "dt_min"])


def emparejar_cobertura(viirs_px, eventos, modis, granulos, p, lat0, lon0, margen_min=2.0):
    """
    Construye Ŷ con observabilidad definida por la cobertura real (CMR).
    Devuelve (eventos, modis_emparejado, pares, diagnostico).
    """
    ev = eventos.copy()
    for c, v in (("detectado", False), ("observable", False), ("modis_scan_est", np.nan),
                 ("modis_track_est", np.nan), ("dist_nadir_km", np.nan),
                 ("orbita", None), ("granulo", None), ("dt_min", np.nan)):
        ev[c] = v
    modis = modis.copy()
    modis["emparejado"] = False
    modis["orbita"] = None

    gran = COB.orbitas(granulos)
    t_orb = gran.groupby("orbita").apply(lambda g: g["inicio"].min() + (g["fin"].max() - g["inicio"].min()) / 2)
    t_pas = viirs_px.groupby("pasada")["t_pasada"].first()
    pares = parear_mutuo(t_pas, t_orb, p.dt_max_min)

    pos_v = viirs_px.groupby("pasada").indices
    hdV_max = semidiagonal(viirs_px["scan"], viirs_px["track"]).max()
    diag = dict(pasadas_viirs=len(t_pas), orbitas_aqua=len(t_orb), pares=len(pares))

    for _, par in pares.iterrows():
        G = gran[gran["orbita"] == par["orbita"]]
        ini = G["inicio"].min() - pd.Timedelta(minutes=margen_min)
        fin = G["fin"].max() + pd.Timedelta(minutes=margen_min)
        sel_m = (modis["datetime"] >= ini) & (modis["datetime"] <= fin)
        modis.loc[sel_m, "orbita"] = par["orbita"]

        E = ev[ev["pasada"] == par["pasada_v"]]
        ev.loc[E.index, "orbita"] = par["orbita"]
        ev.loc[E.index, "dt_min"] = par["dt_min"]

        # --- 1) Observabilidad: centroide dentro de la huella de algún gránulo
        for _, g in G.iterrows():
            libre = ev.loc[E.index, "granulo"].isna().to_numpy()
            if not libre.any():
                break
            idx = E.index[libre]
            m = COB.dentro(g, ev.loc[idx, "lat"].to_numpy(), ev.loc[idx, "lon"].to_numpy())
            if m.any():
                ii = idx[m]
                ev.loc[ii, "granulo"] = g["granulo"]
                ev.loc[ii, "observable"] = True
                sc, tr, d = pixel_en_punto(ev.loc[ii, "lat"].to_numpy(), ev.loc[ii, "lon"].to_numpy(),
                                           g["lat_c"], g["lon_c"], g["ascendente"])
                ev.loc[ii, "modis_scan_est"] = sc
                ev.loc[ii, "modis_track_est"] = tr
                ev.loc[ii, "dist_nadir_km"] = np.abs(d)

        # --- 2) Detección: solapamiento con detecciones MODIS de esa órbita
        M = modis[sel_m]
        if M.empty:
            continue
        V = viirs_px.iloc[pos_v[par["pasada_v"]]]
        arbol = cKDTree(a_plano_local(M["latitude"], M["longitude"], lat0, lon0))
        hdM_max = semidiagonal(M["scan"], M["track"]).max()
        r_busq = (p.k * (hdM_max + hdV_max) + p.eps_geo_km) * MARGEN_PROYECCION
        cands = arbol.query_ball_point(a_plano_local(V["latitude"], V["longitude"], lat0, lon0), r=r_busq)
        iv = np.repeat(np.arange(len(V)), [len(c) for c in cands])
        im = np.fromiter((j for c in cands for j in c), dtype=np.int64, count=len(iv))
        if len(iv):
            dx, dy = delta_km(V["latitude"].to_numpy()[iv], V["longitude"].to_numpy()[iv],
                              M["latitude"].to_numpy()[im], M["longitude"].to_numpy()[im])
            ok = _solapa(dx, dy, M["scan"].to_numpy()[im], M["track"].to_numpy()[im],
                         V["scan"].to_numpy()[iv], V["track"].to_numpy()[iv], p.regla, p.k, p.eps_geo_km)
            ev.loc[np.unique(V["evento"].to_numpy()[iv[ok]]), "detectado"] = True
            modis.loc[M.index[np.unique(im[ok])], "emparejado"] = True

    # Ya NO se fuerza 'observable' para los detectados: se reporta como diagnóstico.
    det_no_obs = ev["detectado"] & ~ev["observable"]
    diag.update(eventos=len(ev), observables=int(ev["observable"].sum()),
                detectados_fuera_de_cobertura=int(det_no_obs.sum()))
    # Validación de la geometría: scan predicho vs. scan reportado por FIRMS
    diag.update(validar_geometria(modis, gran))
    return ev, modis, pares, diag


def validar_geometria(modis, gran):
    """Compara el scan/track predichos por el modelo orbital con los de FIRMS."""
    M = modis[modis["orbita"].notna()]
    if M.empty:
        return {}
    errs_s, errs_t, dentro_n = [], [], 0
    for orb, Mo in M.groupby("orbita"):
        G = gran[gran["orbita"] == orb]
        asignado = np.zeros(len(Mo), bool)
        for _, g in G.iterrows():
            m = COB.dentro(g, Mo["latitude"].to_numpy(), Mo["longitude"].to_numpy()) & ~asignado
            if m.any():
                asignado |= m
                sc, tr, _ = pixel_en_punto(Mo["latitude"].to_numpy()[m], Mo["longitude"].to_numpy()[m],
                                           g["lat_c"], g["lon_c"], g["ascendente"])
                errs_s.append(sc - Mo["scan"].to_numpy()[m])
                errs_t.append(tr - Mo["track"].to_numpy()[m])
        dentro_n += asignado.sum()
    es, et = np.concatenate(errs_s) if errs_s else np.array([]), np.concatenate(errs_t) if errs_t else np.array([])
    return dict(modis_en_orbitas=len(M), modis_dentro_de_huella=int(dentro_n),
                geom_scan_error_mediano_km=float(np.nanmedian(np.abs(es))) if len(es) else np.nan,
                geom_scan_sesgo_km=float(np.nanmedian(es)) if len(es) else np.nan,
                geom_track_error_mediano_km=float(np.nanmedian(np.abs(et))) if len(et) else np.nan)
