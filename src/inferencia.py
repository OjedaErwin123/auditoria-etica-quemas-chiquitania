"""
Inferencia prerregistrada para la disparidad de sensibilidad por FRP (grupo B de la revisión).

Qué reemplaza
-------------
Antes se reportaba Δ_EO = max_g TPR_g − min_g TPR_g con un IC bootstrap y se
declaraba "robusta" una configuración si ese IC excluía 0. Ese criterio no
sirve: max − min es ≥ 0 por construcción y está sesgado hacia arriba (el
máximo de estimaciones ruidosas sobreestima el máximo verdadero), así que su
IC "excluye 0" casi siempre, haya o no disparidad.

Qué se hace ahora (fijado antes de mirar los resultados de esta corrida)
-----------------------------------------------------------------------
1. Estimando primario: C = TPR(Q4) − TPR(Q1), con cuartiles de FRP definidos
   por CORTES FIJOS en MW (los de la cohorte base). Así Q1 significa lo mismo
   en todas las configuraciones de sensibilidad.
   Secundarios: razón TPR(Q4)/TPR(Q1) y tendencia (orden Q1<Q2<Q3<Q4).
2. Umbral de relevancia δ = 0,10 (10 puntos porcentuales de sensibilidad).
   Es una decisión normativa, no estadística: una brecha menor se considera
   operativamente tolerable. La disparidad se declara "material" si el límite
   inferior del IC95 de C supera δ.
3. Incertidumbre: los eventos no son independientes. Comparten día (nubes,
   humo, geometría de la órbita) y lugar (el mismo frente de fuego se observa
   varios días). Se reportan tres bootstraps por conglomerados:
     - por día,
     - por celda espacial (0,5°, ~55 km),
     - bidireccional día × celda ("pigeonhole", Owen 2007): se remuestrean
       días y celdas de forma independiente y cada evento recibe el peso
       w_día · w_celda. Es el esquema primario (el más conservador de los tres).
4. Prueba de permutación estratificada. H0: dentro de un mismo estrato
   pasada × celda (mismas condiciones de nubes, humo y geometría), la etiqueta
   de cuartil de FRP es intercambiable respecto de la detección. Se permutan
   las etiquetas dentro de cada estrato y se recalcula C.
   Aviso: con un efecto físico tan grande el p-valor será el mínimo posible;
   la información útil está en el tamaño del efecto y su IC, no en el p.
"""
import numpy as np
import pandas as pd

Q = ["Q1", "Q2", "Q3", "Q4"]
DELTA_RELEVANCIA = 0.10
TAM_CELDA_GRADOS = 0.5


# --------------------------------------------------------------------- grupos
def cortes_frp(ev):
    """Cuartiles de FRP de los eventos observables (se calculan UNA vez, en la base)."""
    obs = ev.loc[ev["observable"].astype(bool), "frp_sum"]
    return [float(c) for c in np.quantile(obs, [.25, .5, .75])]


def asignar_cuartil(frp, cortes):
    return pd.cut(frp, [-np.inf, *cortes, np.inf], labels=Q, right=True).astype(str)


def preparar(ev, cortes):
    """Filtra observables y agrega cuartil fijo, celda espacial y estrato pasada×celda."""
    d = ev.loc[ev["observable"].astype(bool)].copy()
    d["q"] = asignar_cuartil(d["frp_sum"], cortes)
    d["y"] = d["detectado"].astype(bool).astype(int)
    ic = np.floor(d["lat"] / TAM_CELDA_GRADOS).astype(int)
    jc = np.floor(d["lon"] / TAM_CELDA_GRADOS).astype(int)
    d["celda"] = ic.astype(str) + "_" + jc.astype(str)
    d["dia"] = d["fecha"].astype(str)
    pas = d["pasada"].astype(str) if "pasada" in d else d["dia"]
    d["estrato"] = pas + "|" + d["celda"]
    return d


# ------------------------------------------------------------------ estimador
def contraste(d):
    tpr = d.groupby("q")["y"].mean().reindex(Q)
    return dict(**{f"TPR_{q}": tpr[q] for q in Q},
                C=tpr["Q4"] - tpr["Q1"],
                razon=tpr["Q4"] / tpr["Q1"] if tpr["Q1"] > 0 else np.inf,
                monotono=bool(np.all(np.diff(tpr.to_numpy()) > 0)))


