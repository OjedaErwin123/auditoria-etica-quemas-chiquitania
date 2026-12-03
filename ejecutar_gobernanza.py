"""
PASO 7 — Prototipo de gobernanza (grupo E de la revisión).

1. Ajusta la curva de detección con incertidumbre y la guarda versionada
   (gobernanza/modelo_deteccion.json, con el hash de los datos de origen).
2. Genera la ficha de alerta (explicación local) de cada detección MODIS de
   una pasada real, con corroboración VIIRS, y el mapa de detectabilidad.
3. Recorre casos de ejemplo por el procedimiento de verificación, notificación
   y apelación, con registro encadenado por hash, y comprueba su integridad.
4. Escribe la ficha de modelo (gobernanza/FICHA_MODELO.md) a partir de los
   resultados, para que sus números no se desactualicen.

Sin datos crudos usa los sintéticos. Uso:
    python ejecutar_gobernanza.py [--eventos resultados/eventos_base.csv] [--resultados resultados]
"""
import argparse
import json
from datetime import timedelta
from pathlib import Path

import numpy as np
import pandas as pd

import config as C
from gobernanza import ficha_alerta as FA
from gobernanza import mapa as MAPA
from gobernanza import modelo_deteccion as MD
from gobernanza.flujo import Flujo, TransicionInvalida
from gobernanza.registro import RegistroAuditoria, aplicar_retencion
from src import cobertura as COB
from src.carga import preparar

ap = argparse.ArgumentParser()
ap.add_argument("--eventos", default=None, help="eventos_base.csv (por defecto salidas/ o resultados/)")
ap.add_argument("--resultados", default=None, help="carpeta con las tablas de la auditoría")
ap.add_argument("--salida", default=str(C.DIR_SALIDAS / "gobernanza"))
args = ap.parse_args()
out = Path(args.salida); out.mkdir(parents=True, exist_ok=True)
G = C.RAIZ / "gobernanza"


def primero_existente(*rutas):
    for r in rutas:
        if r is not None and Path(r).exists():
            return Path(r)
    raise FileNotFoundError(f"No se encontró ninguno de: {rutas}")


NECESARIOS = ["inferencia_resumen.json", "tpr_frp_base.csv", "tpr_dianoche.csv", "diag_FRP50.csv",
              "sensibilidad.csv", "mitigacion_resumen.csv", "validacion_instrumento.csv", "eventos_base.csv"]
if args.resultados:
    res_dir = Path(args.resultados)
elif all((C.DIR_SALIDAS / n).exists() for n in NECESARIOS):
    res_dir = C.DIR_SALIDAS
else:
    res_dir = C.RAIZ / "resultados"
ruta_ev = primero_existente(args.eventos, res_dir / "eventos_base.csv", C.RAIZ / "resultados" / "eventos_base.csv")

# ---------------------------------------------------------------- 1. modelo
modelo = MD.ajustar(pd.read_csv(ruta_ev))
MD.guardar(modelo, G / "modelo_deteccion.json", fuente=ruta_ev)
print("=" * 70)
print(f"1) Curva de detección ajustada con {modelo['n']} eventos y {modelo['n_dias']} días ({ruta_ev})")
print(f"   coeficientes: {np.round(modelo['coef'], 3).tolist()} | sha256 datos: {modelo['sha256_datos'][:16]}…")

# --------------------------------------------- 2. fichas de una pasada real
reales = C.ARCHIVO_MODIS.exists() and C.ARCHIVO_VIIRS.exists() and C.ARCHIVO_GRANULOS.exists()
if reales:
    modis, viirs = preparar(C.ARCHIVO_MODIS, C.ARCHIVO_VIIRS, C.BBOX, C.FECHA_INICIO, C.FECHA_FIN)
    gran = COB.orbitas(COB.cargar_granulos(C.ARCHIVO_GRANULOS))
    origen = "datos reales FIRMS + huellas MYD14"
else:
    S = C.RAIZ / "datos" / "sinteticos"
    modis, viirs = preparar(S / "modis_sintetico.csv", S / "viirs_sintetico.csv", C.BBOX, C.FECHA_INICIO, C.FECHA_FIN)
    gran = COB.orbitas(COB.cargar_granulos(S / "MYD14_granulos_sintetico.json"))
    origen = "datos SINTÉTICOS (no hay datos crudos)"
