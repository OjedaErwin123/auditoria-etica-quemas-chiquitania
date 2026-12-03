"""
PASO 5 — Diagnósticos de validez y modelo explicativo.

Responde a las amenazas a la validez detectadas en el EDA y produce la
evidencia para la sección de explicabilidad del informe.

  D1. Observabilidad: ¿los eventos sin cobertura MODIS (sin órbita pareada o
      fuera de la huella MYD14) son distintos de los analizados? TPR operativa
      (los no observables cuentan como no detectados).
  D2. Desfase temporal: ¿la TPR cambia con |Δt|? Contraste Q4−Q1 con |Δt| ≤ 20 min
      (el efecto de Δt ajustado por FRP lo da el logit de D4).
  D3. Confusión día/noche: los eventos nocturnos tienen FRP mucho menor.
      ¿El gradiente por FRP persiste dentro de día y dentro de noche?
  D4. Modelo logístico (errores agrupados por día):
        logit P(Ŷ=1) = β0 + β1·log10(FRP) + β2·scan_MODIS + β3·noche + β4·|Δt|/10
      y el umbral FRP50 (Δt = 0) con IC95 por bootstrap de días.

Entrada:  salidas/eventos_base.csv (generado por ejecutar_auditoria.py)
Salidas:  salidas/diag_*.csv, salidas/diagnosticos.png
"""
import argparse
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf

from src import inferencia as INF

ap = argparse.ArgumentParser()
ap.add_argument("--salida", default="salidas")
ap.add_argument("--nboot", type=int, default=500)
args = ap.parse_args()
out = Path(args.salida)

ev = pd.read_csv(out / "eventos_base.csv")
obs = ev[ev["observable"]].copy()
print(f"Eventos: {len(ev)} | observables: {len(obs)}")

# ---------------------------------------------------------------- D1
print("\n" + "=" * 64 + "\nD1. OBSERVABILIDAD — ¿los eventos sin cobertura MODIS son distintos de los analizados?")
sinpar = (ev["orbita"] if "orbita" in ev.columns else ev["pasada_m"]).isna()
filas = []
for nombre, m in (("VIIRS sin órbita Aqua pareada", sinpar),
                  ("órbita pareada, fuera de la huella MYD14", ~sinpar & ~ev["observable"]),
                  ("observable (analizado)", ev["observable"])):
    filas.append(dict(grupo=nombre, n=int(m.sum()),
                      frp_mediana=ev.loc[m, "frp_sum"].median(),
                      viirs_scan_mediana=ev.loc[m, "viirs_scan_media"].median(),
                      frac_noche=(ev.loc[m, "daynight"] == "N").mean()))
d1 = pd.DataFrame(filas)
print(d1.round(3).to_string(index=False))

cortes = np.quantile(obs["frp_sum"], [.25, .5, .75])
ev["q"] = pd.cut(ev["frp_sum"], [-np.inf, *cortes, np.inf], labels=["Q1", "Q2", "Q3", "Q4"])
base = ev[ev["observable"]].groupby("q", observed=True)["detectado"].mean()
peor = ev.groupby("q", observed=True)["detectado"].mean()   # excluidos = no detectados
cota = pd.DataFrame({"TPR_base": base, "TPR_operativa": peor})
cota.loc["Q4−Q1"] = cota.loc["Q4"] - cota.loc["Q1"]
cota.loc["razón Q4/Q1"] = cota.loc["Q4"] / cota.loc["Q1"]
print("\nTPR operativa: todos los eventos, los no observables cuentan como no detectados\n"
      "(con cobertura real ningún evento fuera de huella fue detectado, así que esto es\n"
      " cobertura × TPR condicional, no una cota de sesgo):")
print(cota.round(3).to_string())

# ---------------------------------------------------------------- D2
print("\n" + "=" * 64 + "\nD2. DESFASE TEMPORAL Aqua – S-NPP")
obs["abs_dt"] = obs["dt_min"].abs()
obs["bin_dt"] = pd.cut(obs["abs_dt"], [0, 10, 20, 30, 40, 50], include_lowest=True).astype(str)
d2 = obs.groupby("bin_dt").agg(n=("detectado", "size"), TPR=("detectado", "mean"),
                                frp_mediana=("frp_sum", "median"))
print(d2.round(3).to_string())
r20 = obs[obs["abs_dt"] <= 20].groupby("grupo_frp")["detectado"].mean()
print(f"Restringido a |Δt| ≤ 20 min: Q4−Q1 = {r20.iloc[-1] - r20.iloc[0]:.3f} "
      f"(n = {(obs['abs_dt'] <= 20).sum()})")

# ---------------------------------------------------------------- D3
print("\n" + "=" * 64 + "\nD3. CONFUSIÓN DÍA/NOCHE")
d3 = obs.pivot_table(index="grupo_frp", columns="daynight", values="detectado",
                     aggfunc=["mean", "size"])
d3.columns = [f"{a}_{b}" for a, b in d3.columns]
print(d3.round(3).to_string())
print("FRP mediana:", obs.groupby("daynight")["frp_sum"].median().round(2).to_dict())
for dn in ("D", "N"):
    col = d3[f"mean_{dn}"]
    print(f"  Q4−Q1 dentro de {'día' if dn == 'D' else 'noche'}: {col.iloc[-1] - col.iloc[0]:.3f}")

