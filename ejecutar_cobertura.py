"""
GRUPO A — Observabilidad por cobertura real vs. criterio anterior (proxy).

Responde a la observación crítica de la revisión: "la cobertura se infiere por
una detección MODIS cercana; un positivo del sensor evaluado influye en la
inclusión". Este script ejecuta la configuración base con ambos criterios y
documenta qué cambia:

  1. Cuántos eventos entran al análisis con cada criterio y por qué salen.
  2. Si la exclusión depende de la FRP (sesgo de selección).
  3. Validación del modelo geométrico: scan/track predichos vs. FIRMS.
  4. Detecciones fuera de la huella (deberían ser ~0 si la cobertura es correcta).
  5. TPR por cuartil con cada criterio (puntual; la inferencia es del grupo B).

Uso:  python ejecutar_cobertura.py [--modis RUTA] [--viirs RUTA] [--granulos RUTA]
Salidas: salidas/comparacion_observabilidad.csv, salidas/diagnostico_cobertura.json
"""
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

import config as C
from src import cobertura as COB
from src.pipeline import cargar, correr

ap = argparse.ArgumentParser()
ap.add_argument("--modis", default=C.ARCHIVO_MODIS)
ap.add_argument("--viirs", default=C.ARCHIVO_VIIRS)
ap.add_argument("--granulos", default=C.ARCHIVO_GRANULOS)
ap.add_argument("--salida", default=C.DIR_SALIDAS)
args = ap.parse_args()
out = Path(args.salida)
out.mkdir(parents=True, exist_ok=True)

modis, viirs = cargar(args.modis, args.viirs)
gran = COB.cargar_granulos(args.granulos)

ev_proxy, _, _ = correr(modis, viirs, C.BASE, granulos=None)
ev_cob, m_cob, pares = correr(modis, viirs, C.BASE, granulos=gran)
diag = ev_cob.attrs["diag"]

print("=" * 70)
print("1) PAREO DE PASADAS (1 a 1, vecino temporal mutuo, |Δt| ≤ "
      f"{C.BASE.dt_max_min:.0f} min)")
print(f"   Pasadas VIIRS: {diag['pasadas_viirs']} | órbitas Aqua con huella: "
      f"{diag['orbitas_aqua']} | pares: {diag['pares']}")
print(f"   |Δt| mediana {pares['dt_min'].abs().median():.1f} min, máx {pares['dt_min'].abs().max():.1f} min")

print("\n2) INCLUSIÓN EN EL ANÁLISIS")
filas = []
for nombre, ev in (("proxy (detección MODIS ≤150 km)", ev_proxy), ("cobertura real (huella MYD14)", ev_cob)):
    obs = ev["observable"]
    filas.append(dict(criterio=nombre, eventos=len(ev), observables=int(obs.sum()),
                      excluidos_pct=100 * (1 - obs.mean()),
                      frp_mediana_incluidos=ev.loc[obs, "frp_sum"].median(),
                      frp_mediana_excluidos=ev.loc[~obs, "frp_sum"].median(),
                      TPR_global=ev.loc[obs, "detectado"].mean()))
comp = pd.DataFrame(filas)
print(comp.round(3).to_string(index=False))

print("\n3) ¿LA EXCLUSIÓN DEPENDE DE LA FRP? (cobertura real)")
q = pd.qcut(ev_cob["frp_sum"], 4, labels=["Q1", "Q2", "Q3", "Q4"])
print("   % observable por cuartil de FRP (todos los eventos):",
      (ev_cob.groupby(q, observed=True)["observable"].mean() * 100).round(1).to_dict())
print("   (con el criterio proxy:", (ev_proxy.groupby(pd.qcut(ev_proxy["frp_sum"], 4, labels=["Q1", "Q2", "Q3", "Q4"]),
                                       observed=True)["observable"].mean() * 100).round(1).to_dict(), ")")

print("\n4) VALIDACIÓN DE LA COBERTURA Y DE LA GEOMETRÍA")
print(f"   Detecciones MODIS de las órbitas pareadas dentro de la huella: "
      f"{diag.get('modis_dentro_de_huella')}/{diag.get('modis_en_orbitas')}")
print(f"   Eventos detectados fuera de la cobertura: {diag['detectados_fuera_de_cobertura']} "
      "(con el criterio anterior se forzaban a 'observable')")
print(f"   Scan predicho − scan FIRMS: error mediano {diag.get('geom_scan_error_mediano_km', np.nan):.3f} km, "
      f"sesgo {diag.get('geom_scan_sesgo_km', np.nan):+.3f} km")
print(f"   Track predicho − track FIRMS: error mediano {diag.get('geom_track_error_mediano_km', np.nan):.3f} km")
print("   (FIRMS redondea scan/track a 0.1 km: un error de ~0.05 km es el piso esperable)")

print("\n5) TPR POR CUARTIL DE FRP (estimación puntual; IC y pruebas: grupo B)")
for nombre, ev in (("proxy", ev_proxy), ("cobertura", ev_cob)):
    t = ev[ev["observable"]].groupby("grupo_frp")["detectado"].agg(["mean", "size"])
    print(f"   {nombre:10s}", {k: f"{v:.3f} (n={n})" for k, (v, n) in t.iterrows()},
          "| cortes FRP:", [round(c, 2) for c in ev.attrs.get("cortes_frp", [])])

comp.to_csv(out / "comparacion_observabilidad.csv", index=False)
(out / "diagnostico_cobertura.json").write_text(json.dumps(diag, indent=2, default=float))
print("=" * 70)
