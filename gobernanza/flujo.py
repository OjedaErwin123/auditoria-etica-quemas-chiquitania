"""
Procedimiento de verificación, notificación y apelación (SOP) como máquina de
estados. Cada control del informe se hace cumplir aquí y se prueba en
tests/test_gobernanza.py:

  C1  Ninguna decisión sin verificación de campo con evidencia.
  C2  Separación de funciones: quien verifica no decide; quien revisa una
      apelación no participó antes en el caso.
  C3  La ausencia de alerta no certifica cumplimiento (certificar_cumplimiento falla siempre).
  C4  Plazo de apelación: no se decide antes de que venza; no se apela después.
  C5  Acceso al catastro solo por roles autorizados, en estados autorizados, y registrado.
  C6  Los datos personales viven en la bóveda (retención y borrado, ver registro.py).
Toda acción, permitida o denegada, queda en el registro encadenado.

Estados:  EMITIDA → EN_VERIFICACION → {DESCARTADA, CONFIRMADA}
          CONFIRMADA → NOTIFICADA → {APELADA → DECIDIDA, DECIDIDA} → CERRADA
          DESCARTADA → CERRADA
Plazos PROPUESTOS (requieren validación institucional y legal).
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from gobernanza.registro import BovedaDatosPersonales, RegistroAuditoria

PLAZOS = dict(verificacion=timedelta(hours=72), apelacion=timedelta(days=15))
DECISIONES = {"sin_sancion", "medida_correctiva", "sancion"}
EVIDENCIA_MINIMA = {"fecha_visita", "coordenadas", "observacion"}


class TransicionInvalida(Exception):
    pass


@dataclass
class Caso:
    alerta_id: str
    estado: str = "EMITIDA"
    verificador: str | None = None
    confirmado_por: str | None = None
    notificado_por: str | None = None
    decisor: str | None = None
    token: str | None = None
    vence_verificacion: datetime | None = None
    vence_apelacion: datetime | None = None
    cerrado_en: datetime | None = None
    estado_final: str | None = None
    participantes: set = field(default_factory=set)


class Flujo:
    def __init__(self, registro: RegistroAuditoria | None = None, boveda: BovedaDatosPersonales | None = None,
                 plazos=PLAZOS):
        self.reg = registro or RegistroAuditoria()
        self.boveda = boveda or BovedaDatosPersonales()
        self.plazos = plazos
        self.casos: dict[str, Caso] = {}

    # ------------------------------------------------------------ utilidades
    def _denegar(self, caso, actor, rol, ts, motivo):
        self.reg.agregar(ts=ts, actor=actor, rol=rol, accion="acceso_denegado",
                         alerta_id=caso.alerta_id if caso else None, detalle={"motivo": motivo})
        raise TransicionInvalida(motivo)

    def _exigir(self, cond, caso, actor, rol, ts, motivo):
        if not cond:
            self._denegar(caso, actor, rol, ts, motivo)

    # ------------------------------------------------------------- acciones
    def emitir(self, ficha: dict, ts: datetime) -> Caso:
        c = Caso(alerta_id=ficha["id"])
        self.casos[c.alerta_id] = c
        self.reg.agregar(ts=ts, actor="saq-m", rol="sistema", accion="alerta_emitida", alerta_id=c.alerta_id,
                         detalle={"corroboracion": ficha["corroboracion"]["estado"],
                                  "frp50_MW": ficha["detectabilidad"]["frp50_MW"]})
        return c

    def asignar(self, c: Caso, coordinador: str, verificador: str, ts: datetime):
        self._exigir(c.estado == "EMITIDA", c, coordinador, "coordinador", ts, f"no se asigna en estado {c.estado}")
        c.estado, c.verificador = "EN_VERIFICACION", verificador
        c.vence_verificacion = ts + self.plazos["verificacion"]
        c.participantes |= {coordinador, verificador}
        self.reg.agregar(ts=ts, actor=coordinador, rol="coordinador", accion="verificacion_asignada",
                         alerta_id=c.alerta_id, detalle={"verificador": verificador,
                                                         "vence": c.vence_verificacion.isoformat()})

    def acceder_catastro(self, c: Caso, actor: str, rol: str, ts: datetime, datos_predio: dict) -> str:
        """C5: cruce con catastro solo para casos en verificación o posteriores, por roles autorizados."""
        permitido = ((rol == "verificador" and actor == c.verificador and c.estado in {"EN_VERIFICACION", "CONFIRMADA"})
                     or (rol == "jefe_legal" and c.estado in {"CONFIRMADA", "NOTIFICADA"}))
        self._exigir(permitido, c, actor, rol, ts, f"acceso al catastro no autorizado ({rol}, estado {c.estado})")
        c.token = self.boveda.guardar(datos_predio, ts)
        self.reg.agregar(ts=ts, actor=actor, rol=rol, accion="acceso_catastro", alerta_id=c.alerta_id,
                         detalle={"token": c.token})
        return c.token

    def registrar_verificacion(self, c: Caso, actor: str, ts: datetime, resultado: str, evidencia: dict):
        """C1: resultado de campo con evidencia mínima; solo el verificador asignado."""
        self._exigir(c.estado == "EN_VERIFICACION", c, actor, "verificador", ts, f"no se verifica en estado {c.estado}")
        self._exigir(actor == c.verificador, c, actor, "verificador", ts, "solo el verificador asignado registra el resultado")
        faltan = EVIDENCIA_MINIMA - set(evidencia)
        self._exigir(not faltan, c, actor, "verificador", ts, f"evidencia incompleta: faltan {sorted(faltan)}")
        if resultado == "confirmada":
            self._exigir(len(evidencia.get("fotos", [])) >= 1, c, actor, "verificador", ts,
                         "una confirmación exige al menos una fotografía georreferenciada")
            c.estado, c.confirmado_por = "CONFIRMADA", actor
            accion = "verificacion_confirmada"
        elif resultado == "descartada":
            c.estado = "DESCARTADA"
            accion = "verificacion_descartada"
        else:
            self._denegar(c, actor, "verificador", ts, f"resultado desconocido: {resultado}")
        fuera_de_plazo = ts > c.vence_verificacion
        self.reg.agregar(ts=ts, actor=actor, rol="verificador", accion=accion, alerta_id=c.alerta_id,
                         detalle={"evidencia": {k: v for k, v in evidencia.items() if k != "datos_personales"},
                                  "fuera_de_plazo": fuera_de_plazo})

    def notificar(self, c: Caso, actor: str, ts: datetime):
        self._exigir(c.estado == "CONFIRMADA", c, actor, "jefe_legal", ts, f"no se notifica en estado {c.estado}")
        self._exigir(c.token is not None, c, actor, "jefe_legal", ts, "no hay titular identificado (cruce con catastro)")
        c.estado, c.notificado_por = "NOTIFICADA", actor
        c.vence_apelacion = ts + self.plazos["apelacion"]
        c.participantes.add(actor)
        self.reg.agregar(ts=ts, actor=actor, rol="jefe_legal", accion="notificacion_enviada", alerta_id=c.alerta_id,
                         detalle={"vence_apelacion": c.vence_apelacion.isoformat(), "token": c.token,
                                  "paquete_evidencia": ["ficha de alerta", "acta de verificación", "fotografías"]})

    def apelar(self, c: Caso, actor: str, ts: datetime, motivo: str):
        self._exigir(c.estado == "NOTIFICADA", c, actor, "titular", ts, f"no se apela en estado {c.estado}")
        self._exigir(ts <= c.vence_apelacion, c, actor, "titular", ts, "plazo de apelación vencido")
        c.estado = "APELADA"
        self.reg.agregar(ts=ts, actor=actor, rol="titular", accion="apelacion_presentada", alerta_id=c.alerta_id,
                         detalle={"motivo": motivo})

    def decidir(self, c: Caso, actor: str, rol: str, ts: datetime, decision: str, fundamento: str):
        self._exigir(decision in DECISIONES, c, actor, rol, ts, f"decisión desconocida: {decision}")
        if c.estado == "APELADA":
            self._exigir(rol == "revisor_independiente", c, actor, rol, ts, "una apelación la resuelve un revisor independiente")
            self._exigir(actor not in c.participantes, c, actor, rol, ts, "el revisor no puede haber participado en el caso (C2)")
            accion = "apelacion_resuelta"
        elif c.estado == "NOTIFICADA":
            self._exigir(rol == "jefe_legal", c, actor, rol, ts, "solo jefe_legal decide sin apelación")
            self._exigir(ts > c.vence_apelacion, c, actor, rol, ts, "no se decide antes de que venza el plazo de apelación (C4)")
            accion = "decision_emitida"
        else:
            self._denegar(c, actor, rol, ts, f"no se decide en estado {c.estado}: falta verificación o notificación (C1)")
        self._exigir(actor != c.verificador and actor != c.confirmado_por, c, actor, rol, ts,
                     "quien verificó no puede decidir (C2)")
        self._exigir(bool(fundamento and fundamento.strip()), c, actor, rol, ts, "la decisión exige fundamento escrito")
        c.estado, c.decisor = "DECIDIDA", actor
        c.participantes.add(actor)
        self.reg.agregar(ts=ts, actor=actor, rol=rol, accion=accion, alerta_id=c.alerta_id,
                         detalle={"decision": decision, "fundamento": fundamento})

    def cerrar(self, c: Caso, actor: str, ts: datetime):
        self._exigir(c.estado in {"DESCARTADA", "DECIDIDA"}, c, actor, "coordinador", ts, f"no se cierra en estado {c.estado}")
        c.estado_final = "DESCARTADA" if c.estado == "DESCARTADA" else "CERRADA"
        c.estado, c.cerrado_en = "CERRADA", ts
        self.reg.agregar(ts=ts, actor=actor, rol="coordinador", accion="caso_cerrado", alerta_id=c.alerta_id,
                         detalle={"estado_final": c.estado_final})

    def certificar_cumplimiento(self, predio: str, actor: str, ts: datetime):
        """C3: el sistema nunca certifica cumplimiento por ausencia de alertas."""
        self.reg.agregar(ts=ts, actor=actor, rol="coordinador", accion="acceso_denegado", alerta_id=None,
                         detalle={"motivo": "intento de certificar cumplimiento por ausencia de alerta"})
        raise TransicionInvalida("La ausencia de alerta no prueba ausencia de fuego ni cumplimiento (C3).")

    def casos_para_retencion(self):
        return {a: dict(estado_final=c.estado_final, cerrado_en=c.cerrado_en, token=c.token)
                for a, c in self.casos.items() if c.estado == "CERRADA"}
