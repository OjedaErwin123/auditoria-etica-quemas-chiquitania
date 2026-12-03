"""
Datos SINTÉTICOS con formato FIRMS y SESGO CONOCIDO.

Propósito metodológico: validar el instrumento antes de usarlo. Si el
pipeline no recupera un sesgo que nosotros mismos plantamos, tampoco podemos
confiar en lo que diga sobre los datos reales.

Modelo generador (la "verdad" que el pipeline debe recuperar):
  P(MODIS detecta evento) = σ(β0 + β1·log10(FRP_evento) − β2·(scan_MODIS − 1))
con β1 > 0 (los fuegos chicos se ven peor) y β2 > 0 (el borde de franja ve peor).
Además: parte de los eventos cae FUERA de la franja MODIS (no observables).

Uso:  python generar_sinteticos.py [--semilla 7] [--salida datos/sinteticos]  → escribe *.csv y gránulos
"""
import numpy as np
import pandas as pd

import json

import config as C
from src.geometria_orbital import (distancia_transversal, modelo_pixel, punto_destino,
                                   rumbo_traza, theta_desde_distancia)

B0, B1, B2 = -1.2, 1.4, 0.55
import argparse
_ap = argparse.ArgumentParser()
_ap.add_argument("--semilla", type=int, default=7)
_ap.add_argument("--salida", default=str(C.RAIZ / "datos" / "sinteticos"))
_args = _ap.parse_args()
SEMILLA = _args.semilla
R = C.R_TIERRA_KM
rng = np.random.default_rng(SEMILLA)

lat_c = (C.BBOX["lat_min"] + C.BBOX["lat_max"]) / 2
lon_c = (C.BBOX["lon_min"] + C.BBOX["lon_max"]) / 2
km_por_grado_lon = R * np.radians(1) * np.cos(np.radians(lat_c))
km_por_grado_lat = R * np.radians(1)


def geometria_modis(d_km):
    u = np.clip(np.abs(d_km) / 1165, 0, 1)
    return 1 + 3.8 * u ** 2.5, 1 + 1.0 * u ** 2.5


def geometria_viirs(d_km):
    u = np.clip(np.abs(d_km) / 1520, 0, 1)
    return 0.375 * (1 + 1.1 * u ** 2), 0.375 * (1 + 0.9 * u ** 2)


def sigmoide(z):
    return 1 / (1 + np.exp(-z))


def geometria_modis_orbital(lat_t, lon_t, alpha, lat, lon):
    """Scan/track MODIS en (lat, lon) según el modelo orbital (NaN fuera de franja)."""
    d = distancia_transversal(lat_t, lon_t, alpha, lat, lon)
    sM, tM = modelo_pixel(theta_desde_distancia(d), 705.0, 1.0)
    return float(sM), float(tM), float(d)


def huella_granulo(lat_t, lon_t, alpha, medio_largo=1015.0, medio_ancho=1165.0):
    """Polígono (lon, lat) de un gránulo centrado en la traza."""
    pts = []
    for s_al, s_cr in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        la, lo = punto_destino(lat_t, lon_t, alpha if s_al > 0 else alpha + np.pi, medio_largo)
        la, lo = punto_destino(la, lo, alpha + s_cr * np.pi / 2, medio_ancho)
        pts.append([float(lo), float(la)])
    pts.append(pts[0])
    return pts


