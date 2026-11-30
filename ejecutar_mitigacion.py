"""
PASO 6 — Mitigación medida: corrección por ponderación inversa de la
probabilidad de detección (IPW).

Problema que mitiga: si el Estado asigna recursos (brigadas, inspecciones,
ayuda) en proporción a los fuegos que DETECTA el sistema, sobrerrepresenta los
fuegos grandes y subrepresenta los pequeños. La distorsión se mide con la
distancia de variación total (DVT) entre la distribución real de eventos por
cuartil de FRP y la distribución vista por el sistema:

    DVT = ½ Σ_g |p̂_g − p_g|        (0 = idéntica, 1 = disjunta)

Mitigación: cada detección se pondera por 1/P̂(detección | FRP, scan, noche),
con P̂ estimada por regresión logística en un periodo de calibración.
Validación honesta: se ajusta en la mitad de los días y se evalúa en la otra
mitad (50 particiones aleatorias × 2 sentidos).

Entrada:  salidas/eventos_base.csv
Salidas:  salidas/mitigacion_cv.csv, salidas/mitigacion_resumen.csv
"""
import argparse
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

ap = argparse.ArgumentParser()
ap.add_argument("--salida", default="salidas")
ap.add_argument("--reps", type=int, default=50)
args = ap.parse_args()
out = Path(args.salida)

ev = pd.read_csv(out / "eventos_base.csv")
o = ev[ev["observable"]].dropna(subset=["modis_scan_est"]).copy()
o["y"] = o["detectado"].astype(int)
o["lfrp"] = np.log10(o["frp_sum"].clip(lower=0.1))
o["noche"] = (o["daynight"] == "N").astype(int)
cortes = np.quantile(o["frp_sum"], [.25, .5, .75])
o["q"] = pd.cut(o["frp_sum"], [-np.inf, *cortes, np.inf], labels=["Q1", "Q2", "Q3", "Q4"])

dias = np.array(sorted(o["fecha"].unique().tolist()))
rng = np.random.default_rng(0)
filas = []
for _ in range(args.reps):
    A = set(rng.permutation(dias)[: len(dias) // 2])
    for en_A in (True, False):
        tr = o[o["fecha"].isin(A) == en_A]
        te = o[o["fecha"].isin(A) != en_A]
        m = smf.logit("y ~ lfrp + modis_scan_est + noche", tr).fit(disp=0)
        p = m.predict(te).clip(lower=0.02)          # recorte: evita pesos explosivos
        det = te[te["y"] == 1]
        w = 1 / p[te["y"] == 1]
        est = det.assign(w=w).groupby("q", observed=True)["w"].sum()
        sh_real = te["q"].value_counts(normalize=True).sort_index()
        sh_mod = det["q"].value_counts(normalize=True).sort_index()
        sh_ipw = est / est.sum()
        fila = dict(DVT_sin_correccion=(sh_mod - sh_real).abs().sum() / 2,
                    DVT_con_IPW=(sh_ipw - sh_real).abs().sum() / 2,
                    total_estimado_sobre_real=est.sum() / len(te))
        for g in sh_real.index:
            fila[f"real_{g}"] = sh_real[g]
            fila[f"MODIS_{g}"] = sh_mod[g]
            fila[f"IPW_{g}"] = sh_ipw[g]
        filas.append(fila)

R = pd.DataFrame(filas)
R.to_csv(out / "mitigacion_cv.csv", index=False)
res = pd.DataFrame({"media": R.mean(), "IC95_bajo": R.quantile(.025), "IC95_alto": R.quantile(.975)})
res.to_csv(out / "mitigacion_resumen.csv")
print(res.round(3).to_string())
red = 1 - R["DVT_con_IPW"].mean() / R["DVT_sin_correccion"].mean()
print(f"\nReducción de la distorsión (DVT): {red:.0%}")
