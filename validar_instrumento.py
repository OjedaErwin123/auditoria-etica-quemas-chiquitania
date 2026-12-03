"""
Anexo A — Validación Monte Carlo del instrumento (grupo B de la revisión).

Una sola réplica sintética no basta para decir si el instrumento está sesgado:
el valor realizado de una muestra se aleja del parámetro por azar. Aquí se
generan R conjuntos sintéticos con semillas distintas (mismo modelo generador,
sesgo conocido), se corre el pipeline completo en cada uno y se mide:

  sesgo      = media(C_estimado − C_verdadero)
  atenuación = media(C_estimado / C_verdadero)
  cobertura  = % de réplicas cuyo IC95 (bootstrap día × celda) contiene C_verdadero

C_verdadero = TPR(Q4) − TPR(Q1) calculado con las probabilidades de detección
del generador (p_det) sobre los fuegos observables, con sus propios cuartiles.

Uso:  python validar_instrumento.py [--replicas 20] [--nboot 300]
Salida: salidas/validacion_instrumento.csv
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

import config as C
from src import inferencia as INF
from src.pipeline import cargar, cargar_granulos, correr

ap = argparse.ArgumentParser()
ap.add_argument("--replicas", type=int, default=20)
ap.add_argument("--nboot", type=int, default=300)
ap.add_argument("--salida", default=C.DIR_SALIDAS)
args = ap.parse_args()

filas = []
with tempfile.TemporaryDirectory() as tmp:
    for r in range(args.replicas):
        semilla = 1000 + r
        d = Path(tmp) / f"s{semilla}"
        subprocess.run([sys.executable, "generar_sinteticos.py", "--semilla", str(semilla),
                        "--salida", str(d)], check=True, capture_output=True)
        v = pd.read_csv(d / "verdad_sintetica.csv")
        o = v[v["observable"]]
        q = INF.asignar_cuartil(o["frp_sum"], INF.cortes_frp(o.assign(observable=True)))
        t = o.groupby(q)["p_det"].mean()
        c_true = t["Q4"] - t["Q1"]

        modis, viirs = cargar(d / "modis_sintetico.csv", d / "viirs_sintetico.csv")
        gran = cargar_granulos(d / "MYD14_granulos_sintetico.json")
        ev, _, _ = correr(modis, viirs, C.BASE, granulos=gran)
        dd = INF.preparar(ev, ev.attrs["cortes_frp"])
        est = INF.contraste(dd)
        b = INF.resumen_bootstrap(INF.bootstrap(dd, "bidireccional", args.nboot, semilla))
        filas.append(dict(semilla=semilla, C_verdadero=c_true, C_estimado=est["C"],
                          IC95_bajo=b["C_IC95_bajo"], IC95_alto=b["C_IC95_alto"],
                          cubre=b["C_IC95_bajo"] <= c_true <= b["C_IC95_alto"],
                          monotono=est["monotono"], n_eventos=len(dd)))
        print(f"réplica {r + 1}/{args.replicas}: verdad {c_true:.3f} | estimado {est['C']:.3f} "
              f"[{b['C_IC95_bajo']:.3f}, {b['C_IC95_alto']:.3f}]", flush=True)

df = pd.DataFrame(filas)
out = Path(args.salida); out.mkdir(parents=True, exist_ok=True)
df.to_csv(out / "validacion_instrumento.csv", index=False)
err = df["C_estimado"] - df["C_verdadero"]
print("\n" + "=" * 70)
print(f"Réplicas: {len(df)}")
print(f"Sesgo medio de C: {err.mean():+.3f}  (DE {err.std(ddof=1):.3f}; IC95 del sesgo medio "
      f"[{err.mean() - 1.96 * err.std(ddof=1) / np.sqrt(len(df)):+.3f}, "
      f"{err.mean() + 1.96 * err.std(ddof=1) / np.sqrt(len(df)):+.3f}])")
print(f"Atenuación media (estimado/verdadero): {(df['C_estimado'] / df['C_verdadero']).mean():.2f}")
print(f"Cobertura del IC95 día × celda: {df['cubre'].mean():.0%} (nominal 95 %)")
print(f"Error estándar implícito en el IC: {((df['IC95_alto'] - df['IC95_bajo']) / 3.92).mean():.3f} | "
      f"DE real de C_estimado entre réplicas: {df['C_estimado'].std(ddof=1):.3f}")
print("  (si el primero es mayor, el IC día × celda es conservador: aquí no hay correlación espacial "
      "plantada; en los datos reales esa holgura es la que protege contra ella)")
print(f"Orden Q1<Q2<Q3<Q4 recuperado: {df['monotono'].mean():.0%} de las réplicas")
print("Lectura: sesgo negativo = el instrumento SUBESTIMA la disparidad (conservador).")
