"""Pruebas de los controles de gobernanza (C1–C6), del registro y de la ficha de alerta."""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gobernanza import ficha_alerta as FA
from gobernanza import modelo_deteccion as MD
from gobernanza.flujo import Flujo, TransicionInvalida
from gobernanza.registro import RegistroAuditoria, aplicar_retencion

T0 = datetime(2019, 8, 20, 18, 0)
# Coeficientes del modelo real (redondeados) con una covarianza diagonal pequeña
MODELO = dict(version="test", coef=[-2.25, 2.49, -0.75, -0.64, 0.075],
              cov=np.diag([0.04, 0.005, 0.005, 0.009, 0.002]).tolist(), rango_scan_km=[1.0, 4.8],
              periodo=["2019-07-01", "2019-10-30"])
DET = dict(latitude=-16.8123, longitude=-60.4567, t="2019-08-20 17:35", scan=1.4, track=1.2,
           frp=35.2, confidence=82, daynight="D")
EVID = dict(fecha_visita="2019-08-21", coordenadas=[-16.8121, -60.4570], observacion="quema activa en pastizal",
            fotos=["IMG_001.jpg"])


@pytest.fixture
def flujo():
    return Flujo()


@pytest.fixture
def ficha():
    return FA.generar(DET, MODELO)


def avanzar_hasta_notificada(f, ficha, t=T0):
    c = f.emitir(ficha, t)
    f.asignar(c, "coord1", "insp1", t + timedelta(hours=1))
    f.acceder_catastro(c, "insp1", "verificador", t + timedelta(hours=2), {"predio": "P-123", "titular": "X"})
    f.registrar_verificacion(c, "insp1", t + timedelta(hours=20), "confirmada", EVID)
    f.notificar(c, "legal1", t + timedelta(days=1))
    return c


def denegaciones(f):
    return [e for e in f.reg.entradas if e["accion"] == "acceso_denegado"]


# ---------------------------------------------------------------- registro
def test_registro_integro_y_detecta_alteracion(tmp_path):
    r = RegistroAuditoria(tmp_path / "log.jsonl")
    for i in range(5):
        r.agregar(ts=T0 + timedelta(minutes=i), actor="a", rol="sistema", accion="alerta_emitida", alerta_id=f"A{i}")
    assert r.verificar()[0]
    r2 = RegistroAuditoria(tmp_path / "log.jsonl")          # relectura desde disco
    assert r2.verificar()[0]
    r2.entradas[2]["detalle"] = {"alterado": True}
    ok, msg = r2.verificar()
    assert not ok and "entrada 2" in msg


def test_registro_detecta_borrado():
    r = RegistroAuditoria()
    for i in range(4):
        r.agregar(ts=T0, actor="a", rol="sistema", accion="alerta_emitida", alerta_id=f"A{i}")
    del r.entradas[1]
    assert not r.verificar()[0]


def test_esquema_rechaza_accion_desconocida():
    r = RegistroAuditoria()
    with pytest.raises(Exception):
        r.agregar(ts=T0, actor="a", rol="sistema", accion="sancionar_automaticamente", alerta_id="A")


# ------------------------------------------------------------- flujo (SOP)
def test_camino_completo_sin_apelacion(flujo, ficha):
    c = avanzar_hasta_notificada(flujo, ficha)
    flujo.decidir(c, "legal1", "jefe_legal", T0 + timedelta(days=17), "medida_correctiva", "quema sin permiso verificada")
    flujo.cerrar(c, "coord1", T0 + timedelta(days=18))
    assert c.estado == "CERRADA" and flujo.reg.verificar()[0]
    acciones = [e["accion"] for e in flujo.reg.de_alerta(c.alerta_id)]
    assert acciones == ["alerta_emitida", "verificacion_asignada", "acceso_catastro", "verificacion_confirmada",
                        "notificacion_enviada", "decision_emitida", "caso_cerrado"]


def test_C1_no_hay_decision_sin_verificacion(flujo, ficha):
    c = flujo.emitir(ficha, T0)
    with pytest.raises(TransicionInvalida):
        flujo.decidir(c, "legal1", "jefe_legal", T0 + timedelta(days=30), "sancion", "alerta satelital")
    flujo.asignar(c, "coord1", "insp1", T0)
    with pytest.raises(TransicionInvalida):
        flujo.decidir(c, "legal1", "jefe_legal", T0 + timedelta(days=30), "sancion", "alerta satelital")
    assert len(denegaciones(flujo)) == 2 and flujo.reg.verificar()[0]


def test_C1_evidencia_minima(flujo, ficha):
    c = flujo.emitir(ficha, T0)
    flujo.asignar(c, "coord1", "insp1", T0)
    with pytest.raises(TransicionInvalida):
        flujo.registrar_verificacion(c, "insp1", T0, "confirmada", {"observacion": "vi humo"})
    with pytest.raises(TransicionInvalida):
        flujo.registrar_verificacion(c, "insp1", T0, "confirmada", {**EVID, "fotos": []})
    assert c.estado == "EN_VERIFICACION"


def test_C2_quien_verifica_no_decide(flujo, ficha):
    c = flujo.emitir(ficha, T0)
    flujo.asignar(c, "coord1", "insp1", T0)
    flujo.acceder_catastro(c, "insp1", "verificador", T0, {"predio": "P-1"})
    flujo.registrar_verificacion(c, "insp1", T0 + timedelta(hours=5), "confirmada", EVID)
    flujo.notificar(c, "legal1", T0 + timedelta(days=1))
    with pytest.raises(TransicionInvalida):
        flujo.decidir(c, "insp1", "jefe_legal", T0 + timedelta(days=20), "sancion", "fundamento")