filas_v, filas_m, verdad, granulos = [], [], [], []
dias = pd.date_range(C.FECHA_INICIO, C.FECHA_FIN, freq="D")
for dia in dias:
    # estacionalidad: pico a fines de agosto
    t = (dia - pd.Timestamp("2019-08-25")).days
    lam = 6 + 40 * np.exp(-(t / 25) ** 2)
    for dn, hora in (("D", 17.5), ("N", 5.5)):
        n_fuegos = rng.poisson(lam if dn == "D" else lam * 0.3)
        if n_fuegos == 0:
            continue
        t_aqua = (dia + pd.Timedelta(hours=hora) + pd.Timedelta(minutes=rng.normal(0, 5))).floor("min")
        t_snpp = t_aqua + pd.Timedelta(minutes=rng.uniform(-25, 25))
        nadir_m = rng.uniform(-1400, 1400)  # km E-O desde el centro de la zona
        nadir_v = rng.uniform(-1400, 1400)
        # Traza de Aqua: punto de paso y rumbo según el modelo orbital
        lat_t, lon_t = lat_c, lon_c + nadir_m / km_por_grado_lon
        alpha = float(rumbo_traza(lat_t, dn == "D"))
        if abs(nadir_m) < 1165 + 300:       # el gránulo intersecta la zona
            granulos.append(dict(granulo=f"MYD14.SINT.{t_aqua:%Y%j.%H%M}", version="sint",
                                 inicio=f"{t_aqua:%Y-%m-%dT%H:%M:%S}Z",
                                 fin=f"{t_aqua + pd.Timedelta(minutes=5):%Y-%m-%dT%H:%M:%S}Z",
                                 daynight="Day" if dn == "D" else "Night",
                                 poligonos=[huella_granulo(lat_t, lon_t, alpha)]))

        for _ in range(n_fuegos):
            lat0 = rng.uniform(C.BBOX["lat_min"] + .05, C.BBOX["lat_max"] - .05)
            lon0 = rng.uniform(C.BBOX["lon_min"] + .05, C.BBOX["lon_max"] - .05)
            x_km = (lon0 - lon_c) * km_por_grado_lon
            dv = x_km - nadir_v
            if abs(dv) > 1520:      # fuera de la franja VIIRS: nadie lo ve
                continue
            sV, tV = geometria_viirs(dv)
            n_pix = int(np.clip(rng.lognormal(0.6, 1.0), 1, 200))
            frp_px = rng.lognormal(1.6, 0.9, n_pix)
            # píxeles en una mancha compacta
            ang = rng.uniform(0, 2 * np.pi, n_pix)
            rad = np.sqrt(rng.uniform(0, 1, n_pix)) * 0.3 * np.sqrt(n_pix)
            lats = lat0 + rad * np.sin(ang) / km_por_grado_lat
            lons = lon0 + rad * np.cos(ang) / km_por_grado_lon
            for la, lo, f in zip(lats, lons, frp_px):
                filas_v.append(dict(latitude=la, longitude=lo, bright_ti4=330 + f,
                                    scan=round(sV, 2), track=round(tV, 2),
                                    acq_datetime=t_snpp, satellite="N", instrument="VIIRS",
                                    confidence=rng.choice(["n", "h", "l"], p=[.6, .3, .1]),
                                    version="2.0SP", bright_ti5=295.0, frp=round(f, 2),
                                    daynight=dn, type=0))

            sM, tM, dm = geometria_modis_orbital(lat_t, lon_t, alpha, lat0, lon0)
            observable = abs(dm) <= 1165 and abs(nadir_m) < 1165 + 300
            frp_ev = frp_px.sum()
            p_det = sigmoide(B0 + B1 * np.log10(frp_ev) - B2 * (sM - 1)) if observable else 0.0
            detectado = rng.random() < p_det
            verdad.append(dict(frp_sum=frp_ev, n_pix=n_pix, scan_modis=sM,
                               observable=observable, p_det=p_det, detectado=detectado))
            if detectado:
                filas_m.append(dict(latitude=lat0 + rng.normal(0, .002),
                                    longitude=lon0 + rng.normal(0, .002),
                                    brightness=320 + frp_ev / 10, scan=round(sM, 1),
                                    track=round(tM, 1), acq_datetime=t_aqua,
                                    satellite="Aqua", instrument="MODIS",
                                    confidence=int(rng.integers(30, 100)), version="6.1SP",
                                    bright_t31=295.0, frp=round(frp_ev * .8, 1),
                                    daynight=dn, type=0))
        # falsos positivos de MODIS (sin fuego VIIRS)
        for _ in range(rng.poisson(1)):
            lo = rng.uniform(C.BBOX["lon_min"], C.BBOX["lon_max"])
            la = rng.uniform(C.BBOX["lat_min"], C.BBOX["lat_max"])
            sM, tM, dm = geometria_modis_orbital(lat_t, lon_t, alpha, la, lo)
            if abs(dm) <= 1165 and abs(nadir_m) < 1165 + 300:
                filas_m.append(dict(latitude=la,
                                    longitude=lo, brightness=310.0, scan=round(sM, 1),
                                    track=round(tM, 1), acq_datetime=t_aqua,
                                    satellite="Aqua", instrument="MODIS", confidence=20,
                                    version="6.1SP", bright_t31=295.0, frp=5.0,
                                    daynight=dn, type=0))
    # pasada Terra (debe ser descartada por el filtro)
    filas_m.append(dict(latitude=lat_c, longitude=lon_c, brightness=320.0, scan=1.0,
                        track=1.0, acq_datetime=dia + pd.Timedelta(hours=14.5),
                        satellite="Terra", instrument="MODIS", confidence=80,
                        version="6.1SP", bright_t31=295.0, frp=20.0, daynight="D", type=0))


def a_firms(filas):
    df = pd.DataFrame(filas)
    df["acq_date"] = df["acq_datetime"].dt.strftime("%Y-%m-%d")
    df["acq_time"] = df["acq_datetime"].dt.strftime("%H%M").astype(int)
    return df.drop(columns="acq_datetime")


from pathlib import Path
salida = Path(_args.salida)
salida.mkdir(parents=True, exist_ok=True)
a_firms(filas_m).to_csv(salida / "modis_sintetico.csv", index=False)
a_firms(filas_v).to_csv(salida / "viirs_sintetico.csv", index=False)
pd.DataFrame(verdad).to_csv(salida / "verdad_sintetica.csv", index=False)
consulta = dict(short_name="MYD14", bbox=C.BBOX, inicio=C.FECHA_INICIO, fin=C.FECHA_FIN)
(salida / "MYD14_granulos_sintetico.json").write_text(json.dumps({"consulta": consulta, "granulos": granulos}))
print(f"Gránulos: {len(granulos)} | MODIS: {len(filas_m)} filas | VIIRS: {len(filas_v)} píxeles | fuegos: {len(verdad)}")