# ---------------------------------------------------------------- D4
print("\n" + "=" * 64 + "\nD4. MODELO EXPLICATIVO (logit, EE agrupados por día)")
m = obs.dropna(subset=["modis_scan_est"]).copy()
m["y"] = m["detectado"].astype(int)
m["lfrp"] = np.log10(m["frp_sum"].clip(lower=0.1))
m["noche"] = (m["daynight"] == "N").astype(int)
m["dt10"] = m["dt_min"].abs() / 10
grupos = m["fecha"].astype("category").cat.codes
fit = smf.logit("y ~ lfrp + modis_scan_est + noche + dt10", m).fit(
    disp=0, cov_type="cluster", cov_kwds={"groups": grupos})
tabla = fit.summary2().tables[1]
tabla["OR"] = np.exp(fit.params)
tabla["OR_IC_bajo"] = np.exp(tabla["[0.025"])
tabla["OR_IC_alto"] = np.exp(tabla["0.975]"])
print(tabla.round(3).to_string())
print("Lectura: OR de lfrp = cuánto se multiplican las odds de detección cuando la FRP se multiplica ×10.")

b = fit.params
print(f"Desfase |Δt| ajustado por FRP, geometría y noche: OR por 10 min = {np.exp(b['dt10']):.3f} "
      f"(p = {fit.pvalues['dt10']:.3f}). El aumento bruto de TPR a 40–50 min es compatible con la FRP mayor de ese tramo, no con un efecto del desfase.")
d_inf = INF.preparar(ev, list(np.quantile(obs["frp_sum"], [.25, .5, .75])))
d4u, extra = INF.frp50(d_inf, n_boot=args.nboot, semilla=42)
print("\nUmbral FRP50 (FRP a la que P(detección) = 0.5), evaluado con Δt = 0, IC95 bootstrap por días:")
print(d4u.round(1).to_string(index=False))
pct = obs["frp_sum"].quantile([.25, .5, .75, .9])
print("Percentiles de FRP de los eventos:", pct.round(1).to_dict())
print(f"Fracción de eventos por debajo del FRP50 en la MEJOR condición (día, nadir): "
      f"{extra['frac_eventos_bajo_FRP50_dia_nadir']:.1%}")

# ---------------------------------------------------------------- guardar
d1.to_csv(out / "diag_A3_comparacion.csv", index=False)
cota.to_csv(out / "diag_A3_cota.csv")
d2.to_csv(out / "diag_dt.csv")
d3.to_csv(out / "diag_dianoche.csv")
tabla.to_csv(out / "diag_logit.csv")
d4u.to_csv(out / "diag_FRP50.csv", index=False)

# ---------------------------------------------------------------- figura
fig, ax = plt.subplots(1, 2, figsize=(13, 5))
bins = np.logspace(-0.5, 3.5, 25)
centros = np.sqrt(bins[:-1] * bins[1:])
xs = np.logspace(-0.5, 3.5, 200)
for (dn, et), color in zip((("D", "día"), ("N", "noche")), ("#d95f02", "#1b9e77")):
    sub = obs[obs["daynight"] == dn]
    g = pd.cut(sub["frp_sum"], bins)
    t = sub.groupby(g, observed=False)["detectado"].agg(["mean", "size"])
    ok = t["size"] >= 30
    ax[0].plot(centros[ok.to_numpy()], t.loc[ok, "mean"], "o", color=color, alpha=.8,
               label=f"{et}: observado")
    z = b["Intercept"] + b["lfrp"] * np.log10(xs) + b["modis_scan_est"] * sub["modis_scan_est"].median() \
        + b["noche"] * (dn == "N")
    ax[0].plot(xs, 1 / (1 + np.exp(-z)), "-", color=color, label=f"{et}: modelo")
ax[0].axvline(obs["frp_sum"].median(), color="gray", ls="--", lw=1)
ax[0].text(obs["frp_sum"].median() * 1.1, 0.92, "FRP mediana\nde los eventos", color="gray", fontsize=9)
ax[0].set(xscale="log", xlabel="FRP del evento (MW, escala log)", ylabel="P(MODIS detecta)",
          title="Curva de detección del sistema", ylim=(0, 1))
ax[0].legend(fontsize=9)

for scan, color in zip((1.0, 2.0, 3.5), ("#1b9e77", "#7570b3", "#d95f02")):
    z = b["Intercept"] + b["lfrp"] * np.log10(xs) + b["modis_scan_est"] * scan
    ax[1].plot(xs, 1 / (1 + np.exp(-z)), color=color, label=f"píxel MODIS {scan} km")
ax[1].axhline(.5, color="gray", lw=.8, ls=":")
ax[1].set(xscale="log", xlabel="FRP del evento (MW, escala log)", ylabel="P(MODIS detecta)",
          title="Efecto de la geometría del sensor (día)", ylim=(0, 1))
ax[1].legend(fontsize=9)
fig.tight_layout()
fig.savefig(out / "diagnosticos.png", dpi=130)
print(f"\nFigura: {out / 'diagnosticos.png'}")