def test_C2_revisor_de_apelacion_independiente(flujo, ficha):
    c = avanzar_hasta_notificada(flujo, ficha)
    flujo.apelar(c, "titular1", T0 + timedelta(days=5), "la quema estaba autorizada")
    with pytest.raises(TransicionInvalida):
        flujo.decidir(c, "legal1", "revisor_independiente", T0 + timedelta(days=10), "sin_sancion", "x")
    flujo.decidir(c, "rev9", "revisor_independiente", T0 + timedelta(days=10), "sin_sancion", "permiso válido")
    assert c.estado == "DECIDIDA"


def test_C3_ausencia_de_alerta_no_certifica(flujo):
    with pytest.raises(TransicionInvalida):
        flujo.certificar_cumplimiento("P-123", "coord1", T0)
    assert flujo.reg.entradas[-1]["accion"] == "acceso_denegado"


def test_C4_plazos_de_apelacion(flujo, ficha):
    c = avanzar_hasta_notificada(flujo, ficha)
    with pytest.raises(TransicionInvalida):          # demasiado pronto para decidir
        flujo.decidir(c, "legal1", "jefe_legal", T0 + timedelta(days=3), "sancion", "f")
    with pytest.raises(TransicionInvalida):          # demasiado tarde para apelar
        flujo.apelar(c, "titular1", T0 + timedelta(days=30), "tarde")


def test_C5_acceso_al_catastro(flujo, ficha):
    c = flujo.emitir(ficha, T0)
    with pytest.raises(TransicionInvalida):          # antes de la verificación
        flujo.acceder_catastro(c, "insp1", "verificador", T0, {"predio": "P"})
    flujo.asignar(c, "coord1", "insp1", T0)
    with pytest.raises(TransicionInvalida):          # rol no autorizado
        flujo.acceder_catastro(c, "coord1", "coordinador", T0, {"predio": "P"})
    with pytest.raises(TransicionInvalida):          # verificador no asignado
        flujo.acceder_catastro(c, "insp2", "verificador", T0, {"predio": "P"})
    tok = flujo.acceder_catastro(c, "insp1", "verificador", T0, {"predio": "P"})
    assert flujo.boveda.leer(tok) == {"predio": "P"}
    assert len(denegaciones(flujo)) == 3
    assert "predio" not in json.dumps(flujo.reg.entradas)     # el registro no guarda datos personales


def test_C6_retencion(flujo, ficha):
    c = flujo.emitir(ficha, T0)
    flujo.asignar(c, "coord1", "insp1", T0)
    flujo.acceder_catastro(c, "insp1", "verificador", T0, {"predio": "P"})
    flujo.registrar_verificacion(c, "insp1", T0 + timedelta(hours=3), "descartada",
                                 {k: v for k, v in EVID.items() if k != "fotos"})
    flujo.cerrar(c, "coord1", T0 + timedelta(days=1))
    assert aplicar_retencion(flujo.boveda, flujo.casos_para_retencion(), T0 + timedelta(days=10), flujo.reg) == []
    assert aplicar_retencion(flujo.boveda, flujo.casos_para_retencion(), T0 + timedelta(days=40), flujo.reg) == [c.alerta_id]
    assert flujo.boveda.leer(c.token) is None and flujo.reg.verificar()[0]


# ------------------------------------------------------ modelo y ficha
def test_modelo_monotono_y_con_incertidumbre():
    p, lo, hi = MD.prob_deteccion(MODELO, np.array([2, 10, 50, 200]), 1.0, 0)
    assert np.all(np.diff(p) > 0) and np.all(lo <= p) and np.all(p <= hi)
    p_borde = MD.prob_deteccion(MODELO, 10, 3.5, 0)[0]
    p_noche = MD.prob_deteccion(MODELO, 10, 1.0, 1)[0]
    assert p_borde < p[1] and p_noche < p[1]
    f50, a, b = MD.frp50(MODELO, 1.0, 0)
    assert a < f50 < b
    assert abs(MD.prob_deteccion(MODELO, f50, 1.0, 0)[0] - 0.5) < 1e-9


def test_ficha_contenido(ficha):
    assert ficha["estado"] == "EMITIDA"
    assert "sanción automática" in ficha["uso_prohibido"]
    assert ficha["ubicacion_publica"]["lat"] == -16.8 and ficha["ubicacion_publica"]["lon"] == -60.5
    assert any("AUSENCIA" in a for a in ficha["avisos"])
    assert ficha["corroboracion"]["estado"] == "sin datos VIIRS"
    md = FA.a_markdown(ficha)
    assert "-16.8123" not in md and "FRP₅₀" in md


def test_ficha_corroboracion_viirs():
    v = pd.DataFrame(dict(latitude=[-16.8125, -17.5], longitude=[-60.4560, -61.0], scan=[0.4, 0.4],
                          track=[0.4, 0.4], frp=[8.0, 3.0], t=["2019-08-20 17:50", "2019-08-20 17:50"]))
    assert FA.generar(DET, MODELO, v)["corroboracion"]["estado"] == "corroborada por VIIRS"
    v2 = v.iloc[[1]]
    assert FA.generar(DET, MODELO, v2)["corroboracion"]["estado"].startswith("NO corroborada")
    v3 = v.assign(t="2019-08-21 05:00")
    assert FA.generar(DET, MODELO, v3)["corroboracion"]["estado"].startswith("sin pasada")