def _tensor(d, filas, cols):
    """Sumas S y conteos N en un arreglo filas × columnas × cuartil."""
    fi = pd.Categorical(d[filas]).codes if filas else np.zeros(len(d), int)
    co = pd.Categorical(d[cols]).codes if cols else np.zeros(len(d), int)
    qi = pd.Categorical(d["q"], categories=Q).codes
    R, K = fi.max() + 1, co.max() + 1
    S = np.zeros((R, K, 4)); N = np.zeros((R, K, 4))
    np.add.at(S, (fi, co, qi), d["y"].to_numpy())
    np.add.at(N, (fi, co, qi), 1)
    return S, N


def bootstrap(d, esquema="bidireccional", n_boot=1000, semilla=0):
    """
    Devuelve una matriz n_boot × 4 de TPR por cuartil bajo el esquema elegido:
    "dia", "celda" o "bidireccional" (día × celda, pesos multiplicativos).
    """
    filas, cols = dict(dia=("dia", None), celda=(None, "celda"),
                       bidireccional=("dia", "celda"))[esquema]
    S, N = _tensor(d, filas, cols)
    R, K, _ = S.shape
    rng = np.random.default_rng(semilla)
    Wr = rng.multinomial(R, np.full(R, 1 / R), size=n_boot) if filas else np.ones((n_boot, 1))
    Wk = rng.multinomial(K, np.full(K, 1 / K), size=n_boot) if cols else np.ones((n_boot, 1))
    num = np.einsum("br,rkq,bk->bq", Wr, S, Wk)
    den = np.einsum("br,rkq,bk->bq", Wr, N, Wk)
    with np.errstate(invalid="ignore", divide="ignore"):
        return num / den


def resumen_bootstrap(tpr_b):
    C_b = tpr_b[:, 3] - tpr_b[:, 0]
    with np.errstate(invalid="ignore", divide="ignore"):
        r_b = tpr_b[:, 3] / tpr_b[:, 0]
    lo, hi = np.nanpercentile(C_b, [2.5, 97.5])
    rlo, rhi = np.nanpercentile(r_b[np.isfinite(r_b)], [2.5, 97.5])
    return dict(C_IC95_bajo=lo, C_IC95_alto=hi, C_ee=np.nanstd(C_b, ddof=1),
                razon_IC95_bajo=rlo, razon_IC95_alto=rhi,
                **{f"TPR_{q}_IC95": tuple(float(x) for x in np.nanpercentile(tpr_b[:, i], [2.5, 97.5]).round(4))
                   for i, q in enumerate(Q)})


# ------------------------------------------------- contraste intra-estrato
def contraste_intra(d, n_boot=1000, semilla=0):
    """
    Diferencia de riesgos Q4 − Q1 DENTRO de cada estrato pasada×celda,
    promediada con pesos de Mantel-Haenszel w = n1·n4/(n1+n4). Compara eventos
    de FRP alta y baja vistos en la misma pasada y la misma zona, así que no
    contiene la parte de la brecha debida a que los fuegos grandes se concentran
    en pasadas o zonas con mejor detección (día, nadir, menos humo).
    IC: bootstrap por días (cada estrato pertenece a un solo día).
    """
    t = d[d["q"].isin(["Q1", "Q4"])].groupby(["dia", "estrato", "q"])["y"].agg(["sum", "size"])
    t = t.unstack("q").dropna()
    n1, n4 = t[("size", "Q1")], t[("size", "Q4")]
    w = n1 * n4 / (n1 + n4)
    dif = t[("sum", "Q4")] / n4 - t[("sum", "Q1")] / n1
    por_dia = pd.DataFrame({"num": w * dif, "w": w}).groupby(level="dia").sum()
    est = por_dia["num"].sum() / por_dia["w"].sum()
    rng = np.random.default_rng(semilla)
    idx = rng.integers(0, len(por_dia), size=(n_boot, len(por_dia)))
    A, W = por_dia["num"].to_numpy(), por_dia["w"].to_numpy()
    b = A[idx].sum(1) / W[idx].sum(1)
    lo, hi = np.percentile(b, [2.5, 97.5])
    return dict(C_intra=est, IC95_bajo=lo, IC95_alto=hi, n_estratos=len(t),
                eventos_Q1_Q4_usados=int((n1 + n4).sum()),
                material=lo > DELTA_RELEVANCIA)


