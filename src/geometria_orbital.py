"""
Geometría de observación de sensores de barrido (whiskbroom) en órbita polar.

Sustituye la estimación anterior del tamaño de píxel MODIS, que tomaba el
'scan' de la detección MODIS más cercana (y por tanto dependía de que MODIS
hubiera detectado algo). Ahora el tamaño de píxel en cualquier punto se
calcula a partir de la geometría orbital, sin usar detecciones.

1) Ángulo de barrido θ -> distancia en el terreno desde el nadir.
   Con R el radio terrestre, h la altura orbital y r = R + h, el ángulo
   central entre el nadir y el punto observado es γ = arcsin((r/R)·sin θ) − θ,
   así que la distancia en el terreno es

        D(θ) = R · [ arcsin((r/R)·sin θ) − θ ].

2) Tamaño del píxel. Con resolución angular Δθ = p/h (p = tamaño en el nadir):
        a lo largo del barrido:  s(θ) = D'(θ)·Δθ = R·[ (r/R)·cos θ / √(1 − (r/R)²·sin²θ) − 1 ]·p/h
        a lo largo de la traza:  t(θ) = L(θ)·Δθ,  con L(θ) = r·cos θ − √(R² − r²·sin²θ)
   (L es la distancia oblicua satélite–punto). En el nadir s = t = p.
   Para MODIS (h = 705 km, p = 1 km, θ_max = 55°): s = 4.83 km, t = 2.01 km,
   D = 1165 km, que son exactamente los límites que reporta FIRMS.

3) Rumbo de la traza en el terreno. Órbita heliosíncrona de inclinación i:
   en el marco inercial el rumbo β cumple sin β = cos i / cos φ; la rotación
   terrestre resta ω·R·cos φ a la componente este de la velocidad. La pasada
   diurna de Aqua y S-NPP es ascendente (hacia el norte); la nocturna, descendente.

4) Distancia transversal (cross-track) de un punto Q a la traza que pasa por
   P con rumbo α, sobre la esfera:
        d = R · arcsin( sin δ_PQ · sin(θ_PQ − α) ),
   con δ_PQ la distancia angular y θ_PQ el rumbo inicial de P a Q.

Validación con los datos reales (54 pasadas Aqua, Chiquitanía 2019): el
'track' predicho a partir del 'scan' coincide con el reportado por FIRMS con
error mediano de 0.02 km; el rumbo modelado ajusta la posición de las
detecciones con error mediano de 5 km, frente a 9.5 km suponiendo traza N–S.
"""
import numpy as np

R = 6371.0088          # km
OMEGA = 7.2921159e-5   # rad/s, rotación terrestre

SENSORES = {
    # h: altura orbital (km); p: tamaño de píxel en el nadir (km);
    # tmax: semiángulo de barrido (grados); i: inclinación; T: periodo (min)
    "MODIS": dict(h=705.0, p=1.0, tmax=55.0, i=98.2, T=98.8),
}


def modelo_pixel(theta, h, p):
    """Tamaño de píxel (scan, track) en km para un ángulo de barrido θ (rad)."""
    r = R + h
    s, c = np.sin(theta), np.cos(theta)
    raiz = np.sqrt(np.clip(1 - (r / R) ** 2 * s ** 2, 1e-12, None))
    dD = R * ((r / R) * c / raiz - 1)
    L = r * c - np.sqrt(np.clip(R ** 2 - r ** 2 * s ** 2, 0, None))
    return dD * p / h, L * p / h


def distancia_desde_theta(theta, h):
    r = R + h
    return R * (np.arcsin(np.clip((r / R) * np.sin(theta), -1, 1)) - theta)


def theta_desde_distancia(d_km, sensor="MODIS"):
    """Inversa numérica de D(θ). Devuelve NaN fuera de la franja."""
    S = SENSORES[sensor]
    th = np.linspace(0, np.radians(S["tmax"]), 5000)
    D = distancia_desde_theta(th, S["h"])
    d = np.abs(np.asarray(d_km, float))
    out = np.interp(d, D, th)
    return np.where(d <= D[-1], out, np.nan)


def rumbo_traza(lat, ascendente, sensor="MODIS"):
    """Rumbo α (rad, desde el norte, horario) de la traza en el terreno."""
    S = SENSORES[sensor]
    phi, i = np.radians(lat), np.radians(S["i"])
    v = 2 * np.pi * R / (S["T"] * 60)
    sb = np.clip(np.cos(i) / np.cos(phi), -1, 1)
    cb = np.sqrt(1 - sb ** 2)
    vn = np.where(ascendente, v * cb, -v * cb)
    ve = v * sb - OMEGA * R * np.cos(phi)
    return np.arctan2(ve, vn)


def distancia_transversal(lat_p, lon_p, alpha, lat_q, lon_q):
    """Distancia (km, con signo) de Q a la traza que pasa por P con rumbo α."""
    p1, l1 = np.radians(lat_p), np.radians(lon_p)
    p2, l2 = np.radians(lat_q), np.radians(lon_q)
    dl = l2 - l1
    a = np.sin((p2 - p1) / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    delta = 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))
    theta = np.arctan2(np.sin(dl) * np.cos(p2),
                       np.cos(p1) * np.sin(p2) - np.sin(p1) * np.cos(p2) * np.cos(dl))
    return R * np.arcsin(np.clip(np.sin(delta) * np.sin(theta - alpha), -1, 1))


def pixel_en_punto(lat_q, lon_q, lat_traza, lon_traza, ascendente, sensor="MODIS"):
    """
    Tamaño de píxel (scan, track) y distancia al nadir en el punto Q, dado un
    punto de la traza (p. ej. el centroide del gránulo) y el sentido de la pasada.
    """
    S = SENSORES[sensor]
    alpha = rumbo_traza(lat_traza, ascendente, sensor)
    d = distancia_transversal(lat_traza, lon_traza, alpha, lat_q, lon_q)
    th = theta_desde_distancia(d, sensor)
    scan, track = modelo_pixel(th, S["h"], S["p"])
    return scan, track, d


def punto_destino(lat, lon, rumbo, dist_km):
    """Punto a 'dist_km' desde (lat, lon) con rumbo inicial 'rumbo' (rad)."""
    p1, l1 = np.radians(lat), np.radians(lon)
    dr = dist_km / R
    p2 = np.arcsin(np.sin(p1) * np.cos(dr) + np.cos(p1) * np.sin(dr) * np.cos(rumbo))
    l2 = l1 + np.arctan2(np.sin(rumbo) * np.sin(dr) * np.cos(p1),
                         np.cos(dr) - np.sin(p1) * np.sin(p2))
    return np.degrees(p2), np.degrees(l2)