modis = modis.rename(columns={"datetime": "t"})
viirs = viirs.rename(columns={"datetime": "t"})

# órbita diurna con más detecciones MODIS dentro de la zona
gran["t0"] = pd.to_datetime(gran["inicio"]) - pd.Timedelta(minutes=2)
gran["t1"] = pd.to_datetime(gran["fin"]) + pd.Timedelta(minutes=2)
lim = gran.groupby("orbita").agg(t0=("t0", "min"), t1=("t1", "max"), dn=("daynight", "first"))
conteo = {o: int(modis["t"].between(r.t0, r.t1).sum()) for o, r in lim.iterrows() if str(r.dn).startswith("D")}
orb = max(conteo, key=conteo.get)
r = lim.loc[orb]
det = modis[modis["t"].between(r.t0, r.t1)].copy()
v_pas = viirs[(viirs["t"] - r.t0).abs() <= pd.Timedelta(minutes=FA.DT_MAX_MIN + 10)]
fichas = [FA.generar(d._asdict() if hasattr(d, "_asdict") else d.to_dict(), modelo, v_pas)
          for _, d in det.iterrows()]
with (out / f"fichas_{orb}.jsonl").open("w") as f:
    for fi in fichas:
        f.write(json.dumps(fi, ensure_ascii=False) + "\n")
est = pd.Series([fi["corroboracion"]["estado"] for fi in fichas]).value_counts()
f50 = np.array([fi["detectabilidad"]["frp50_MW"] for fi in fichas])
print(f"\n2) Fichas de alerta — {origen}")
print(f"   órbita {orb} ({r.t0:%Y-%m-%d %H:%M} UTC, día): {len(fichas)} alertas")
for k, v in est.items():
    print(f"   {k:<45} {v:>5} ({v / len(fichas):.0%})")
print(f"   FRP50 en la ubicación de las alertas: mediana {np.median(f50):.0f} MW, rango {f50.min():.0f}–{f50.max():.0f} MW")

ejemplos = []
corr = [fi for fi in fichas if fi["corroboracion"]["estado"].startswith("corroborada")]
nocorr = [fi for fi in fichas if fi["corroboracion"]["estado"].startswith("NO")]
borde = max(fichas, key=lambda x: x["huella"]["scan_km"])
for fi in (corr[:1] + nocorr[:1] + [borde]):
    if fi not in ejemplos:
        ejemplos.append(fi)
(out / "fichas_ejemplo.md").write_text("\n---\n".join(FA.a_markdown(fi) for fi in ejemplos))
print(f"   ejemplos legibles: {out / 'fichas_ejemplo.md'}")

LA, LO, scan, F50, _ = MAPA.grilla_frp50(gran[gran["orbita"] == orb], modelo, C.BBOX)
peor, _ = MAPA.orbita_mas_desfavorable(gran, modelo, C.BBOX)
rp = lim.loc[peor]
LA2, LO2, _, F50b, noche_b = MAPA.grilla_frp50(gran[gran["orbita"] == peor], modelo, C.BBOX)
det_b = modis[modis["t"].between(rp.t0, rp.t1)]
ruta_mapa = out / "mapa_detectabilidad.png"
MAPA.dibujar([
    (LA, LO, F50, f"(a) Pasada con más alertas: {r.t0:%d/%m/%Y %H:%M} UTC, día\n{len(det)} alertas", det),
    (LA2, LO2, F50b, f"(b) Pasada más desfavorable: {rp.t0:%d/%m/%Y %H:%M} UTC, {'noche' if noche_b else 'día'}\n"
                     f"{len(det_b)} alertas (gris: fuera de la franja)", det_b),
], ruta_mapa)
for nombre, f in (("con más alertas", F50), ("más desfavorable", F50b)):
    cub = np.isfinite(f)
    print(f"   mapa, pasada {nombre}: zona cubierta {cub.mean():.0%}; FRP50 mediana {np.median(f[cub]):.0f} MW; "
          f"< 20 MW en {np.mean(f[cub] < 20):.0%} de lo cubierto")
print(f"   figura: {ruta_mapa}")

