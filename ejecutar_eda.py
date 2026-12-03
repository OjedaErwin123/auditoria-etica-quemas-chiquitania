"""
PASO 3 — Análisis exploratorio. Verifica los SUPUESTOS antes de medir nada.

Preguntas que este script debe responder:
  1. ¿Cuántas detecciones Aqua y S-NPP hay en la zona? (¿alcanza la muestra?)
  2. ¿Aqua y S-NPP realmente pasan a la misma hora? (histograma de Δt)
  3. ¿Qué fracción de pasadas VIIRS no tiene pasada MODIS pareada? (supuesto A3)
  4. ¿Cómo se distribuyen FRP, scan y tamaño de evento? (¿hay megaeventos?)

Uso:  python ejecutar_eda.py  [--modis RUTA] [--viirs RUTA]
"""
import argparse

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import config as C
from src.eventos import formar_eventos, tabla_eventos
from src.pasadas import parear_pasadas
from src.pipeline import cargar

ap = argparse.ArgumentParser()
ap.add_argument("--modis", default=C.ARCHIVO_MODIS)
ap.add_argument("--viirs", default=C.ARCHIVO_VIIRS)
ap.add_argument("--salida", default=C.DIR_SALIDAS)
args = ap.parse_args()
salida = C.DIR_SALIDAS.__class__(args.salida)
salida.mkdir(parents=True, exist_ok=True)

modis, viirs = cargar(args.modis, args.viirs)
p = C.BASE
vpx = formar_eventos(viirs, p.eps_cluster_km)
ev = tabla_eventos(vpx)
pares = parear_pasadas(vpx, modis, p.dt_max_min)

print("=" * 60)
print("1) TAMAÑO DE MUESTRA")
print(f"   MODIS Aqua:   {len(modis):>8} detecciones en {modis['pasada'].nunique()} pasadas")
print(f"   VIIRS S-NPP:  {len(viirs):>8} píxeles en {viirs['pasada'].nunique()} pasadas")
print(f"   Eventos VIIRS (eps={p.eps_cluster_km} km): {len(ev)}")
print("   Por día/noche (eventos):", ev["daynight"].value_counts().to_dict())

print("\n2) SINCRONÍA DE PASADAS")
dt = pares.loc[pares["pasada_m"].notna(), "dt_min"]
print(f"   Pasadas pareadas: |Δt| mediana = {dt.abs().median():.1f} min ; p95 = {dt.abs().quantile(.95):.1f} min")

print("\n3) [criterio anterior, solo referencia: la observabilidad vigente se calcula en ejecutar_cobertura.py]\n   SUPUESTO A3 — pasadas VIIRS sin pasada MODIS a ≤ "
      f"{p.dt_max_min:.0f} min")
sin_par = pares["pasada_m"].isna()
ev_sin = ev["pasada"].isin(pares.loc[sin_par, "pasada_v"])
print(f"   {sin_par.mean():.1%} de pasadas VIIRS; {ev_sin.mean():.1%} de los eventos")
print("   (esos eventos quedan FUERA del análisis: si son muchos, es un sesgo de selección)")

print("\n4) DISTRIBUCIONES")
print("   Tamaño de evento (píxeles):", ev["n_pix"].describe(percentiles=[.5, .9, .99]).round(1).to_dict())
top = ev["n_pix"].nlargest(5).tolist()
print(f"   5 eventos más grandes: {top}  <- revisar encadenamiento de DBSCAN")
print("   FRP evento (MW):", ev["frp_sum"].describe(percentiles=[.25, .5, .75]).round(1).to_dict())
print("   Spearman(FRP, n_pix) =", round(ev[["frp_sum", "n_pix"]].corr("spearman").iloc[0, 1], 3),
      " <- colinealidad del proxy")
print("=" * 60)

fig, ax = plt.subplots(2, 3, figsize=(15, 8))
for df, nombre in ((modis, "MODIS Aqua"), (viirs, "VIIRS S-NPP")):
    h = df["datetime"].dt.hour + df["datetime"].dt.minute / 60
    ax[0, 0].hist(h, bins=48, range=(0, 24), alpha=.6, label=nombre)
ax[0, 0].set(title="Hora de adquisición (UTC)", xlabel="hora UTC", ylabel="detecciones")
ax[0, 0].legend()

ax[0, 1].hist(dt, bins=40)
ax[0, 1].set(title="Δt entre pasadas pareadas", xlabel="t_MODIS − t_VIIRS (min)")

ax[0, 2].hist(modis["scan"], bins=40, alpha=.6, label="MODIS")
ax[0, 2].hist(viirs["scan"], bins=40, alpha=.6, label="VIIRS")
ax[0, 2].set(title="Tamaño de píxel (scan, km)", xlabel="km")
ax[0, 2].legend()

ax[1, 0].hist(np.log10(ev["frp_sum"].clip(lower=0.1)), bins=50)
ax[1, 0].set(title="FRP por evento", xlabel="log10(FRP MW)")

ax[1, 1].hist(ev["n_pix"], bins=np.logspace(0, np.log10(ev["n_pix"].max() + 1), 40))
ax[1, 1].set(xscale="log", yscale="log", title="Tamaño de evento", xlabel="píxeles VIIRS")

ax[1, 2].scatter(viirs["longitude"], viirs["latitude"], s=1, alpha=.3, label="VIIRS")
ax[1, 2].scatter(modis["longitude"], modis["latitude"], s=1, alpha=.3, label="MODIS")
ax[1, 2].set(title="Zona de estudio", xlabel="lon", ylabel="lat")
ax[1, 2].legend(markerscale=10)

fig.tight_layout()
fig.savefig(salida / "eda.png", dpi=130)
print(f"Figura: {salida / 'eda.png'}")
