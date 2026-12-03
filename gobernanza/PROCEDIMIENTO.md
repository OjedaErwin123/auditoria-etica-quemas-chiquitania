# Procedimiento operativo: verificación, notificación y apelación

Versión ejecutable: `gobernanza/flujo.py`. Pruebas: `tests/test_gobernanza.py`. Plazos y roles son **propuestas** para un sistema hipotético.

```
EMITIDA ─asignar─► EN_VERIFICACION ─┬─ descartada ─► DESCARTADA ─cerrar─► CERRADA
                                    └─ confirmada ─► CONFIRMADA ─notificar─► NOTIFICADA
NOTIFICADA ─apelar (≤ 15 d)─► APELADA ─revisor independiente─► DECIDIDA ─cerrar─► CERRADA
NOTIFICADA ─vence el plazo─► jefe legal decide ─► DECIDIDA ─cerrar─► CERRADA
```

| Paso | Quién | Requisitos (el sistema rechaza y registra si no se cumplen) | Plazo propuesto |
|---|---|---|---|
| 1. Emisión | Sistema | Ficha completa: huella, corroboración VIIRS, detectabilidad, avisos | Al recibir la pasada |
| 2. Asignación | Coordinador | Alerta en estado EMITIDA | — |
| 3. Verificación de campo | Verificador asignado | Evidencia mínima: fecha de visita, coordenadas, observación; si confirma, al menos una fotografía georreferenciada (C1) | 72 h (se registra si se excede) |
| 4. Cruce con catastro | Verificador asignado o jefe legal | Solo en verificación o después; queda en la bóveda con token (C5) | — |
| 5. Notificación | Jefe legal | Caso confirmado y titular identificado; se entrega ficha, acta y fotografías | — |
| 6. Apelación | Titular | Dentro del plazo (C4) | 15 días |
| 7. Decisión | Jefe legal (sin apelación) o revisor independiente (con apelación) | Fundamento escrito; quien verificó no decide; el revisor no participó antes (C2); sin apelación, solo después de vencido el plazo (C4) | — |
| 8. Cierre | Coordinador | Caso descartado o decidido | — |
| 9. Retención | Sistema / responsable de datos | Borrado de datos personales: 30 días (descartados), 365 días (cerrados) | Automático |

**Prohibiciones que el sistema hace cumplir**
- Decidir sin verificación de campo (C1).
- Certificar cumplimiento por ausencia de alertas (C3).
- Consultar el catastro fuera de un caso en verificación o por un rol no autorizado (C5).

**Búsqueda activa (no automatizable).** El coordinador revisa cada semana el mapa de detectabilidad (`gobernanza/mapa.py`) y programa recorridos en zonas y horarios con FRP₅₀ alta, donde el sistema no ve fuegos de baja potencia. Esta medida contrarresta el sesgo de automatización: no se trata solo de validar las alertas recibidas.
