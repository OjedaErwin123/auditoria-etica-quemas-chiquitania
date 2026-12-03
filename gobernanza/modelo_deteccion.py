"""
Curva de detección del sistema con incertidumbre, empaquetada para usarla en
la ficha de cada alerta.

    logit P(Ŷ=1) = β0 + β1·log10(FRP) + β2·scan_M + β3·noche + β4·|Δt|/10

(el mismo modelo de ejecutar_diagnosticos.py); las predicciones se evalúan
con Δt = 0, es decir, para el instante de la pasada.

Se ajusta sobre los eventos observables (FRP medida por VIIRS) con errores
estándar agrupados por día. La incertidumbre de una predicción se obtiene por
el método delta sobre la escala logit:  Var(η̂) = xᵀ Σ x.

Importante: la FRP del modelo es la del evento VIIRS. La ficha NO aplica el
modelo a la FRP de la detección MODIS (otra escala y otro sesgo); lo usa para
decir qué fuegos se perderían con la geometría de esa pasada.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

Z975 = 1.959964


def ajustar(eventos: pd.DataFrame) -> dict:
    import statsmodels.formula.api as smf
    o = eventos[eventos["observable"].astype(bool)].dropna(subset=["modis_scan_est"]).copy()
    o["y"] = o["detectado"].astype(bool).astype(int)
    o["lfrp"] = np.log10(o["frp_sum"].clip(lower=0.1))
    o["noche"] = (o["daynight"] == "N").astype(int)
    o["dt10"] = o["dt_min"].abs() / 10
    grupos = pd.factorize(o["fecha"])[0]
    m = smf.logit("y ~ lfrp + modis_scan_est + noche + dt10", o).fit(
        disp=0, cov_type="cluster", cov_kwds={"groups": grupos})
    nombres = ["Intercept", "lfrp", "modis_scan_est", "noche", "dt10"]
    return dict(
        version="1.0",
        formula="logit P = b0 + b1*log10(FRP_VIIRS) + b2*scan_MODIS_km + b3*noche + b4*|dt|/10; predicciones con dt = 0",
        coef=[float(m.params[n]) for n in nombres],
        cov=m.cov_params().loc[nombres, nombres].to_numpy().tolist(),
        n=int(m.nobs), n_dias=int(len(np.unique(grupos))),
        rango_scan_km=[float(o["modis_scan_est"].min()), float(o["modis_scan_est"].max())],
        rango_frp_MW=[float(o["frp_sum"].quantile(.01)), float(o["frp_sum"].quantile(.99))],
        periodo=[str(o["fecha"].min()), str(o["fecha"].max())],
    )


def guardar(modelo: dict, ruta: Path, fuente: Path | None = None):
    if fuente is not None and Path(fuente).exists():
        modelo["sha256_datos"] = hashlib.sha256(Path(fuente).read_bytes()).hexdigest()
    Path(ruta).write_text(json.dumps(modelo, indent=2, ensure_ascii=False))


def cargar(ruta: Path) -> dict:
    return json.loads(Path(ruta).read_text())


def _x(frp, scan, noche):
    frp, scan, noche = np.broadcast_arrays(np.asarray(frp, float), np.asarray(scan, float),
                                           np.asarray(noche, float))
    return np.stack([np.ones_like(frp), np.log10(np.clip(frp, 0.1, None)), scan, noche, np.zeros_like(frp)], -1)


def prob_deteccion(modelo, frp, scan, noche):
    """P(detección) con IC 95 % (método delta en escala logit). Devuelve (p, bajo, alto)."""
    b = np.asarray(modelo["coef"]); S = np.asarray(modelo["cov"])
    X = _x(frp, scan, noche)
    eta = X @ b
    se = np.sqrt(np.einsum("...i,ij,...j->...", X, S, X))
    f = lambda z: 1 / (1 + np.exp(-z))
    return f(eta), f(eta - Z975 * se), f(eta + Z975 * se)


def frp50(modelo, scan, noche, n_sim=4000, semilla=0):
    """FRP con P = 0.5 en esa geometría, con IC 95 % por simulación de los coeficientes."""
    b = np.asarray(modelo["coef"]); S = np.asarray(modelo["cov"])
    punto = 10 ** (-(b[0] + b[2] * scan + b[3] * noche) / b[1])
    B = np.random.default_rng(semilla).multivariate_normal(b, S, size=n_sim)
    sim = 10 ** (-(B[:, 0] + B[:, 2] * scan + B[:, 3] * noche) / B[:, 1])
    return float(punto), float(np.percentile(sim, 2.5)), float(np.percentile(sim, 97.5))


def fuera_de_rango(modelo, scan):
    lo, hi = modelo["rango_scan_km"]
    return not (lo <= scan <= hi)