# ---------------------------------------- 3. procedimiento con registro
reg_ruta = out / "registro_demo.jsonl"
reg_ruta.unlink(missing_ok=True)
fl = Flujo(RegistroAuditoria(reg_ruta))
t = pd.Timestamp(r.t0).to_pydatetime()
EVID = dict(fecha_visita=str((t + timedelta(days=1)).date()), coordenadas="(interna)", observacion="demo")
c1, c2, c3 = (fl.emitir(fi, t) for fi in (fichas + fichas + fichas)[:3])
for c, insp in ((c1, "insp_A"), (c2, "insp_B"), (c3, "insp_C")):
    fl.asignar(c, "coord_1", insp, t + timedelta(hours=1))
# caso 1: confirmado, notificado, sin apelación, medida correctiva
fl.acceder_catastro(c1, "insp_A", "verificador", t + timedelta(hours=3), {"predio": "DEMO-1"})
fl.registrar_verificacion(c1, "insp_A", t + timedelta(hours=30), "confirmada", {**EVID, "fotos": ["f1.jpg"]})
fl.notificar(c1, "legal_1", t + timedelta(days=2))
intentos = []
for nombre, fn in [
    ("decidir antes del plazo de apelación (C4)", lambda: fl.decidir(c1, "legal_1", "jefe_legal", t + timedelta(days=5), "sancion", "x")),
    ("decidir sin verificación (C1)", lambda: fl.decidir(c2, "legal_1", "jefe_legal", t + timedelta(days=30), "sancion", "x")),
    ("cruce con catastro por un rol no autorizado (C5)", lambda: fl.acceder_catastro(c2, "coord_1", "coordinador", t, {"predio": "X"})),
    ("certificar cumplimiento por ausencia de alerta (C3)", lambda: fl.certificar_cumplimiento("DEMO-9", "coord_1", t)),
]:
    try:
        fn(); intentos.append((nombre, "PERMITIDO (falla de control)"))
    except TransicionInvalida:
        intentos.append((nombre, "bloqueado y registrado"))
fl.decidir(c1, "legal_1", "jefe_legal", t + timedelta(days=18), "medida_correctiva", "quema sin permiso verificada en campo")
fl.cerrar(c1, "coord_1", t + timedelta(days=19))
# caso 2: descartado en campo (el cruce con catastro se hizo durante la verificación)
fl.acceder_catastro(c2, "insp_B", "verificador", t + timedelta(hours=4), {"predio": "DEMO-2"})
fl.registrar_verificacion(c2, "insp_B", t + timedelta(hours=20), "descartada", EVID)
fl.cerrar(c2, "coord_1", t + timedelta(days=1))
# caso 3: confirmado, apelado, resuelto por revisor independiente
fl.acceder_catastro(c3, "insp_C", "verificador", t + timedelta(hours=2), {"predio": "DEMO-3"})
fl.registrar_verificacion(c3, "insp_C", t + timedelta(hours=40), "confirmada", {**EVID, "fotos": ["f3.jpg"]})
fl.notificar(c3, "legal_1", t + timedelta(days=2))
fl.apelar(c3, "titular_3", t + timedelta(days=6), "quema autorizada con permiso vigente")
fl.decidir(c3, "rev_ext", "revisor_independiente", t + timedelta(days=12), "sin_sancion", "permiso verificado")
fl.cerrar(c3, "coord_1", t + timedelta(days=13))
borr = aplicar_retencion(fl.boveda, fl.casos_para_retencion(), t + timedelta(days=60), fl.reg)
ok, msg = RegistroAuditoria(reg_ruta).verificar()
print("\n3) Procedimiento de verificación y apelación (casos de demostración)")
for n, e in intentos:
    print(f"   {n:<52} -> {e}")
print(f"   retención a 60 días: datos personales borrados de {len(borr)} caso(s) descartado(s)")
print(f"   registro: {len(fl.reg.entradas)} entradas, integridad: {msg} ({reg_ruta})")

