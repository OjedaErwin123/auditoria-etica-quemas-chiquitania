"""
Geometría local.

Problema: lat/lon están en grados, pero las huellas de los píxeles (scan, track)
están en km. Hay que llevar Δlat y Δlon a km.

Sobre la esfera, un arco de meridiano mide R·Δφ (independiente de la latitud),
pero un arco de paralelo mide R·cos(φ)·Δλ: los paralelos se acortan hacia los
polos. En Santa Cruz (φ ≈ -17°), cos φ ≈ 0.956, así que 1° de longitud ≈ 106 km
y no 111 km.

Para pares cercanos (pocos km) basta la aproximación equirrectangular local
con φ = latitud media del par; el error frente a la distancia geodésica es
despreciable a esta escala (orden de 1e-4 relativo).
"""
import numpy as np

from config import R_TIERRA_KM


def delta_km(lat1, lon1, lat2, lon2):
    """Δx (este-oeste) y Δy (norte-sur) en km entre dos puntos (vectorizado)."""
    phi_m = np.radians((np.asarray(lat1) + np.asarray(lat2)) / 2.0)
    dx = R_TIERRA_KM * np.cos(phi_m) * np.radians(np.asarray(lon2) - np.asarray(lon1))
    dy = R_TIERRA_KM * np.radians(np.asarray(lat2) - np.asarray(lat1))
    return dx, dy


def a_plano_local(lat, lon, lat0, lon0):
    """
    Proyección a un plano tangente con origen (lat0, lon0). Solo se usa para
    BUSCAR candidatos con un KD-tree; la verificación exacta usa delta_km.
    Sobre un rectángulo de ~4° de latitud el factor cos φ varía ~2%,
    por eso el radio de búsqueda lleva un margen.
    """
    x = R_TIERRA_KM * np.cos(np.radians(lat0)) * np.radians(np.asarray(lon) - lon0)
    y = R_TIERRA_KM * np.radians(np.asarray(lat) - lat0)
    return np.column_stack([x, y])


def semidiagonal(scan, track):
    return 0.5 * np.sqrt(np.asarray(scan) ** 2 + np.asarray(track) ** 2)
