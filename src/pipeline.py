"""Orquestación: de los CSV crudos a la tabla de eventos con Ŷ y grupos."""
import itertools
from dataclasses import replace

import pandas as pd

import config as C
from src.carga import preparar
from src.emparejamiento import emparejar, emparejar_cobertura
from src import cobertura as COB
from src.eventos import formar_eventos, tabla_eventos
from src.metricas import agregar_grupos
from src.pasadas import asignar_pasadas, parear_pasadas


def cargar(ruta_modis=C.ARCHIVO_MODIS, ruta_viirs=C.ARCHIVO_VIIRS, p=C.BASE):
    modis, viirs = preparar(ruta_modis, ruta_viirs, C.BBOX, C.FECHA_INICIO,
                            C.FECHA_FIN, p.excluir_viirs_baja_conf)
    modis = asignar_pasadas(modis, p.gap_pasada_min, "M")
    viirs = asignar_pasadas(viirs, p.gap_pasada_min, "V")
    return modis, viirs


def cargar_granulos(ruta=C.ARCHIVO_GRANULOS):
    """Huellas MYD14 en caché. Si faltan y la configuración exige cobertura, avisa."""
    if C.OBSERVABILIDAD != "cobertura":
        return None
    if not ruta.exists():
        raise FileNotFoundError(
            f"No existe {ruta}. Ejecuta primero descargar_firms.descargar_cobertura() "
            "(consulta pública al catálogo CMR de la NASA) o fija OBSERVABILIDAD='proxy'.")
    return COB.cargar_granulos(ruta)


def correr(modis, viirs, p: C.Parametros, _cache_eventos=None, granulos=None, cortes=None):
    lat0 = (C.BBOX["lat_min"] + C.BBOX["lat_max"]) / 2
    lon0 = (C.BBOX["lon_min"] + C.BBOX["lon_max"]) / 2

    clave = p.eps_cluster_km
    if _cache_eventos is not None and clave in _cache_eventos:
        vpx, ev = _cache_eventos[clave]
    else:
        vpx = formar_eventos(viirs, p.eps_cluster_km)
        ev = tabla_eventos(vpx)
        if _cache_eventos is not None:
            _cache_eventos[clave] = (vpx, ev)

    if granulos is not None:
        ev, modis_emp, pares, diag = emparejar_cobertura(vpx, ev, modis, granulos, p, lat0, lon0)
        # Control de consistencia: si casi ninguna detección MODIS cae en las órbitas
        # de los gránulos, los gránulos no corresponden a estos datos (p. ej. se usaron
        # los gránulos reales con datos sintéticos o al revés).
        n_aqua = int(modis["sat_norm"].isin(["aqua", "a"]).sum()) if "sat_norm" in modis else len(modis)
        frac = diag.get("modis_en_orbitas", 0) / max(n_aqua, 1)
        diag["frac_modis_en_orbitas"] = frac
        if frac < 0.5:
            import warnings
            warnings.warn(f"Solo {frac:.0%} de las detecciones MODIS Aqua caen en órbitas de los "
                          "gránulos cargados: ¿archivo de gránulos equivocado? (--granulos)")
    else:
        pares = parear_pasadas(vpx, modis, p.dt_max_min)
        ev, modis_emp = emparejar(vpx, ev, modis, pares, p, lat0, lon0)
        diag = dict(observabilidad="proxy")
    ev = agregar_grupos(ev, cortes)
    ev.attrs["diag"] = diag
    return ev, modis_emp, pares


def configuraciones_sensibilidad():
    """Malla regla × k × eps (18) + variantes de pasadas y de calidad de la referencia."""
    nombres = list(C.MALLA_SENSIBILIDAD)
    confs = [replace(C.BASE, **dict(zip(nombres, v)))
             for v in itertools.product(*C.MALLA_SENSIBILIDAD.values())]
    confs += [replace(C.BASE, **cambio) for cambio in C.VARIANTES_SENSIBILIDAD]
    return confs


def sensibilidad(ruta_modis, ruta_viirs, cortes, n_boot=C.N_BOOTSTRAP, semilla=C.SEMILLA,
                 granulos=None, datos_base=None):
    """
    Recalcula el contraste prerregistrado C = TPR(Q4) − TPR(Q1) en cada
    configuración, con los MISMOS cortes de FRP en MW (los de la base) y bootstrap
    bidireccional día × celda. Criterio de robustez fijado de antemano:
    la disparidad es material (IC95 bajo de C > δ) y el orden Q1<Q2<Q3<Q4 se mantiene.
    """
    from src import inferencia as INF
    filas, cargas = [], {}
    for p in configuraciones_sensibilidad():
        clave_carga = (p.gap_pasada_min, p.excluir_viirs_baja_conf)
        if clave_carga not in cargas:
            if datos_base is not None and clave_carga == (C.BASE.gap_pasada_min,
                                                         C.BASE.excluir_viirs_baja_conf):
                cargas[clave_carga] = (*datos_base, {})
            else:
                cargas[clave_carga] = (*cargar(ruta_modis, ruta_viirs, p), {})
        modis, viirs, cache = cargas[clave_carga]
        ev, _, _ = correr(modis, viirs, p, cache, granulos)
        d = INF.preparar(ev, cortes)
        base = INF.contraste(d)
        r = INF.resumen_bootstrap(INF.bootstrap(d, "bidireccional", n_boot, semilla))
        filas.append(dict(config=p.etiqueta_larga(), es_base=(p == C.BASE),
                          regla=p.regla, k=p.k, eps_cluster_km=p.eps_cluster_km,
                          gap_pasada_min=p.gap_pasada_min,
                          excluir_viirs_baja_conf=p.excluir_viirs_baja_conf,
                          n_eventos=len(d), **base,
                          C_IC95_bajo=r["C_IC95_bajo"], C_IC95_alto=r["C_IC95_alto"]))
    df = pd.DataFrame(filas)
    df["material"] = df["C_IC95_bajo"] > INF.DELTA_RELEVANCIA
    df["robusta"] = df["material"] & df["monotono"]
    return df
