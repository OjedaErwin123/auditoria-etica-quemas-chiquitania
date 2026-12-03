"""
Ficha de alerta: la explicación local que acompaña a cada alerta (medida M4).

Una alerta del SAQ-M es una detección MODIS. La ficha responde, para quien la
recibe (inspector) y para quien es afectado (titular del predio):
  1. ¿Dónde puede estar el fuego?  -> huella del píxel (scan × track), no un punto.
  2. ¿Qué tan segura es?           -> confianza MODIS y corroboración VIIRS.
  3. ¿Qué no vio el sistema aquí?  -> FRP50 en esa geometría y P(detección) para
                                      fuegos de 5, 10 y 50 MW, con IC 95 %.
  4. ¿Para qué NO sirve?            -> avisos fijos: no prueba infracción ni autoría;
                                      la ausencia de alerta no prueba cumplimiento.
La ubicación pública se redondea a 0.1° (~11 km); la exacta solo existe en la
versión interna, cuyo acceso queda registrado (ver registro.py).
"""
import hashlib
import json

import numpy as np
import pandas as pd

from gobernanza import modelo_deteccion as MD

R_KM = 6371.0088
EPS_KM = 0.1
DT_MAX_MIN = 50
FRP_REFERENCIA = (5.0, 10.0, 50.0)
NO_CORRESPONDENCIA = 0.187   # fracción de detecciones MODIS sin píxel VIIRS (resultado de la auditoría)

AVISOS = [
    "Esta alerta indica una anomalía térmica detectada por satélite. NO prueba una infracción ni identifica a su autor.",
    "Requiere verificación de campo antes de cualquier acto administrativo. No puede usarse para sanción automática.",
    "La AUSENCIA de alerta no prueba ausencia de fuego ni cumplimiento: ver la sección de detectabilidad.",
    f"En la auditoría de 2019, el {NO_CORRESPONDENCIA:.1%} de las detecciones MODIS no tuvo un píxel VIIRS coincidente "
    "(no correspondencia entre sensores; no equivale a tasa de falsas alarmas).",
]


def _id(lat, lon, t):
    return "SAQ-" + hashlib.sha256(f"{lat:.5f}|{lon:.5f}|{t}".encode()).hexdigest()[:10].upper()


def corroboracion_viirs(det, viirs):
    """Estado de corroboración con VIIRS en ±50 min por solapamiento de huellas (k = 1)."""
    if viirs is None or len(viirs) == 0:
        return dict(estado="sin datos VIIRS", n_pixeles=0)
    t = pd.Timestamp(det["t"])
    dt = (pd.to_datetime(viirs["t"]) - t).abs().dt.total_seconds() / 60
    v = viirs[dt <= DT_MAX_MIN]
    if len(v) == 0:
        return dict(estado="sin pasada VIIRS en ±50 min", n_pixeles=0)
    phi = np.radians((v["latitude"] + det["latitude"]) / 2)
    dx = R_KM * np.cos(phi) * np.radians(v["longitude"] - det["longitude"])
    dy = R_KM * np.radians(v["latitude"] - det["latitude"])
    ok = (dx.abs() <= (det["scan"] + v["scan"]) / 2 + EPS_KM) & (dy.abs() <= (det["track"] + v["track"]) / 2 + EPS_KM)
    n = int(ok.sum())
    return dict(estado="corroborada por VIIRS" if n else "NO corroborada por VIIRS (pasada disponible)",
                n_pixeles=n, frp_viirs_MW=float(v.loc[ok, "frp"].sum()) if n else None)


