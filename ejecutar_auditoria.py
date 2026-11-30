"""
PASO 4 — Auditoría: TPR por grupo, control por geometría, sensibilidad.

Salidas (carpeta salidas/):
  eventos_base.csv          tabla de eventos con Ŷ, observabilidad y grupos
  tpr_frp_base.csv          TPR por cuartil de FRP con IC95 (bootstrap por días)
  tpr_frp_por_scan.csv      lo mismo, estratificado por tamaño de píxel MODIS
  tpr_dianoche.csv          TPR por día/noche
  sensibilidad.csv          18 configuraciones + criterio de robustez

Uso:  python ejecutar_auditoria.py [--modis RUTA] [--viirs RUTA] [--nboot 1000]
"""
import argparse
from pathlib import Path

import config as C
from src.metricas import tasa_modis_sin_par, tpr_bootstrap, tpr_estratificada
from src.pipeline import cargar, correr, sensibilidad

ap = argparse.ArgumentParser()
ap.add_argument("--modis", default=C.ARCHIVO_MODIS)
ap.add_argument("--viirs", default=C.ARCHIVO_VIIRS)
ap.add_argument("--salida", default=C.DIR_SALIDAS)
ap.add_argument("--nboot", type=int, default=C.N_BOOTSTRAP)
args = ap.parse_args()
out = Path(args.salida)
out.mkdir(parents=True, exist_ok=True)

modis, viirs = cargar(args.modis, args.viirs)
ev, modis_emp, pares = correr(modis, viirs, C.BASE)
ev.to_csv(out / "eventos_base.csv")

print(f"Config base: {C.BASE.etiqueta()}")
print(f"Eventos: {len(ev)} | observables: {ev['observable'].sum()} "
      f"({ev['observable'].mean():.1%})")

kw = dict(n_boot=args.nboot, semilla=C.SEMILLA)

tabla, res = tpr_bootstrap(ev, "grupo_frp", **kw)
tabla.to_csv(out / "tpr_frp_base.csv", index=False)
print("\nTPR por cuartil de FRP (IC95 bootstrap por días):")
print(tabla.round(3).to_string(index=False))
print(f"Δ_EO = {res['delta_EO']:.3f}  IC95 [{res['IC95_bajo']:.3f}, {res['IC95_alto']:.3f}]"
      f"  ({res['n_bloques']} días)")

estr = tpr_estratificada(ev, "grupo_frp", "estrato_scan", **kw)
estr.to_csv(out / "tpr_frp_por_scan.csv", index=False)
print("\nTPR por FRP dentro de cada estrato de geometría MODIS:")
print(estr.round(3).to_string(index=False))

dn, _ = tpr_bootstrap(ev, "daynight", **kw)
dn.to_csv(out / "tpr_dianoche.csv", index=False)
print("\nTPR día/noche:")
print(dn.round(3).to_string(index=False))

sec = tasa_modis_sin_par(modis_emp, pares["pasada_m"].dropna().unique())
print(f"\nMétrica secundaria: {sec['sin_par']}/{sec['n_modis']} detecciones MODIS "
      f"sin VIIRS que las respalde ({sec['tasa_sin_par']:.1%})")

print("\nCorriendo sensibilidad (18 configuraciones)...")
sens = sensibilidad(modis, viirs, n_boot=args.nboot)
sens.to_csv(out / "sensibilidad.csv", index=False)
cols = ["config", "delta_EO", "IC95_bajo", "IC95_alto", "orden_igual_base", "robusta"]
print(sens[cols].round(3).to_string(index=False))
print(f"\nConclusión robusta en {sens['robusta'].sum()}/{len(sens)} configuraciones.")
