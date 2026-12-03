"""
Atributos territoriales de cada evento (grupo F de la revisión): cobertura del
suelo y municipio. Es una aproximación parcial a la dimensión social: describe
DÓNDE ocurren los fuegos que el sistema ve peor, no QUIÉN los produce.

Fuentes (públicas, sin registro):
  - ESA WorldCover 10 m 2020 v100 (Zanaga et al., 2021), teselas COG de 3° en
    el bucket público s3://esa-worldcover (AWS eu-central-1). Se lee una versión
    reducida (~80 m) de cada tesela usando sus vistas generales (overviews).
    Limitación: el mapa es de 2020, posterior a los incendios de 2019; un
    bosque quemado en 2019 puede figurar como arbustal o pastizal.
  - GADM 4.1, nivel 3 de Bolivia (municipios). Límites de uso académico; no
    son límites oficiales.
"""
import io
import json
import math
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests

WC_BASE = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v100/2020/map/"
WC_NOMBRE = "ESA_WorldCover_10m_2020_v100_{tile}_Map.tif"
GADM_URL = "https://geodata.ucdavis.edu/gadm/gadm4.1/json/gadm41_BOL_3.json.zip"

CLASES_WC = {10: "Bosque (cobertura arbórea)", 20: "Arbustal", 30: "Pastizal", 40: "Cultivo",
             50: "Urbano", 60: "Suelo desnudo", 80: "Agua", 90: "Humedal herbáceo",
             95: "Manglar", 100: "Musgo/liquen"}
GRUPOS = {10: "Bosque", 20: "Arbustal", 30: "Pastizal", 40: "Cultivo", 90: "Humedal"}


def _etiqueta(lat, lon):
    return f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}{'E' if lon >= 0 else 'W'}{abs(lon):03d}"


def teselas(bbox):
    """Teselas de 3° que cubren el bbox, nombradas por su esquina suroeste."""
    out = []
    for la in range(math.floor(bbox["lat_min"] / 3) * 3, math.ceil(bbox["lat_max"] / 3) * 3, 3):
        for lo in range(math.floor(bbox["lon_min"] / 3) * 3, math.ceil(bbox["lon_max"] / 3) * 3, 3):
            out.append(dict(tile=_etiqueta(la, lo), lat0=la, lon0=lo))
    return out


def leer_cobertura(bbox, res_grados=1 / 1350, base=WC_BASE, cache=None):
    """
    Mosaico de clases WorldCover sobre el bbox a ~res_grados (1/1350° ≈ 82 m).
    Devuelve (matriz uint8, lat_max, lon_min, res). Si cache existe, la reutiliza.
    """
    if cache is not None and Path(cache).exists():
        z = np.load(cache)
        return z["clases"], float(z["lat_max"]), float(z["lon_min"]), float(z["res"])
    import rasterio
    from rasterio.enums import Resampling
    from rasterio.windows import from_bounds
    nfil = int(round((bbox["lat_max"] - bbox["lat_min"]) / res_grados))
    ncol = int(round((bbox["lon_max"] - bbox["lon_min"]) / res_grados))
    mosaico = np.zeros((nfil, ncol), np.uint8)
    for t in teselas(bbox):
        la0, la1 = max(t["lat0"], bbox["lat_min"]), min(t["lat0"] + 3, bbox["lat_max"])
        lo0, lo1 = max(t["lon0"], bbox["lon_min"]), min(t["lon0"] + 3, bbox["lon_max"])
        if la0 >= la1 or lo0 >= lo1:
            continue
        # Convención documentada: esquina suroeste. Si la tesela no cubre la zona,
        # se prueba la convención noroeste antes de fallar.
        candidatos = [t["tile"], _etiqueta(t["lat0"] + 3, t["lon0"])]
        leido, errores = False, []
        for tile in candidatos:
            ruta = base + WC_NOMBRE.format(tile=tile)
            try:
                with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
                    with rasterio.open(ruta) as src:
                        b = src.bounds
                        if not (b.left <= lo0 + 1e-6 and b.right >= lo1 - 1e-6 and b.bottom <= la0 + 1e-6 and b.top >= la1 - 1e-6):
                            errores.append(f"{tile}: no cubre la zona ({b})"); continue
                        f0 = int(round((bbox["lat_max"] - la1) / res_grados)); f1 = int(round((bbox["lat_max"] - la0) / res_grados))
                        c0 = int(round((lo0 - bbox["lon_min"]) / res_grados)); c1 = int(round((lo1 - bbox["lon_min"]) / res_grados))
                        w = from_bounds(lo0, la0, lo1, la1, src.transform)
                        mosaico[f0:f1, c0:c1] = src.read(1, window=w, out_shape=(f1 - f0, c1 - c0),
                                                         resampling=Resampling.nearest)
                        leido = True; t["tile"] = tile
                        break
            except Exception as e:      # tesela inexistente o red
                errores.append(f"{tile}: {e}")
        if not leido:
            raise RuntimeError("No se pudo leer WorldCover para la zona: " + " | ".join(errores))
        print(f"   WorldCover {t['tile']}: leído")
    if cache is not None:
        Path(cache).parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cache, clases=mosaico, lat_max=bbox["lat_max"], lon_min=bbox["lon_min"], res=res_grados)
    return mosaico, bbox["lat_max"], bbox["lon_min"], res_grados


def clase_en_puntos(clases, lat_max, lon_min, res, lat, lon):
    f = np.floor((lat_max - np.asarray(lat)) / res).astype(int)
    c = np.floor((np.asarray(lon) - lon_min) / res).astype(int)
    ok = (f >= 0) & (f < clases.shape[0]) & (c >= 0) & (c < clases.shape[1])
    out = np.zeros(len(f), np.uint8)
    out[ok] = clases[f[ok], c[ok]]
    return out


