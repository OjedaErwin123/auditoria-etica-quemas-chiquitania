"""
PASO 8 — Dimensión territorial (grupo F de la revisión): ¿DÓNDE están los
fuegos que el sistema ve peor?

Cruza los eventos con la cobertura del suelo (ESA WorldCover 2020) y con los
municipios (GADM 4.1) y responde tres preguntas:

  F1. ¿Qué tipo de cobertura concentran los eventos de baja FRP (Q1)?
  F2. ¿La disparidad Q4 − Q1 persiste dentro de cada cobertura? ¿La cobertura
      cambia la detección a igual FRP y geometría? (logit con cobertura)
  F3. ¿Qué municipios quedan con menor detección, y cuánto de su diferencia se
      explica solo por la FRP de sus fuegos? (estandarización directa)

Lo que NO responde: quién produce cada fuego (tenencia, tipo de productor,
pueblo indígena). Cobertura y municipio son atributos del lugar, no de las
personas; inferir lo segundo desde lo primero es una falacia ecológica.

Uso: python ejecutar_territorio.py [--eventos RUTA] [--salida salidas]
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

import config as C
from src import inferencia as INF
from src import territorio as T

ap = argparse.ArgumentParser()
ap.add_argument("--eventos", default=None)
ap.add_argument("--salida", default=str(C.DIR_SALIDAS))
ap.add_argument("--wc-base", default=T.WC_BASE, help="carpeta o URL base de las teselas WorldCover")
ap.add_argument("--municipios", default=str(C.RAIZ / "datos" / "territorio" / "gadm41_BOL_3.json"))
ap.add_argument("--nboot", type=int, default=1000)
ap.add_argument("--min-mun", type=int, default=300, help="eventos mínimos para reportar un municipio")
args = ap.parse_args()
out = Path(args.salida); out.mkdir(parents=True, exist_ok=True)
ruta_ev = Path(args.eventos) if args.eventos else (
    out / "eventos_base.csv" if (out / "eventos_base.csv").exists() else C.RAIZ / "resultados" / "eventos_base.csv")
rng = np.random.default_rng(C.SEMILLA)

# ------------------------------------------------------------ atributos
ev = pd.read_csv(ruta_ev)
print("=" * 72)
print(f"Eventos: {len(ev)} ({ruta_ev})")
cache_wc = C.RAIZ / "datos" / "territorio" / "worldcover_2020_zona.npz"
clases, lat_max, lon_min, res = T.leer_cobertura(C.BBOX, base=args.wc_base, cache=cache_wc)
ev["wc"] = T.clase_en_puntos(clases, lat_max, lon_min, res, ev["lat"], ev["lon"])
ev["cobertura"] = ev["wc"].map(T.GRUPOS).fillna("Otros")
gj = T.cargar_municipios(args.municipios)
ev["departamento"], ev["provincia"], ev["municipio"] = T.municipio_en_puntos(gj, ev["lat"], ev["lon"], C.BBOX)
ev.to_csv(out / "eventos_territorio.csv", index=False)
print(f"Cobertura asignada: {(ev['wc'] > 0).mean():.1%} | municipio asignado: {(ev['municipio'] != '').mean():.1%}")

cortes = INF.cortes_frp(ev)
d = INF.preparar(ev, cortes)
for col in ("cobertura", "municipio", "departamento", "provincia"):
    d[col] = ev.loc[d.index, col]
tpr_q = d.groupby("q")["y"].mean()


def tpr_ic(sub, n_boot=args.nboot):
    """TPR con IC 95 % por bootstrap de días."""
    g = sub.groupby("dia")["y"].agg(["sum", "size"])
    s, n = g["sum"].to_numpy(), g["size"].to_numpy()
    idx = rng.integers(0, len(g), size=(n_boot, len(g)))
    b = s[idx].sum(1) / n[idx].sum(1)
    return sub["y"].mean(), *np.percentile(b, [2.5, 97.5])


# ------------------------------------------------------- F1 y F2: cobertura
filas = []
for cob, sub in d.groupby("cobertura"):
    if len(sub) < 200:
        continue
    t, lo, hi = tpr_ic(sub)
    fila = dict(cobertura=cob, n_eventos=len(sub), pct_eventos=len(sub) / len(d),
                frp_mediana=sub["frp_sum"].median(), pct_Q1=(sub["q"] == "Q1").mean(),
                pct_noche=(sub["daynight"] == "N").mean(), TPR=t, TPR_IC95_bajo=lo, TPR_IC95_alto=hi,
                TPR_esperada_por_FRP=float((sub["q"].value_counts(normalize=True) * tpr_q).sum()))
    if sub.groupby("q").size().reindex(INF.Q).fillna(0).min() >= 30:
        r = INF.resumen_bootstrap(INF.bootstrap(sub, "bidireccional", args.nboot, C.SEMILLA))
        c = INF.contraste(sub)
        fila.update(TPR_Q1=c["TPR_Q1"], TPR_Q4=c["TPR_Q4"], C=c["C"], C_IC95_bajo=r["C_IC95_bajo"],
                    C_IC95_alto=r["C_IC95_alto"], material=r["C_IC95_bajo"] > INF.DELTA_RELEVANCIA)
    filas.append(fila)
cob = pd.DataFrame(filas).sort_values("n_eventos", ascending=False)
cob.to_csv(out / "territorio_cobertura.csv", index=False)
comp = pd.crosstab(d["q"], d["cobertura"], normalize="index").reindex(INF.Q)
comp.to_csv(out / "territorio_composicion_cuartiles.csv")
print("\nF1. Cobertura de los eventos observables (WorldCover 2020) y detección:")
print(cob[["cobertura", "n_eventos", "pct_eventos", "frp_mediana", "pct_Q1", "pct_noche", "TPR",
           "TPR_IC95_bajo", "TPR_IC95_alto", "TPR_esperada_por_FRP"]].round(3).to_string(index=False))
print("\n    Composición de cada cuartil de FRP por cobertura (filas suman 1):")
print(comp.round(3).to_string())
print("\nF2. Contraste Q4 − Q1 dentro de cada cobertura (IC día × celda):")
print(cob.dropna(subset=["C"])[["cobertura", "TPR_Q1", "TPR_Q4", "C", "C_IC95_bajo", "C_IC95_alto", "material"]]
      .round(3).to_string(index=False))

import statsmodels.formula.api as smf
m = d.dropna(subset=["modis_scan_est"]).copy()
m["lfrp"] = np.log10(m["frp_sum"].clip(lower=0.1)); m["noche"] = (m["daynight"] == "N").astype(int)
m["dt10"] = m["dt_min"].abs() / 10
grandes = cob.loc[cob["n_eventos"] >= 500, "cobertura"].tolist()
m = m[m["cobertura"].isin(grandes)]
ref = "Bosque" if "Bosque" in grandes else grandes[0]
dummies = []
for k in grandes:
    if k != ref:
        nombre = "cob_" + k.split()[0].lower()
        m[nombre] = (m["cobertura"] == k).astype(int); dummies.append(nombre)
fit = smf.logit("y ~ lfrp + modis_scan_est + noche + dt10 + " + " + ".join(dummies), m).fit(
    disp=0, cov_type="cluster", cov_kwds={"groups": pd.factorize(m["dia"])[0]})
tab = pd.DataFrame({"OR": np.exp(fit.params), "IC95_bajo": np.exp(fit.conf_int()[0]),
                    "IC95_alto": np.exp(fit.conf_int()[1]), "p": fit.pvalues})
tab.to_csv(out / "territorio_logit.csv")
print(f"\n    Logit con cobertura (referencia: {ref}; n = {int(fit.nobs)}; EE agrupados por día):")
print(tab.round(3).to_string())

# ---------------------------------------------------------- F3: municipios
filas = []
for (dep, mun), sub in d[d["municipio"] != ""].groupby(["departamento", "municipio"]):
    if len(sub) < args.min_mun:
        continue
    t, lo, hi = tpr_ic(sub)
    esp = float((sub["q"].value_counts(normalize=True) * tpr_q).sum())
    filas.append(dict(departamento=dep, municipio=mun, n_eventos=len(sub), frp_mediana=sub["frp_sum"].median(),
                      pct_Q1=(sub["q"] == "Q1").mean(), pct_noche=(sub["daynight"] == "N").mean(),
                      pct_bosque=(sub["cobertura"] == "Bosque").mean(), TPR=t, TPR_IC95_bajo=lo, TPR_IC95_alto=hi,
                      TPR_esperada_por_FRP=esp, residuo=t - esp))
mun = pd.DataFrame(filas).sort_values("TPR")
mun.to_csv(out / "territorio_municipios.csv", index=False)
w = mun["n_eventos"]
r_esp = np.corrcoef(mun["TPR"], mun["TPR_esperada_por_FRP"])[0, 1]
from scipy.stats import spearmanr
rho = spearmanr(mun["frp_mediana"], mun["TPR"])
print(f"\nF3. Municipios con ≥ {args.min_mun} eventos observables: {len(mun)} "
      f"(cubren el {w.sum() / len(d):.0%} de los eventos)")
print(mun[["departamento", "municipio", "n_eventos", "frp_mediana", "pct_Q1", "TPR", "TPR_IC95_bajo",
           "TPR_IC95_alto", "TPR_esperada_por_FRP", "residuo"]].round(3).to_string(index=False))
print(f"\n    Rango de TPR municipal: {mun['TPR'].min():.3f}–{mun['TPR'].max():.3f}")
print(f"    Correlación TPR observada vs. esperada solo por la FRP de sus fuegos: r = {r_esp:.2f} "
      f"(r² = {r_esp ** 2:.2f})")
print(f"    Spearman(FRP mediana, TPR) entre municipios: ρ = {rho.statistic:.2f} (p = {rho.pvalue:.3g})")
resumen = dict(n_eventos=len(ev), n_observables=len(d), pct_cobertura_asignada=float((ev["wc"] > 0).mean()),
               pct_municipio_asignado=float((ev["municipio"] != "").mean()), n_municipios=len(mun),
               tpr_municipal_min=float(mun["TPR"].min()), tpr_municipal_max=float(mun["TPR"].max()),
               r_obs_esperada=float(r_esp), spearman_frp_tpr=float(rho.statistic), spearman_p=float(rho.pvalue))
(out / "territorio_resumen.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False))

# --------------------------------------------------------------- figura
T.figura(cob, mun, out / "territorio.png", args.min_mun)
print(f"\nFigura: {out / 'territorio.png'}")
print("Lectura: cobertura y municipio describen el LUGAR de los fuegos, no a las personas que los producen.")
print("=" * 72)
