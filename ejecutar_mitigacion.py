"""
PASO 6 — Corrección por ponderación inversa (IPW) como DIAGNÓSTICO RETROSPECTIVO
(grupo C de la revisión).

Qué mide
--------
Si se reparten recursos (brigadas, inspecciones) en proporción a los fuegos que
DETECTA el sistema, los fuegos grandes quedan sobrerrepresentados. La
distorsión se mide con la distancia de variación total entre la distribución
real de eventos por cuartil de FRP y la que ve el sistema:

    DVT = ½ Σ_g |p̂_g − p_g|        (0 = idéntica, 1 = disjunta)

IPW: cada detección pesa w = 1 / P̂(detección | FRP, scan, noche), y la suma de
pesos por cuartil estima cuántos eventos hubo realmente (Horvitz-Thompson).

Por qué es solo retrospectivo (no una mitigación desplegable)
------------------------------------------------------------
1. P̂ se ajusta con etiquetas de la referencia VIIRS: hace falta saber qué
   fuegos NO detectó MODIS. En operación esas etiquetas no existen; si existieran,
   la mitigación real sería usar VIIRS (o fusionar sensores), no reponderar MODIS.
2. El peso usa la FRP del evento VIIRS. Un sistema solo-MODIS tendría la FRP de
   MODIS, y solo para lo que detectó.
Por eso aquí la IPW responde una pregunta de auditoría: ¿cuánto de la
distorsión es recuperable conociendo la curva de detección, y con qué costo
en varianza? No es una propuesta de despliegue.

Validación (fijada antes de correr)
-----------------------------------
- Partición TEMPORAL hacia adelante: el modelo solo ve el pasado.
    principal:  ajusta jul–ago  → evalúa sep–oct
    encadenada: ≤jul → ago, ≤ago → sep, ≤sep → oct
- Calibración en el periodo de prueba: AUC, Brier y Brier skill, intercepto y
  pendiente de calibración, tabla por deciles, y P̂ media vs. observada en Q1
  (los pesos de Q1 son los más grandes, ahí un error de calibración pesa más).
- Pesos: mediana, p95, máximo y tamaño efectivo de Kish ESS = (Σw)² / Σw²,
  total y por cuartil.
- Truncamiento: P̂ recortada en {0.005, 0.01, 0.02, 0.05, 0.10}. Recortar baja la
  varianza pero sesga hacia abajo el conteo de Q1: se reporta el compromiso.
- IC95: bootstrap por días (se remuestrean días de ajuste y de prueba y se
  REAJUSTA el modelo en cada réplica, así el IC incluye la incertidumbre de P̂).

Entrada:  salidas/eventos_base.csv
Salidas:  salidas/mitigacion_*.csv, salidas/mitigacion_calibracion.png
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.api as sm

from src import inferencia as INF

ap = argparse.ArgumentParser()
ap.add_argument("--salida", default="salidas")
ap.add_argument("--nboot", type=int, default=500)
ap.add_argument("--recorte", type=float, default=0.02, help="P̂ mínima de la configuración principal")
args = ap.parse_args()
out = Path(args.salida)
Q = INF.Q
RECORTES = [0.005, 0.01, 0.02, 0.05, 0.10]

# ------------------------------------------------------------------ datos
ev = pd.read_csv(out / "eventos_base.csv")
cortes = INF.cortes_frp(ev)                     # mismos cortes que la auditoría
o = ev[ev["observable"].astype(bool)].dropna(subset=["modis_scan_est"]).copy()
o["y"] = o["detectado"].astype(bool).astype(int)
o["q"] = INF.asignar_cuartil(o["frp_sum"], cortes)
o["mes"] = pd.to_datetime(o["fecha"]).dt.month
X_all = np.column_stack([np.ones(len(o)), np.log10(o["frp_sum"].clip(lower=0.1)),
                         o["modis_scan_est"], (o["daynight"] == "N").astype(float)])
y_all = o["y"].to_numpy()
q_all = o["q"].to_numpy()
dia_all = o["fecha"].to_numpy()


def ajustar(idx, start=None):
    return sm.Logit(y_all[idx], X_all[idx]).fit(disp=0, start_params=start, maxiter=100).params


def predecir(b, idx):
    return 1 / (1 + np.exp(-X_all[idx] @ b))


def auc(y, p):
    r = pd.Series(p).rank().to_numpy()
    n1 = y.sum(); n0 = len(y) - n1
    return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)


def calibracion(y, p):
    lp = np.log(p / (1 - p))
    pend = sm.Logit(y, sm.add_constant(lp)).fit(disp=0).params[1]
    citl = sm.GLM(y, np.ones((len(y), 1)), family=sm.families.Binomial(), offset=lp).fit().params[0]
    brier = np.mean((p - y) ** 2)
    brier_ref = np.mean((y.mean() - y) ** 2)
    bins = pd.qcut(p, 10, duplicates="drop")
    tab = pd.DataFrame({"p": p, "y": y}).groupby(bins, observed=True).agg(
        P_media=("p", "mean"), observada=("y", "mean"), n=("y", "size"))
    ece = float(np.sum(tab["n"] * (tab["P_media"] - tab["observada"]).abs()) / tab["n"].sum())
    return dict(AUC=auc(y, p), Brier=brier, Brier_skill=1 - brier / brier_ref,
                intercepto_calibracion=citl, pendiente_calibracion=pend, ECE=ece), tab


def ipw(b, idx, recorte):
    """Distribución real, vista por MODIS y corregida, en el conjunto idx."""
    p = np.clip(predecir(b, idx), recorte, 1)
    y, q = y_all[idx], q_all[idx]
    det = y == 1
    w = 1 / p[det]
    real = pd.Series(q).value_counts(normalize=True).reindex(Q, fill_value=0)
    vista = pd.Series(q[det]).value_counts(normalize=True).reindex(Q, fill_value=0)
    suma_w = pd.Series(w).groupby(q[det]).sum().reindex(Q, fill_value=0)
    corr = suma_w / suma_w.sum()
    ess = {g: (w[q[det] == g].sum() ** 2 / (w[q[det] == g] ** 2).sum()) if (q[det] == g).any() else 0
           for g in Q}
    return dict(DVT_sin=0.5 * (vista - real).abs().sum(), DVT_IPW=0.5 * (corr - real).abs().sum(),
                total_estimado_sobre_real=suma_w.sum() / len(idx),
                Q1_estimado_sobre_real=suma_w["Q1"] / (real["Q1"] * len(idx)),
                **{f"real_{g}": real[g] for g in Q}, **{f"MODIS_{g}": vista[g] for g in Q},
                **{f"IPW_{g}": corr[g] for g in Q},
                w_mediana=np.median(w), w_p95=np.percentile(w, 95), w_max=w.max(),
                frac_pesos_recortados=float(np.mean(predecir(b, idx)[det] < recorte)),
                ESS_total=w.sum() ** 2 / (w ** 2).sum(), n_detectados=int(det.sum()),
                **{f"ESS_{g}": ess[g] for g in Q},
                **{f"n_det_{g}": int((q[det] == g).sum()) for g in Q})


# --------------------------------------------------- 1. partición principal
tr = np.flatnonzero(o["mes"].isin([7, 8]).to_numpy())
te = np.flatnonzero(o["mes"].isin([9, 10]).to_numpy())
b = ajustar(tr)
p_te = predecir(b, te)
cal, tab_cal = calibracion(y_all[te], p_te)
q1 = q_all[te] == "Q1"
cal["Q1_P_media"] = p_te[q1].mean()
cal["Q1_observada"] = y_all[te][q1].mean()
print("=" * 72)
print("IPW COMO DIAGNÓSTICO RETROSPECTIVO (requiere etiquetas VIIRS: no desplegable)")
print(f"Ajuste jul–ago: {len(tr)} eventos | prueba sep–oct: {len(te)} eventos")
print("\n1) CALIBRACIÓN DE P̂ EN EL PERIODO DE PRUEBA")
for k, v in cal.items():
    print(f"   {k:<24} {v:.3f}")
print("   (ideal: intercepto 0, pendiente 1; Brier skill > 0 = mejor que la tasa base)")
print("\n   Tabla de confiabilidad por deciles de P̂:")
print(tab_cal.round(3).to_string())
tab_cal.to_csv(out / "mitigacion_calibracion.csv")

# ------------------------------------------------------ 2. pesos y truncamiento
filas = []
for rc in RECORTES:
    filas.append(dict(recorte=rc, **ipw(b, te, rc)))
trunc = pd.DataFrame(filas)
trunc.to_csv(out / "mitigacion_truncamiento.csv", index=False)
print("\n2) PESOS Y TRUNCAMIENTO (prueba sep–oct)")
print(trunc[["recorte", "DVT_sin", "DVT_IPW", "total_estimado_sobre_real", "Q1_estimado_sobre_real",
             "w_max", "frac_pesos_recortados", "ESS_total", "ESS_Q1", "n_det_Q1"]].round(3).to_string(index=False))
print("   ESS_Q1 = cuántas detecciones 'equivalentes' sostienen la estimación de Q1.")

# --------------------------------------------- 3. validación temporal encadenada
cad = []
for m in (8, 9, 10):
    tri = np.flatnonzero((o["mes"] < m).to_numpy())
    tei = np.flatnonzero((o["mes"] == m).to_numpy())
    bm = ajustar(tri)
    c, _ = calibracion(y_all[tei], predecir(bm, tei))
    r = ipw(bm, tei, args.recorte)
    cad.append(dict(prueba=f"mes {m:02d}", n_ajuste=len(tri), n_prueba=len(tei),
                    AUC=c["AUC"], pendiente=c["pendiente_calibracion"],
                    intercepto=c["intercepto_calibracion"], DVT_sin=r["DVT_sin"], DVT_IPW=r["DVT_IPW"],
                    total_estimado_sobre_real=r["total_estimado_sobre_real"], ESS_Q1=r["ESS_Q1"]))
cad = pd.DataFrame(cad)
cad.to_csv(out / "mitigacion_temporal.csv", index=False)
print(f"\n3) VALIDACIÓN TEMPORAL ENCADENADA (ajusta con meses anteriores, recorte {args.recorte})")
print(cad.round(3).to_string(index=False))

# ------------------------------------------------ 4. IC por bootstrap de días
dias_tr = np.unique(dia_all[tr]); dias_te = np.unique(dia_all[te])
por_dia = {d: np.flatnonzero(dia_all == d) for d in np.unique(dia_all)}
rng = np.random.default_rng(42)
B = []
for _ in range(args.nboot):
    itr = np.concatenate([por_dia[d] for d in rng.choice(dias_tr, len(dias_tr))])
    ite = np.concatenate([por_dia[d] for d in rng.choice(dias_te, len(dias_te))])
    r = ipw(ajustar(itr, start=b), ite, args.recorte)
    B.append(dict(DVT_sin=r["DVT_sin"], DVT_IPW=r["DVT_IPW"],
                  reduccion=1 - r["DVT_IPW"] / r["DVT_sin"],
                  total_estimado_sobre_real=r["total_estimado_sobre_real"],
                  Q1_estimado_sobre_real=r["Q1_estimado_sobre_real"],
                  **{f"IPW_{g}": r[f"IPW_{g}"] for g in Q}))
B = pd.DataFrame(B)
punto = ipw(b, te, args.recorte)
punto["reduccion"] = 1 - punto["DVT_IPW"] / punto["DVT_sin"]
res = pd.DataFrame({"estimado": {k: punto[k] for k in B.columns},
                    "IC95_bajo": B.quantile(.025), "IC95_alto": B.quantile(.975)})
res.to_csv(out / "mitigacion_resumen.csv")
print(f"\n4) RESULTADO PRINCIPAL (ajuste jul–ago, prueba sep–oct, recorte {args.recorte}, "
      f"IC95 bootstrap de días con reajuste, {args.nboot} réplicas)")
print(res.round(3).to_string())
print(f"\nLectura: la IPW reduce la distorsión un {punto['reduccion']:.0%} "
      f"[{B['reduccion'].quantile(.025):.0%}, {B['reduccion'].quantile(.975):.0%}], pero Q1 se recupera "
      f"solo al {punto['Q1_estimado_sobre_real']:.0%} y con ESS ≈ {punto['ESS_Q1']:.0f}: lo que el sistema "
      "no ve casi nunca no se puede reconstruir con precisión reponderando lo poco que ve.")
(out / "mitigacion_calibracion_resumen.json").write_text(json.dumps(
    {k: float(v) for k, v in cal.items()}, indent=2))

# ---------------------------------------------------------------- figura
fig, ax = plt.subplots(1, 2, figsize=(11, 4.2))
ax[0].plot([0, 1], [0, 1], color="#888", lw=1, ls="--")
ax[0].plot(tab_cal["P_media"], tab_cal["observada"], "o-", color="#2a6fb0", lw=2, ms=6)
ax[0].set(xlabel="P̂ media del decil", ylabel="Detección observada",
          title="Calibración en sep–oct (modelo ajustado en jul–ago)")
x = np.arange(4); wd = 0.26
for i, (nom, col) in enumerate([("real", "#555"), ("MODIS", "#d0703c"), ("IPW", "#2a6fb0")]):
    v = [punto[f"{nom}_{g}"] for g in Q]
    ax[1].bar(x + (i - 1) * wd, v, wd - 0.02, label={"real": "real (VIIRS)", "MODIS": "visto por MODIS",
                                                         "IPW": "MODIS + IPW"}[nom], color=col)
ax[1].set_xticks(x, Q); ax[1].set_ylabel("Proporción de eventos")
ax[1].set_title("Distribución por cuartil de FRP (sep–oct)"); ax[1].legend(frameon=False)
for a in ax:
    a.spines[["top", "right"]].set_visible(False)
fig.tight_layout()
fig.savefig(out / "mitigacion_calibracion.png", dpi=150)
print(f"\nFigura: {out / 'mitigacion_calibracion.png'}")
