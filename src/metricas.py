"""
Métricas de fairness e inferencia.

TPR_g = P(Ŷ=1 | Y=1, G=g)       (igualdad de oportunidad; Y=1 para todo evento VIIRS)

Este módulo da TPR por grupo con IC (bootstrap por días). El contraste
prerregistrado Q4 − Q1, sus IC por conglomerados y la prueba de permutación
están en src/inferencia.py. Δ_EO = max − min ya no se usa para inferencia:
es ≥ 0 por construcción y sesgado hacia arriba (ver revisión, grupo B).

Inferencia con BOOTSTRAP POR BLOQUES (bloque = fecha de pasada). Los eventos
de un mismo día comparten nubosidad, humo y geometría orbital: no son
independientes. Remuestrear eventos individuales subestimaría la varianza y
produciría "sesgos" espurios. Se remuestrean días completos.
"""
import numpy as np
import pandas as pd

ETIQ_FRP = ["Q1 (menor FRP)", "Q2", "Q3", "Q4 (mayor FRP)"]
CORTES_SCAN = [0, 1.5, 3.0, np.inf]
ETIQ_SCAN = ["scan ≤1.5 km (cerca del nadir)", "1.5–3 km", ">3 km (borde de franja)"]


def agregar_grupos(ev: pd.DataFrame, cortes=None) -> pd.DataFrame:
    """cortes=None: cuartiles de esta cohorte. Con cortes dados (MW) se reutilizan
    los de la base, para que Q1..Q4 signifiquen lo mismo entre configuraciones."""
    ev = ev.copy()
    obs = ev["observable"]
    ev["grupo_frp"] = pd.Series(pd.NA, index=ev.index, dtype="object")
    # Cortes por VALOR (cuantiles de la FRP de los eventos observables). Los
    # empates quedan en el mismo grupo; antes rank(method="first") los
    # repartía arbitrariamente entre cuartiles (observación de la revisión).
    if cortes is None:
        cortes = np.quantile(ev.loc[obs, "frp_sum"], [.25, .5, .75])
    ev.loc[obs, "grupo_frp"] = pd.cut(ev.loc[obs, "frp_sum"], [-np.inf, *cortes, np.inf],
                                      labels=ETIQ_FRP, right=True).astype(str)
    ev.attrs["cortes_frp"] = [float(c) for c in cortes]
    ev["estrato_scan"] = pd.cut(ev["modis_scan_est"], CORTES_SCAN, labels=ETIQ_SCAN).astype(str)
    return ev


def tpr_bootstrap(ev, col_grupo, n_boot=1000, bloque="fecha", semilla=0):
    """
    Devuelve (tabla_por_grupo, resumen_delta).
    tabla: n, detectados, TPR, IC95 bajo/alto por grupo.
    resumen: tamaño de muestra (n de bloques y de eventos).
    """
    obs = ev.loc[ev["observable"] & ev[col_grupo].notna() & (ev[col_grupo] != "nan")]
    if obs.empty:
        return pd.DataFrame(), {}

    t = obs.groupby([bloque, col_grupo])["detectado"].agg(["sum", "size"])
    S = t["sum"].unstack(fill_value=0)
    N = t["size"].unstack(fill_value=0)
    grupos = list(S.columns)
    S, N = S.to_numpy(float), N.to_numpy(float)
    B = S.shape[0]

    rng = np.random.default_rng(semilla)
    idx = rng.integers(0, B, size=(n_boot, B))
    s_b, n_b = S[idx].sum(axis=1), N[idx].sum(axis=1)
    with np.errstate(invalid="ignore", divide="ignore"):
        tpr_b = np.where(n_b > 0, s_b / n_b, np.nan)

    s0, n0 = S.sum(0), N.sum(0)
    tpr0 = s0 / n0
    tabla = pd.DataFrame({
        "grupo": grupos, "n_eventos": n0.astype(int), "detectados": s0.astype(int),
        "TPR": tpr0,
        "IC95_bajo": np.nanpercentile(tpr_b, 2.5, axis=0),
        "IC95_alto": np.nanpercentile(tpr_b, 97.5, axis=0),
    })
    resumen = dict(n_bloques=B, n_eventos=int(n0.sum()))
    return tabla, resumen


def tpr_estratificada(ev, col_grupo, col_estrato, **kw):
    """TPR por grupo DENTRO de cada estrato de geometría del sensor."""
    salidas = []
    for estrato, sub in ev.groupby(col_estrato):
        if estrato == "nan":
            continue
        tabla, res = tpr_bootstrap(sub, col_grupo, **kw)
        if not tabla.empty:
            tabla.insert(0, "estrato", estrato)
            salidas.append(tabla)
    return pd.concat(salidas, ignore_index=True) if salidas else pd.DataFrame()


def tasa_modis_sin_par(modis_emp: pd.DataFrame, pasadas_m_usadas) -> dict:
    """Métrica secundaria: detecciones MODIS sin ningún VIIRS que las respalde."""
    m = modis_emp.loc[modis_emp["pasada"].isin(pasadas_m_usadas)]
    return dict(n_modis=len(m), sin_par=int((~m["emparejado"]).sum()),
                tasa_sin_par=float((~m["emparejado"]).mean()) if len(m) else np.nan)
