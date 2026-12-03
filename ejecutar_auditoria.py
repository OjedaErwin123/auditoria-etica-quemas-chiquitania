"""
PASO 4 — Auditoría: TPR por grupo, inferencia prerregistrada, sensibilidad.

Estimando primario (fijado antes de esta corrida, ver src/inferencia.py):
  C = TPR(Q4) − TPR(Q1), cuartiles de FRP con cortes fijos en MW,
  IC95 por bootstrap bidireccional día × celda de 0,5°,
  disparidad "material" si el IC95 bajo de C supera δ = 0,10.

Salidas (carpeta salidas/):
  eventos_base.csv            tabla de eventos con Ŷ, observabilidad y grupos
  tpr_frp_base.csv            TPR por cuartil (IC95 por días)
  inferencia_contraste.csv    C, razón Q4/Q1 e IC con tres esquemas de conglomerado
  inferencia_resumen.json     contraste intra-estrato, permutación, cortes de FRP
  sensibilidad_subconjuntos.csv  C en subconjuntos de la cohorte base (Δt, día/noche, mes, geometría)
  tpr_frp_por_scan.csv        TPR estratificada por tamaño de píxel MODIS
  tpr_dianoche.csv            TPR por día/noche
  sensibilidad.csv            22 configuraciones con cortes fijos + criterio de robustez

Uso:  python ejecutar_auditoria.py [--modis RUTA] [--viirs RUTA] [--granulos RUTA] [--nboot 1000]
"""
import argparse
from pathlib import Path

import config as C
from src.metricas import tasa_modis_sin_par, tpr_bootstrap, tpr_estratificada
from src import inferencia as INF
import json
import numpy as np
import pandas as pd

from src.pipeline import cargar, cargar_granulos, correr, sensibilidad

ap = argparse.ArgumentParser()
ap.add_argument("--modis", default=C.ARCHIVO_MODIS)
ap.add_argument("--viirs", default=C.ARCHIVO_VIIRS)
ap.add_argument("--salida", default=C.DIR_SALIDAS)
ap.add_argument("--nboot", type=int, default=C.N_BOOTSTRAP)
ap.add_argument("--granulos", default=C.ARCHIVO_GRANULOS)
ap.add_argument("--nperm", type=int, default=2000)
ap.add_argument("--sin-sensibilidad", action="store_true", help="omite la malla (lenta)")
args = ap.parse_args()
out = Path(args.salida)
out.mkdir(parents=True, exist_ok=True)

modis, viirs = cargar(args.modis, args.viirs)
granulos = cargar_granulos(Path(args.granulos))
ev, modis_emp, pares = correr(modis, viirs, C.BASE, granulos=granulos)
ev.to_csv(out / "eventos_base.csv")
(out / "diagnostico_cobertura.json").write_text(json.dumps(ev.attrs.get("diag", {}), indent=2, default=float))
print("Observabilidad:", C.OBSERVABILIDAD, "|", ev.attrs.get("diag", {}))

print(f"Config base: {C.BASE.etiqueta()}")
print(f"Eventos: {len(ev)} | observables: {ev['observable'].sum()} "
      f"({ev['observable'].mean():.1%})")

kw = dict(n_boot=args.nboot, semilla=C.SEMILLA)

tabla, res = tpr_bootstrap(ev, "grupo_frp", **kw)
tabla.to_csv(out / "tpr_frp_base.csv", index=False)
print("\nTPR por cuartil de FRP (IC95 bootstrap por días):")
print(tabla.round(3).to_string(index=False))

# ---------------------------------------------------------------- inferencia
cortes = ev.attrs["cortes_frp"]
d = INF.preparar(ev, cortes)
print("\n" + "=" * 70)
print("INFERENCIA PRERREGISTRADA: C = TPR(Q4) − TPR(Q1)")
print(f"  cortes de FRP fijos (MW): {[round(c, 2) for c in cortes]} | δ de relevancia = {INF.DELTA_RELEVANCIA}")
inf = INF.analizar(d, n_boot=args.nboot, semilla=C.SEMILLA)
inf.to_csv(out / "inferencia_contraste.csv", index=False)
cols = ["esquema", "n_dias", "n_celdas", "C", "C_IC95_bajo", "C_IC95_alto",
        "razon", "razon_IC95_bajo", "razon_IC95_alto", "monotono", "material"]
print(inf[cols].round(3).to_string(index=False))
prim = inf.set_index("esquema").loc["bidireccional"]
print(f"  Primario (día × celda): C = {prim['C']:.3f} IC95 [{prim['C_IC95_bajo']:.3f}, {prim['C_IC95_alto']:.3f}]"
      f" -> {'MATERIAL' if prim['material'] else 'no material'} (IC bajo {'>' if prim['material'] else '≤'} δ)")

intra = INF.contraste_intra(d, n_boot=args.nboot, semilla=C.SEMILLA)
print(f"\n  Contraste intra-estrato (misma pasada y celda, pesos Mantel-Haenszel): "
      f"{intra['C_intra']:.3f} IC95 [{intra['IC95_bajo']:.3f}, {intra['IC95_alto']:.3f}] "
      f"({intra['n_estratos']} estratos con Q1 y Q4)")