# ---------------------------------------------------- 4. ficha de modelo
inf = json.loads((res_dir / "inferencia_resumen.json").read_text())
tpr = pd.read_csv(res_dir / "tpr_frp_base.csv")
dn = pd.read_csv(res_dir / "tpr_dianoche.csv").set_index("grupo")
f50t = pd.read_csv(res_dir / "diag_FRP50.csv")
sens = pd.read_csv(res_dir / "sensibilidad.csv")
mit = pd.read_csv(res_dir / "mitigacion_resumen.csv", index_col=0)
val = pd.read_csv(res_dir / "validacion_instrumento.csv")
pr = inf["primario"]; it = inf["intra_estrato"]
fila = lambda x: f"| {x.grupo} | {int(x.n_eventos)} | {x.TPR:.3f} | [{x.IC95_bajo:.3f}; {x.IC95_alto:.3f}] |"
err = val["C_estimado"] - val["C_verdadero"]
ficha_modelo = f"""# Ficha de modelo — SAQ-M (sistema hipotético)

*Generada por `ejecutar_gobernanza.py` a partir de `{res_dir.name}/`. No editar a mano.*
Formato basado en Mitchell et al. (2019), adaptado a un detector satelital usado para decisiones.

## Detalles
- **Sistema:** alerta de quemas a partir de detecciones de fuego activo MODIS Aqua (FIRMS, MODIS C6.1, ~1 km).
- **Componente que decide la detección:** algoritmo contextual MODIS (Giglio et al., 2016), fijo; el SAQ-M no lo entrena.
- **Versión de la curva de detección:** {modelo['version']} · datos sha256 `{modelo['sha256_datos'][:16]}…` · periodo {modelo['periodo'][0]} a {modelo['periodo'][1]}.

## Usos
| Previsto (con condiciones) | Fuera de alcance |
|---|---|
| Priorización de verificación de campo y de brigadas en piloto controlado, con VIIRS como fuente primaria | Sanción automática |
| Monitoreo agregado con diagnóstico retrospectivo de la distorsión | Evidencia administrativa autónoma |
| | Certificar cumplimiento por ausencia de alertas |

## Desempeño desagregado (sensibilidad relativa a VIIRS S-NPP, Chiquitanía, jul–oct 2019)
| Cuartil de FRP | Eventos | TPR | IC 95 % |
|---|---|---|---|
{chr(10).join(fila(x) for x in tpr.itertuples())}

- **Contraste Q4 − Q1:** {pr['C']:.3f} [{pr['C_IC95_bajo']:.3f}; {pr['C_IC95_alto']:.3f}] (bootstrap día × celda); intra-estrato {it['C_intra']:.3f} [{it['IC95_bajo']:.3f}; {it['IC95_alto']:.3f}].
- **Día / noche:** {dn.loc['D','TPR']:.3f} / {dn.loc['N','TPR']:.3f}.
- **Sensibilidad:** criterio prerregistrado cumplido en {int(sens['robusta'].sum())}/{len(sens)} configuraciones (C de {sens['C'].min():.3f} a {sens['C'].max():.3f}).
- **Umbral FRP₅₀ (Δt = 0):** {', '.join(f"{x.momento} scan {x.scan_km:g} km: {x.FRP50_MW:.0f} MW" for x in f50t.itertuples())}.

## Validación del instrumento de medida
- Monte Carlo, {len(val)} réplicas sintéticas: sesgo de C {err.mean():+.3f}; cobertura del IC 95 % {val['cubre'].mean():.0%}.

## Factores y limitaciones
- **Referencia imperfecta:** VIIRS no es verdad de campo; la sensibilidad absoluta sería menor.
- **No medido:** falsas alarmas (no hay negativos verificados), calibración de un puntaje, equidad entre grupos sociales.
- **Deriva temporal:** la curva ajustada en jul–ago sobreestima la detección en sep–oct (intercepto de calibración < 0).
- **Corrección IPW (retrospectiva):** reducción de la distorsión {mit.loc['reduccion','estimado']:.0%} [{mit.loc['reduccion','IC95_bajo']:.0%}; {mit.loc['reduccion','IC95_alto']:.0%}], pero Q1 recuperado al {mit.loc['Q1_estimado_sobre_real','estimado']:.0%}; requiere etiquetas VIIRS.
- **Zona:** rectángulo provisional; una sola temporada.

## Consideraciones éticas
- La ausencia de alerta no prueba ausencia de fuego (ver FRP₅₀).
- Cada alerta se entrega con su ficha (`gobernanza/ficha_alerta.py`): huella, corroboración, detectabilidad local y avisos de uso.
- Controles de procedimiento implementados y probados en `gobernanza/flujo.py` y `tests/test_gobernanza.py`; no validados con una institución.
"""
(G / "FICHA_MODELO.md").write_text(ficha_modelo)
print(f"\n4) Ficha de modelo: {G / 'FICHA_MODELO.md'}")
print("=" * 70)
