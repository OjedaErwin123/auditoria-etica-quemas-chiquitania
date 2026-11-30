"""Orquestación: de los CSV crudos a la tabla de eventos con Ŷ y grupos."""
import itertools
from dataclasses import replace

import pandas as pd

import config as C
from src.carga import preparar
from src.emparejamiento import emparejar
from src.eventos import formar_eventos, tabla_eventos
from src.metricas import agregar_grupos, tpr_bootstrap
from src.pasadas import asignar_pasadas, parear_pasadas


def cargar(ruta_modis=C.ARCHIVO_MODIS, ruta_viirs=C.ARCHIVO_VIIRS, p=C.BASE):
    modis, viirs = preparar(ruta_modis, ruta_viirs, C.BBOX, C.FECHA_INICIO,
                            C.FECHA_FIN, p.excluir_viirs_baja_conf)
    modis = asignar_pasadas(modis, p.gap_pasada_min, "M")
    viirs = asignar_pasadas(viirs, p.gap_pasada_min, "V")
    return modis, viirs


def correr(modis, viirs, p: C.Parametros, _cache_eventos=None):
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

    pares = parear_pasadas(vpx, modis, p.dt_max_min)
    ev, modis_emp = emparejar(vpx, ev, modis, pares, p, lat0, lon0)
    ev = agregar_grupos(ev)
    return ev, modis_emp, pares


def sensibilidad(modis, viirs, n_boot=C.N_BOOTSTRAP, semilla=C.SEMILLA):
    cache, filas = {}, []
    nombres = list(C.MALLA_SENSIBILIDAD)
    for valores in itertools.product(*C.MALLA_SENSIBILIDAD.values()):
        p = replace(C.BASE, **dict(zip(nombres, valores)))
        ev, _, _ = correr(modis, viirs, p, cache)
        tabla, res = tpr_bootstrap(ev, "grupo_frp", n_boot=n_boot, semilla=semilla)
        orden = tuple(tabla.sort_values("TPR")["grupo"])
        fila = dict(config=p.etiqueta(), es_base=(p == C.BASE),
                    **dict(zip(nombres, valores)), **res, orden=orden)
        fila.update({f"TPR {g}": v for g, v in zip(tabla["grupo"], tabla["TPR"])})
        filas.append(fila)
    df = pd.DataFrame(filas)
    orden_base = df.loc[df["es_base"], "orden"].iloc[0]
    # Criterio de robustez FIJADO DE ANTEMANO:
    #   (a) el orden de los grupos por TPR coincide con el de la config base
    #   (b) el IC95 de Δ_EO excluye 0
    df["orden_igual_base"] = df["orden"].apply(lambda o: o == orden_base)
    df["IC_excluye_0"] = df["IC95_bajo"] > 0
    df["robusta"] = df["orden_igual_base"] & df["IC_excluye_0"]
    return df.drop(columns="orden")