# ---------------------------------------------------------------- permutación
def permutacion(d, n_perm=2000, semilla=0):
    """Permuta las etiquetas de cuartil dentro de cada estrato pasada×celda."""
    est = pd.Categorical(d["estrato"]).codes
    qi = pd.Categorical(d["q"], categories=Q).codes
    y = d["y"].to_numpy()
    orden0 = np.argsort(est, kind="stable")
    etiquetas = qi[orden0]

    def C_de(q):
        t1 = y[q == 0].mean() if (q == 0).any() else np.nan
        t4 = y[q == 3].mean() if (q == 3).any() else np.nan
        return t4 - t1

    c_obs = C_de(qi)
    rng = np.random.default_rng(semilla)
    nulos = np.empty(n_perm)
    for b in range(n_perm):
        orden = np.lexsort((rng.random(len(est)), est))
        qp = np.empty_like(qi)
        qp[orden] = etiquetas
        nulos[b] = C_de(qp)
    # estratos con un solo cuartil no aportan información bajo H0
    informativos = d.groupby("estrato")["q"].nunique().gt(1)
    frac_inf = d["estrato"].map(informativos).mean()
    p = (1 + np.sum(nulos >= c_obs)) / (1 + n_perm)
    # Ojo: la media nula NO es 0. Al permutar dentro de estratos se conserva la
    # asociación entre estrato y FRP (los estratos con solo fuegos grandes, p. ej.
    # de día, mantienen sus etiquetas). No leerla como "parte explicada por la
    # composición": para eso está contraste_intra(). Aquí solo importa el p.
    return dict(C_obs=c_obs, nulo_media=nulos.mean(), nulo_p975=np.percentile(nulos, 97.5),
                p_valor=p, n_perm=n_perm, n_estratos=int(est.max() + 1),
                frac_eventos_en_estratos_informativos=frac_inf)


# ------------------------------------------------------------------- informe
def analizar(d, n_boot=1000, semilla=0, esquemas=("dia", "celda", "bidireccional")):
    """Contraste puntual + IC por cada esquema. El primario es el bidireccional."""
    base = contraste(d)
    filas = []
    for e in esquemas:
        r = resumen_bootstrap(bootstrap(d, e, n_boot, semilla))
        filas.append(dict(esquema=e, n_eventos=len(d), n_dias=d["dia"].nunique(),
                          n_celdas=d["celda"].nunique(), **base, **r,
                          material=r["C_IC95_bajo"] > DELTA_RELEVANCIA))
    return pd.DataFrame(filas)


# ---------------------------------------------------------------- umbral FRP50
CONDICIONES_FRP50 = [(n, s) for n in (0, 1) for s in (1.0, 2.0, 3.5)]


def _logit_frp50(X, y, start=None):
    import statsmodels.api as sm
    b = sm.Logit(y, X).fit(disp=0, start_params=start, maxiter=100).params
    # columnas: const, lfrp, scan, noche, dt10. Umbral con dt = 0 (pasadas simultáneas).
    lf = [-(b[0] + b[2] * s + b[3] * n) / b[1] for n, s in CONDICIONES_FRP50]
    return b, 10 ** np.array(lf)


def frp50(d, n_boot=500, semilla=0):
    """
    FRP a la que P(detección)=0,5 según el logit y ~ log10 FRP + scan MODIS +
    noche + |Δt|/10, evaluado en Δt = 0 (antes se evaluaba en Δt = 10 min, lo
    que mezclaba el umbral del sensor con el desfase entre satélites).
    IC95: bootstrap por días, reajustando el modelo en cada réplica.
    """
    m = d.dropna(subset=["modis_scan_est"])
    X = np.column_stack([np.ones(len(m)), np.log10(m["frp_sum"].clip(lower=0.1)),
                         m["modis_scan_est"], (m["daynight"] == "N").astype(float),
                         m["dt_min"].abs() / 10])
    y = m["y"].to_numpy()
    b0, u0 = _logit_frp50(X, y)
    dias = pd.Categorical(m["dia"]).codes
    filas_por_dia = [np.flatnonzero(dias == k) for k in range(dias.max() + 1)]
    rng = np.random.default_rng(semilla)
    U = np.empty((n_boot, len(u0)))
    for i in range(n_boot):
        sel = np.concatenate([filas_por_dia[k] for k in rng.integers(0, len(filas_por_dia), len(filas_por_dia))])
        U[i] = _logit_frp50(X[sel], y[sel], start=b0)[1]
    lo, hi = np.percentile(U, [2.5, 97.5], axis=0)
    frp_dia_nadir = u0[0]
    return pd.DataFrame([dict(momento="noche" if n else "día", scan_km=s, FRP50_MW=u,
                              IC95_bajo=a, IC95_alto=z)
                         for (n, s), u, a, z in zip(CONDICIONES_FRP50, u0, lo, hi)]), \
        dict(frac_eventos_bajo_FRP50_dia_nadir=float((m["frp_sum"] < frp_dia_nadir).mean()),
             coef_dt10=float(b0[4]))