def generar(det: dict, modelo: dict, viirs: pd.DataFrame | None = None) -> dict:
    """det: fila FIRMS MODIS con latitude, longitude, t, scan, track, frp, confidence, daynight."""
    noche = 1 if det["daynight"] == "N" else 0
    scan = float(det["scan"])
    f50, f50_lo, f50_hi = MD.frp50(modelo, scan, noche)
    p, lo, hi = MD.prob_deteccion(modelo, np.array(FRP_REFERENCIA), scan, noche)
    t = str(pd.Timestamp(det["t"]))
    ficha = dict(
        id=_id(det["latitude"], det["longitude"], t),
        estado="EMITIDA",
        uso_permitido="priorización y verificación de campo",
        uso_prohibido="sanción automática; prueba de cumplimiento por ausencia de alerta",
        fecha_hora_utc=t,
        momento="noche" if noche else "día",
        ubicacion_publica=dict(lat=round(float(det["latitude"]), 1), lon=round(float(det["longitude"]), 1),
                               nota="redondeada a 0.1° (~11 km) para publicación"),
        ubicacion_interna=dict(lat=float(det["latitude"]), lon=float(det["longitude"]),
                               nota="acceso restringido y registrado"),
        huella=dict(scan_km=scan, track_km=float(det["track"]), area_km2=round(scan * float(det["track"]), 2),
                    nota="el fuego puede estar en cualquier punto de este rectángulo"),
        senal=dict(frp_modis_MW=float(det["frp"]), confianza_modis=det.get("confidence")),
        corroboracion=corroboracion_viirs(det, viirs),
        detectabilidad=dict(
            frp50_MW=round(f50, 1), frp50_IC95=[round(f50_lo, 1), round(f50_hi, 1)],
            p_deteccion={f"{int(f)} MW": dict(p=round(float(a), 3), IC95=[round(float(b), 3), round(float(c), 3)])
                         for f, a, b, c in zip(FRP_REFERENCIA, p, lo, hi)},
            lectura=(f"Con esta geometría ({scan:.1f} km de píxel, {'noche' if noche else 'día'}), el sistema detecta "
                     f"la mitad de los fuegos de unos {f50:.0f} MW (FRP VIIRS). Fuegos más débiles en esta zona y pasada "
                     "probablemente no generan alerta."),
            fuera_de_rango_del_modelo=MD.fuera_de_rango(modelo, scan),
        ),
        avisos=AVISOS,
        modelo=dict(version=modelo.get("version"), sha256_datos=modelo.get("sha256_datos"),
                    periodo_ajuste=modelo.get("periodo")),
    )
    return ficha


def a_markdown(f: dict, publica=True) -> str:
    u = f["ubicacion_publica"] if publica else f["ubicacion_interna"]
    d = f["detectabilidad"]
    filas = "\n".join(f"| {k} | {v['p']:.0%} | [{v['IC95'][0]:.0%}; {v['IC95'][1]:.0%}] |"
                      for k, v in d["p_deteccion"].items())
    c = f["corroboracion"]
    return f"""### Alerta {f['id']} · {f['estado']}

**{f['fecha_hora_utc']} UTC · {f['momento']}** · ubicación {'pública' if publica else 'INTERNA'}: {u['lat']}, {u['lon']} ({u['nota']})

- **Huella:** {f['huella']['scan_km']:.1f} × {f['huella']['track_km']:.1f} km ({f['huella']['area_km2']} km²): {f['huella']['nota']}.
- **Señal:** FRP MODIS {f['senal']['frp_modis_MW']} MW · confianza MODIS {f['senal']['confianza_modis']}
- **Corroboración:** {c['estado']}{f" ({c['n_pixeles']} píxeles)" if c.get('n_pixeles') else ''}
- **Uso permitido:** {f['uso_permitido']} · **prohibido:** {f['uso_prohibido']}

**Lo que el sistema no ve aquí.** {d['lectura']} FRP₅₀ = {d['frp50_MW']} MW (IC 95 % {d['frp50_IC95'][0]}–{d['frp50_IC95'][1]}).{' ⚠ Geometría fuera del rango del modelo.' if d['fuera_de_rango_del_modelo'] else ''}

| Fuego de | P(detección) | IC 95 % |
|---|---|---|
{filas}

{chr(10).join('> ' + a for a in f['avisos'])}
"""


def a_json(f: dict) -> str:
    return json.dumps(f, ensure_ascii=False, indent=2)
