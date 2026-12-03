"""
Pruebas del instrumento de medición (grupo G de la revisión).

Cubren las piezas de las que depende la cifra principal del informe:
geometría orbital, formación de eventos, pareo de pasadas, cortes de FRP,
estimador C, bootstrap y permutación, y una corrida de punta a punta con
datos sintéticos de sesgo conocido.

Ejecutar:  python -m pytest -q
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))

import config as C  # noqa: E402
from src import inferencia as INF  # noqa: E402
from src.emparejamiento import parear_mutuo  # noqa: E402
from src.eventos import formar_eventos  # noqa: E402
from src.geometria_orbital import (distancia_desde_theta, modelo_pixel,  # noqa: E402
                                   theta_desde_distancia)


# ------------------------------------------------------------ geometría orbital
def test_pixel_nadir_igual_a_resolucion_nominal():
    s, t = modelo_pixel(0.0, 705.0, 1.0)
    assert s == pytest.approx(1.0, abs=1e-9)
    assert t == pytest.approx(1.0, abs=1e-9)


def test_pixel_borde_coincide_con_limites_firms():
    """FIRMS documenta para MODIS ~4,8 km × 2,0 km en el borde y semifranja ~1165 km."""
    th = np.radians(55.0)
    s, t = modelo_pixel(th, 705.0, 1.0)
    assert s == pytest.approx(4.83, abs=0.02)
    assert t == pytest.approx(2.01, abs=0.02)
    assert distancia_desde_theta(th, 705.0) == pytest.approx(1165, abs=5)


def test_theta_distancia_es_inversa():
    for d in [0.0, 100.0, 500.0, 1000.0]:
        th = theta_desde_distancia(d)
        assert distancia_desde_theta(th, 705.0) == pytest.approx(d, abs=1e-3)  # inversión numérica: < 1 m


# ------------------------------------------------------------ eventos
def test_eventos_agrupa_por_distancia_y_no_mezcla_pasadas():
    # dos píxeles a ~0,5 km en la pasada A, uno lejano en A, uno en B en el mismo lugar
    v = pd.DataFrame({
        "pasada": ["A", "A", "A", "B"],
        "latitude": [-17.0, -17.0045, -16.0, -17.0],
        "longitude": [-60.0, -60.0, -60.0, -60.0],
    })
    out = formar_eventos(v, eps_km=1.0)
    ev = out["evento"].to_numpy()
    assert ev[0] == ev[1]           # vecinos → mismo evento
    assert ev[2] != ev[0]           # lejano → otro evento
    assert ev[3] not in ev[:3]      # otra pasada → otro evento aunque coincida en lugar
    assert len(set(ev)) == 3


# ------------------------------------------------------------ pareo de pasadas
def test_pareo_mutuo_es_uno_a_uno_y_respeta_dt():
    t0 = pd.Timestamp("2019-08-01 18:00")
    tv = pd.Series([t0, t0 + pd.Timedelta(minutes=5), t0 + pd.Timedelta(hours=3)],
                   index=["v1", "v2", "v3"])
    tm = pd.Series([t0 + pd.Timedelta(minutes=2)], index=["m1"])
    p = parear_mutuo(tv, tm, dt_max_min=20)
    assert len(p) == 1                      # una órbita no se reutiliza
    assert p.iloc[0]["pasada_v"] == "v1"    # el vecino mutuo más cercano
    assert abs(p.iloc[0]["dt_min"]) <= 20


# ------------------------------------------------------------ inferencia
def _datos_juguete(n=4000, semilla=0, efecto=True):
    rng = np.random.default_rng(semilla)
    frp = np.exp(rng.normal(2.0, 1.2, n))
    p = 1 / (1 + np.exp(-(-1.0 + (1.2 if efecto else 0.0) * np.log10(frp))))
    return pd.DataFrame({
        "frp_sum": frp,
        "detectado": rng.random(n) < p,
        "observable": True,
        "lat": rng.uniform(-19, -15, n),
        "lon": rng.uniform(-62.5, -58, n),
        "fecha": pd.to_datetime("2019-07-01") + pd.to_timedelta(rng.integers(0, 60, n), "D"),
        "pasada": rng.integers(0, 120, n).astype(str),
    })


def test_cortes_y_cuartiles_equilibrados():
    ev = _datos_juguete()
    cortes = INF.cortes_frp(ev)
    assert cortes == sorted(cortes)
    q = INF.asignar_cuartil(ev["frp_sum"], cortes)
    frac = q.value_counts(normalize=True)
    assert set(frac.index) == set(INF.Q)
    assert frac.between(0.23, 0.27).all()


def test_contraste_es_diferencia_de_tpr():
    ev = _datos_juguete()
    d = INF.preparar(ev, INF.cortes_frp(ev))
    r = INF.contraste(d)
    tpr = d.groupby("q")["y"].mean()
    assert r["C"] == pytest.approx(tpr["Q4"] - tpr["Q1"])
    assert r["razon"] == pytest.approx(tpr["Q4"] / tpr["Q1"])


def test_bootstrap_reproducible_con_semilla():
    ev = _datos_juguete()
    d = INF.preparar(ev, INF.cortes_frp(ev))
    a = INF.bootstrap(d, "bidireccional", n_boot=50, semilla=11)
    b = INF.bootstrap(d, "bidireccional", n_boot=50, semilla=11)
    np.testing.assert_allclose(np.asarray(a), np.asarray(b))


def test_permutacion_no_rechaza_sin_efecto():
    ev = _datos_juguete(efecto=False, semilla=4)
    d = INF.preparar(ev, INF.cortes_frp(ev))
    r = INF.permutacion(d, n_perm=300, semilla=0)
    assert 0 < r["p_valor"] <= 1
    assert r["p_valor"] > 0.01


# ------------------------------------------------------------ punta a punta
@pytest.mark.lento
def test_punta_a_punta_sintetico_recupera_sesgo(tmp_path):
    """El pipeline completo debe recuperar el sesgo plantado (C > 0 y monótono)."""
    subprocess.run([sys.executable, str(RAIZ / "generar_sinteticos.py"),
                    "--semilla", "3", "--salida", str(tmp_path)],
                   check=True, cwd=RAIZ, capture_output=True)
    from src import cobertura as COB
    from src import pipeline as P
    m, v = P.cargar(tmp_path / "modis_sintetico.csv", tmp_path / "viirs_sintetico.csv")
    g = COB.cargar_granulos(tmp_path / "MYD14_granulos_sintetico.json")
    ev, _, _ = P.correr(m, v, C.BASE, granulos=g)
    d = INF.preparar(ev, INF.cortes_frp(ev))
    r = INF.contraste(d)
    assert len(d) > 1000
    assert r["C"] > INF.DELTA_RELEVANCIA
    assert r["monotono"]
