"""
Registro de auditoría a prueba de manipulación y bóveda de datos personales.

Registro (JSON Lines, solo agregar): cada entrada guarda el hash SHA-256 de la
anterior. Modificar, borrar o reordenar una entrada rompe la cadena y
verificar() lo detecta. El esquema está en gobernanza/esquema_registro.json.

Bóveda: los datos personales (predio, titular, contacto) no van al registro;
van a la bóveda y el registro solo guarda un token. Así la retención y el
borrado (aplicar_retencion) no rompen la cadena del registro.
"""
import hashlib
import json
import uuid
from datetime import datetime, timedelta
from pathlib import Path

ESQUEMA = json.loads((Path(__file__).parent / "esquema_registro.json").read_text())
GENESIS = "0" * 64


def _hash(entrada: dict) -> str:
    cuerpo = {k: v for k, v in entrada.items() if k != "hash"}
    return hashlib.sha256(json.dumps(cuerpo, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


class RegistroAuditoria:
    def __init__(self, ruta: Path | None = None):
        self.ruta = Path(ruta) if ruta else None
        self.entradas: list[dict] = []
        if self.ruta and self.ruta.exists():
            self.entradas = [json.loads(l) for l in self.ruta.read_text().splitlines() if l.strip()]

    def agregar(self, *, ts: datetime, actor: str, rol: str, accion: str, alerta_id: str | None,
                detalle: dict | None = None) -> dict:
        e = dict(seq=len(self.entradas), ts=ts.isoformat(), actor=actor, rol=rol, accion=accion,
                 alerta_id=alerta_id, detalle=detalle or {},
                 hash_prev=self.entradas[-1]["hash"] if self.entradas else GENESIS)
        e["hash"] = _hash(e)
        validar_esquema(e)
        self.entradas.append(e)
        if self.ruta:
            with self.ruta.open("a") as f:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        return e

    def verificar(self) -> tuple[bool, str]:
        prev = GENESIS
        for i, e in enumerate(self.entradas):
            if e.get("seq") != i:
                return False, f"secuencia rota en la entrada {i}"
            if e.get("hash_prev") != prev:
                return False, f"cadena rota en la entrada {i}"
            if _hash(e) != e.get("hash"):
                return False, f"contenido alterado en la entrada {i}"
            prev = e["hash"]
        return True, f"{len(self.entradas)} entradas íntegras"

    def de_alerta(self, alerta_id):
        return [e for e in self.entradas if e["alerta_id"] == alerta_id]


def validar_esquema(e: dict):
    try:
        import jsonschema
        jsonschema.validate(e, ESQUEMA)
    except ImportError:                      # validación mínima sin dependencia
        faltan = [k for k in ESQUEMA["required"] if k not in e]
        if faltan or e["accion"] not in ESQUEMA["properties"]["accion"]["enum"]:
            raise ValueError(f"entrada inválida: faltan {faltan} o acción desconocida")


class BovedaDatosPersonales:
    """Almacén separado de datos personales con retención y borrado."""

    def __init__(self):
        self._datos: dict[str, dict] = {}

    def guardar(self, datos: dict, ts: datetime) -> str:
        token = "tok_" + uuid.uuid4().hex[:12]
        self._datos[token] = dict(datos=datos, creado=ts)
        return token

    def leer(self, token: str) -> dict | None:
        r = self._datos.get(token)
        return None if r is None else r["datos"]

    def borrar(self, token: str):
        self._datos.pop(token, None)

    def __len__(self):
        return len(self._datos)


# Plazos de retención PROPUESTOS (días desde el cierre); requieren validación legal
RETENCION_DIAS = {"DESCARTADA": 30, "CERRADA": 365}


def aplicar_retencion(boveda: BovedaDatosPersonales, casos: dict, hoy: datetime, registro: RegistroAuditoria,
                      actor="sistema"):
    """
    Borra de la bóveda los datos personales de casos cerrados cuyo plazo venció.
    casos: {alerta_id: {"estado", "cerrado_en", "token"}}. El borrado queda registrado.
    """
    borrados = []
    for aid, c in casos.items():
        plazo = RETENCION_DIAS.get(c.get("estado_final", ""), None)
        if plazo is None or c.get("token") is None or c.get("cerrado_en") is None:
            continue
        if hoy - c["cerrado_en"] >= timedelta(days=plazo) and boveda.leer(c["token"]) is not None:
            boveda.borrar(c["token"])
            registro.agregar(ts=hoy, actor=actor, rol="sistema", accion="borrado_por_retencion",
                             alerta_id=aid, detalle={"token": c["token"], "plazo_dias": plazo})
            borrados.append(aid)
    return borrados