print("  -> la brecha se mantiene comparando fuegos vistos en la misma pasada y zona;"
      f" la diferencia con C ({prim['C'] - intra['C_intra']:.3f}) es la parte asociada a la composición de pasadas/zonas.")

perm = INF.permutacion(d, n_perm=args.nperm, semilla=C.SEMILLA)
print(f"\n  Permutación estratificada (pasada × celda, {perm['n_perm']} réplicas): p = {perm['p_valor']:.4f}"
      f" | C observado {perm['C_obs']:.3f}, percentil 97,5 nulo {perm['nulo_p975']:.3f}")
print("  (el p mínimo alcanzable es 1/(n_perm+1); lo informativo es el tamaño del efecto y su IC)")
(out / "inferencia_resumen.json").write_text(json.dumps(dict(
    cortes_frp_MW=cortes, delta_relevancia=INF.DELTA_RELEVANCIA, tam_celda_grados=INF.TAM_CELDA_GRADOS,
    primario={k: prim[k] for k in ["C", "C_IC95_bajo", "C_IC95_alto", "razon", "monotono", "material"]},
    intra_estrato=intra, permutacion=perm), indent=2, default=lambda x: x.item() if hasattr(x, "item") else str(x)))

# ------------------------------------------------- sensibilidad por subconjuntos
subs = {
    "todos (base)": d,
    "|Δt| ≤ 20 min": d[d["dt_min"].abs() <= 20],
    "|Δt| ≤ 30 min": d[d["dt_min"].abs() <= 30],
    "solo día": d[d["daynight"] == "D"],
    "solo noche": d[d["daynight"] == "N"],
    "scan ≤ 1,5 km": d[d["modis_scan_est"] <= 1.5],
    "scan > 1,5 km": d[d["modis_scan_est"] > 1.5],
}
for mes, sub in d.groupby(pd.to_datetime(d["fecha"]).dt.month):
    subs[f"mes {mes:02d}"] = sub
filas = []
for nombre, sub in subs.items():
    if sub["q"].nunique() < 4:
        continue
    r = INF.resumen_bootstrap(INF.bootstrap(sub, "bidireccional", args.nboot, C.SEMILLA))
    filas.append(dict(subconjunto=nombre, n_eventos=len(sub), **INF.contraste(sub),
                      C_IC95_bajo=r["C_IC95_bajo"], C_IC95_alto=r["C_IC95_alto"]))
sub_df = pd.DataFrame(filas)
sub_df["material"] = sub_df["C_IC95_bajo"] > INF.DELTA_RELEVANCIA
sub_df.to_csv(out / "sensibilidad_subconjuntos.csv", index=False)
print("\nSensibilidad en subconjuntos de la cohorte base (mismos cortes, IC día × celda):")
print(sub_df[["subconjunto", "n_eventos", "TPR_Q1", "TPR_Q4", "C", "C_IC95_bajo", "C_IC95_alto",
              "monotono", "material"]].round(3).to_string(index=False))
print("=" * 70)

estr = tpr_estratificada(ev, "grupo_frp", "estrato_scan", **kw)
estr.to_csv(out / "tpr_frp_por_scan.csv", index=False)
print("\nTPR por FRP dentro de cada estrato de geometría MODIS:")
print(estr.round(3).to_string(index=False))

dn, _ = tpr_bootstrap(ev, "daynight", **kw)
dn.to_csv(out / "tpr_dianoche.csv", index=False)
print("\nTPR día/noche:")
print(dn.round(3).to_string(index=False))

if "orbita" in modis_emp.columns:
    m_ok = modis_emp[modis_emp["orbita"].notna()]
    sec = dict(n_modis=len(m_ok), sin_par=int((~m_ok["emparejado"]).sum()),
               tasa_sin_par=float((~m_ok["emparejado"]).mean()) if len(m_ok) else float("nan"))
else:
    sec = tasa_modis_sin_par(modis_emp, pares["pasada_m"].dropna().unique())
print(f"\nMétrica secundaria: {sec['sin_par']}/{sec['n_modis']} detecciones MODIS "
      f"sin píxel VIIRS coincidente (no correspondencia entre sensores, NO tasa de falsos positivos) ({sec['tasa_sin_par']:.1%})")

if args.sin_sensibilidad:
    raise SystemExit(0)
from src.pipeline import configuraciones_sensibilidad
print(f"\nCorriendo sensibilidad ({len(configuraciones_sensibilidad())} configuraciones, cortes fijos {[round(c, 2) for c in cortes]} MW)...")
sens = sensibilidad(args.modis, args.viirs, cortes, n_boot=args.nboot, granulos=granulos,
                    datos_base=(modis, viirs))
sens.to_csv(out / "sensibilidad.csv", index=False)
cols = ["config", "n_eventos", "TPR_Q1", "TPR_Q4", "C", "C_IC95_bajo", "C_IC95_alto", "monotono", "robusta"]
print(sens[cols].round(3).to_string(index=False))
print(f"\nCriterio prerregistrado (IC95 bajo de C > {INF.DELTA_RELEVANCIA} y orden Q1<Q2<Q3<Q4): "
      f"se cumple en {sens['robusta'].sum()}/{len(sens)} configuraciones. "
      f"Rango de C: {sens['C'].min():.3f}–{sens['C'].max():.3f}.")
