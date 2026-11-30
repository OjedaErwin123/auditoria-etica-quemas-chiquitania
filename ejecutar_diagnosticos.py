"""
PASO 5 — Diagnósticos de validez y modelo explicativo.

Responde a las amenazas a la validez detectadas en el EDA y produce la
evidencia para la sección de explicabilidad del informe.

  D1. Supuesto A3: ¿los eventos excluidos (sin pasada MODIS pareada) son
      distintos de los incluidos? Cota de PEOR CASO: tratarlos como
      observables y no detectados.
  D2. Desfase temporal: ¿la TPR cae con |Δt|? Δ_EO restringido a |Δt| ≤ 20 min.
  D3. Confusión día/noche: los eventos nocturnos tienen FRP mucho menor.
      ¿El gradiente por FRP persiste dentro de día y dentro de noche?
  D4. Modelo logístico (errores agrupados por día):
        logit P(Ŷ=1) = β0 + β1·log10(FRP) + β2·scan_MODIS + β3·noche + β4·|Δt|/10
      y el umbral FRP50: la FRP a la que el sistema detecta con prob. 0.5.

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

ap = argparse.ArgumentParser()
ap.add_argument("--salida", default="salidas")
args = ap.parse_args()
out = Path(args.salida)

ev = pd.read_csv(out / "eventos_base.csv")
obs = ev[ev["observable"]].copy()
print(f"Eventos: {len(ev)} | observables: {len(obs)}")

# ---------------------------------------------------------------- D1
print("\n" + "=" * 64 + "\nD1. SUPUESTO A3 — ¿los excluidos son distintos?")
sinpar = ev["pasada_m"].isna()
filas = []
for nombre, m in (("sin pasada MODIS pareada", sinpar),
                  ("pareado, sin MODIS cerca", ~sinpar & ~ev["observable"]),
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
cota = pd.DataFrame({"TPR_base": base, "TPR_peor_caso_A3": peor})
cota.loc["Δ_EO"] = cota.max() - cota.min()
cota.loc["razón Q4/Q1"] = cota.loc["Q4"] / cota.loc["Q1"]
print("\nCota de peor caso (excluidos tratados como no detectados):")
print(cota.round(3).to_string())

# ---------------------------------------------------------------- D2
print("\n" + "=" * 64 + "\nD2. DESFASE TEMPORAL Aqua – S-NPP")
obs["abs_dt"] = obs["dt_min"].abs()
obs["bin_dt"] = pd.cut(obs["abs_dt"], [0, 10, 20, 30, 40, 50], include_lowest=True).astype(str)
d2 = obs.groupby("bin_dt").agg(n=("detectado", "size"), TPR=("detectado", "mean"),
                                frp_mediana=("frp_sum", "median"))
print(d2.round(3).to_string())
r20 = obs[obs["abs_dt"] <= 20].groupby("grupo_frp")["detectado"].mean()
print(f"Restringido a |Δt| ≤ 20 min: Δ_EO = {r20.max() - r20.min():.3f} "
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
    print(f"  Δ_EO dentro de {'día' if dn == 'D' else 'noche'}: {col.max() - col.min():.3f}")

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
umbral = []
for noche in (0, 1):
    for scan in (1.0, 2.0, 3.5):
        lf = -(b["Intercept"] + b["modis_scan_est"] * scan + b["noche"] * noche + b["dt10"] * 1) / b["lfrp"]
        umbral.append(dict(momento="noche" if noche else "día", scan_km=scan, FRP50_MW=10 ** lf))
d4u = pd.DataFrame(umbral)
print("\nUmbral FRP50 (FRP a la que P(detección) = 0.5):")
print(d4u.round(1).to_string(index=False))
pct = obs["frp_sum"].quantile([.25, .5, .75, .9])
print("Percentiles de FRP de los eventos:", pct.round(1).to_dict())
print(f"Fracción de eventos por debajo del FRP50 en la MEJOR condición (día, nadir): "
      f"{(obs['frp_sum'] < d4u.iloc[0]['FRP50_MW']).mean():.1%}")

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
        + b["noche"] * (dn == "N") + b["dt10"] * 1
    ax[0].plot(xs, 1 / (1 + np.exp(-z)), "-", color=color, label=f"{et}: modelo")
ax[0].axvline(obs["frp_sum"].median(), color="gray", ls="--", lw=1)
ax[0].text(obs["frp_sum"].median() * 1.1, 0.92, "FRP mediana\nde los eventos", color="gray", fontsize=9)
ax[0].set(xscale="log", xlabel="FRP del evento (MW, escala log)", ylabel="P(MODIS detecta)",
          title="Curva de detección del sistema", ylim=(0, 1))
ax[0].legend(fontsize=9)

for scan, color in zip((1.0, 2.0, 3.5), ("#1b9e77", "#7570b3", "#d95f02")):
    z = b["Intercept"] + b["lfrp"] * np.log10(xs) + b["modis_scan_est"] * scan + b["dt10"] * 1
    ax[1].plot(xs, 1 / (1 + np.exp(-z)), color=color, label=f"píxel MODIS {scan} km")
ax[1].axhline(.5, color="gray", lw=.8, ls=":")
ax[1].set(xscale="log", xlabel="FRP del evento (MW, escala log)", ylabel="P(MODIS detecta)",
          title="Efecto de la geometría del sensor (día)", ylim=(0, 1))
ax[1].legend(fontsize=9)
fig.tight_layout()
fig.savefig(out / "diagnosticos.png", dpi=130)
print(f"\nFigura: {out / 'diagnosticos.png'}")