def cargar_municipios(cache, url=GADM_URL):
    """GeoJSON de municipios (GADM nivel 3). Descarga una vez y guarda en cache."""
    cache = Path(cache)
    if not cache.exists():
        r = requests.get(url, timeout=120)
        r.raise_for_status()
        with zipfile.ZipFile(io.BytesIO(r.content)) as z:
            nombre = [n for n in z.namelist() if n.endswith(".json")][0]
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(z.read(nombre))
    return json.loads(cache.read_text())


def municipio_en_puntos(geojson, lat, lon, bbox=None):
    from shapely import STRtree, points
    from shapely.geometry import shape
    geoms, nombres = [], []
    for f in geojson["features"]:
        g = shape(f["geometry"])
        if bbox is not None:
            x0, y0, x1, y1 = g.bounds
            if x1 < bbox["lon_min"] or x0 > bbox["lon_max"] or y1 < bbox["lat_min"] or y0 > bbox["lat_max"]:
                continue
        p = f["properties"]
        geoms.append(g)
        nombres.append((p.get("NAME_1", ""), p.get("NAME_2", ""), p.get("NAME_3", "")))
    arbol = STRtree(geoms)
    pts = points(np.asarray(lon), np.asarray(lat))
    idx_p, idx_g = arbol.query(pts, predicate="within")
    asignado = np.full(len(pts), -1)
    asignado[idx_p] = idx_g
    dep = np.array([nombres[i][0] if i >= 0 else "" for i in asignado], dtype=object)
    prov = np.array([nombres[i][1] if i >= 0 else "" for i in asignado], dtype=object)
    mun = np.array([nombres[i][2] if i >= 0 else "" for i in asignado], dtype=object)
    return dep, prov, mun


def nombre_legible(s: str) -> str:
    """GADM escribe algunos nombres sin espacios ('SanAntoniodeLomerio')."""
    import re
    s = re.sub(r"(?<=[a-záéíóúñ])(?=[A-ZÁÉÍÓÚÑ])", " ", str(s))
    return re.sub(r"(?<=[a-z])(de|del)(?=[A-ZÁÉÍÓÚÑ ])", r" \1", s)


def figura(cob, mun, ruta, min_mun=300):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [1, 1.15]})
    c2 = cob.dropna(subset=["C"]).set_index("cobertura")
    x = np.arange(len(c2)); wd = .36
    for j, (col, lab, colr) in enumerate([("TPR_Q1", "Q1 (menor FRP)", "#b9d3f2"), ("TPR_Q4", "Q4 (mayor FRP)", "#1c5aa6")]):
        ax[0].bar(x + (j - .5) * wd, c2[col], wd - .03, color=colr, label=lab, edgecolor="white")
    for i, (k, r) in enumerate(c2.iterrows()):
        ax[0].text(i, r["TPR_Q4"] + .03, f"C = {r['C']:.2f}".replace(".", ","), ha="center", fontsize=8.5)
    ax[0].set_xticks(x, [f"{k}\n(n = {int(r.n_eventos):,})".replace(",", " ") for k, r in c2.iterrows()], fontsize=8.5)
    ax[0].set(ylabel="TPR relativa a VIIRS", ylim=(0, .9), title="(a) TPR de Q1 y Q4 dentro de cada cobertura (WorldCover 2020)")
    ax[0].legend(frameon=False, fontsize=9, loc="upper left")
    r_esp = np.corrcoef(mun["TPR"], mun["TPR_esperada_por_FRP"])[0, 1]
    lim = [0.1, max(mun["TPR_IC95_alto"].max(), mun["TPR_esperada_por_FRP"].max()) * 1.08]
    ax[1].plot(lim, lim, color="#888", ls="--", lw=1)
    ax[1].errorbar(mun["TPR_esperada_por_FRP"], mun["TPR"],
                   yerr=[mun["TPR"] - mun["TPR_IC95_bajo"], mun["TPR_IC95_alto"] - mun["TPR"]], fmt="none", ecolor="#999", lw=.8)
    sc = ax[1].scatter(mun["TPR_esperada_por_FRP"], mun["TPR"], s=np.sqrt(mun["n_eventos"]) * 2.2, c=mun["frp_mediana"],
                       cmap="Blues", edgecolor="#333", lw=.5, zorder=3)
    orden = mun.sort_values("TPR")
    etiquetas = pd.concat([orden.head(2), orden.tail(2)]) if len(orden) > 4 else orden
    for k, (_, r) in enumerate(etiquetas.iterrows()):
        dy = (-14 if k % 2 == 0 else 8)
        ax[1].annotate(nombre_legible(r["municipio"]), (r["TPR_esperada_por_FRP"], r["TPR"]), fontsize=8,
                       xytext=(6, dy), textcoords="offset points")
    ax[1].set(xlim=lim, ylim=lim, xlabel="TPR esperada solo por la FRP de sus fuegos", ylabel="TPR observada (IC 95 %)",
              title=f"(b) Municipios con ≥ {min_mun} eventos (r = {r_esp:.2f})".replace(".", ","))
    cb = fig.colorbar(sc, ax=ax[1]); cb.set_label("FRP mediana de sus eventos (MW)")
    for a in ax:
        a.spines[["top", "right"]].set_visible(False); a.title.set_fontsize(10)
    fig.tight_layout(); fig.savefig(ruta, dpi=160); plt.close(fig)
