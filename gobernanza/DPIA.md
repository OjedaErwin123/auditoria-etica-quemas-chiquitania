# Evaluación de impacto en la protección de datos (EIPD/DPIA) — SAQ-M

**Estado:** borrador académico para un sistema hipotético. No es asesoría legal; una implementación real requiere revisión jurídica y la participación de las personas afectadas.

## 1. Descripción del tratamiento

| Elemento | Descripción |
|---|---|
| Finalidad | Priorizar la verificación de campo de quemas y la asignación de brigadas. **No** sancionar automáticamente. |
| Datos de entrada | Detecciones satelitales públicas (NASA FIRMS): coordenadas, hora, FRP, geometría del píxel. No son datos personales por sí mismos. |
| Dato personal inferido | El **cruce de una alerta con el catastro** identifica un predio y a su titular (persona, familia o comunidad). Ese cruce convierte un dato ambiental en un dato personal. |
| Datos personales tratados | Identificación del predio, nombre del titular, contacto para notificación, acta de verificación, fotografías de campo, apelación. |
| Categorías especiales | Posible pertenencia a pueblos indígenas o comunidades campesinas (territorios colectivos). Tratamiento reforzado. |
| Personas afectadas | Titulares de predios rurales, comunidades, inspectores (sus acciones quedan registradas). |
| Escala | Todo el territorio vigilado, de forma continua, sin conocimiento de las personas observadas. |

## 2. Flujo de datos

```
FIRMS (público) ──► alerta + ficha (ubicación pública redondeada a 0.1°)
                        │
                        ├─► [verificador asignado] ──► cruce con catastro ──► BÓVEDA (token)
                        │                                                     │
                        └─► REGISTRO de auditoría (solo token, nunca datos) ◄─┘
                                       │
            notificación al titular ◄──┤──► apelación ──► revisor independiente
                                       │
                         retención vencida ──► borrado en bóveda (queda registrado)
```

Implementación: `gobernanza/registro.py` (registro encadenado por hash, bóveda, retención) y `gobernanza/flujo.py` (quién puede hacer qué y cuándo).

## 3. Base jurídica (Bolivia)

- La Constitución reconoce el derecho a la privacidad e intimidad (art. 21, num. 2) y la acción de protección de privacidad (art. 130).
- Bolivia no tiene una ley integral de protección de datos personales ni una autoridad de control; existe un anteproyecto elaborado por la AGETIC (2024) cuyo estado debe verificarse.
- Por eso este diseño adopta como estándar mínimo los principios de la Recomendación de la UNESCO (2021) y los del anteproyecto: finalidad, minimización, proporcionalidad, seguridad, transparencia y derechos de las personas.
- La potestad sancionatoria y su procedimiento dependen de la normativa forestal y administrativa vigente, que debe revisarse en una implementación real.

## 4. Necesidad y proporcionalidad

| Principio | Medida en el diseño | Control en código |
|---|---|---|
| Finalidad | Uso prohibido para sanción automática y para certificar cumplimiento | `uso_prohibido` en la ficha; `certificar_cumplimiento` siempre falla (C3) |
| Minimización | El catastro solo se consulta para alertas en verificación | `acceder_catastro` exige estado y rol (C5) |
| Separación | Datos personales en una bóveda; el registro guarda solo un token | `BovedaDatosPersonales`; prueba `test_C5_acceso_al_catastro` |
| Exactitud | Verificación de campo con evidencia mínima antes de cualquier acto | `registrar_verificacion` (C1) |
| Retención limitada | 30 días para casos descartados, 365 días para cerrados (propuesta) | `aplicar_retencion`; prueba `test_C6_retencion` |
| Transparencia | Ficha de alerta y ficha de modelo públicas; ubicación pública redondeada | `ficha_alerta.py`, `FICHA_MODELO.md` |
| Derechos | Notificación con paquete de evidencia, apelación con plazo y revisor independiente | `notificar`, `apelar`, `decidir` (C2, C4) |
| Rendición de cuentas | Registro a prueba de manipulación de toda acción, permitida o denegada | `RegistroAuditoria.verificar()` |

## 5. Riesgos para las personas

| Riesgo | Probabilidad | Impacto | Medidas | Riesgo residual |
|---|---|---|---|---|
| Reidentificación de titulares desde la ubicación pública | Media: predios grandes pueden reconocerse aun con 0.1° | Alto | Redondeo; publicación agregada; ubicación exacta solo interna | **Medio**: evaluar agregación por municipio |
| Sanción por una alerta errónea | Media | Alto | Verificación con evidencia (C1), separación de funciones (C2), apelación (C4) | Bajo, si se cumple el procedimiento |
| Uso de la no detección para acreditar cumplimiento | Media | Alto | Bloqueo C3; aviso en cada ficha | Bajo en el sistema; **no** controla usos externos |
| Vigilancia continua sin conocimiento | Alta | Medio | Transparencia, finalidad limitada, consulta a comunidades | **Alto**: inherente al monitoreo satelital |
| Acceso indebido al catastro | Media | Alto | Roles, estados, registro y auditoría | Bajo-medio: depende de la seguridad de la plataforma |
| Brecha de datos de la bóveda | Baja | Alto | Retención corta, separación, respuesta a incidentes | Medio: no se implementó cifrado ni control de acceso de infraestructura |
| Sesgo distributivo (menor detección de quemas de baja FRP) | Alta (medido) | Alto | VIIRS como fuente primaria; diagnóstico IPW | Medio: no se evaluó la relación con grupos sociales |

## 6. Derechos de las personas
- **Información:** cada notificación incluye la ficha de alerta, el acta de verificación y las fotografías.
- **Acceso y rectificación:** solicitud al responsable de datos; respuesta en un plazo a definir por norma.
- **Oposición y apelación:** apelación dentro de 15 días (propuesta) ante un revisor que no participó en el caso.
- **Supresión:** borrado automático al vencer la retención, salvo procedimiento abierto.

## 7. Lo que falta para un despliegue real
1. Revisión jurídica de la base legal, los plazos y la potestad sancionatoria.
2. Consulta previa con comunidades indígenas y campesinas afectadas.
3. Seguridad de infraestructura: cifrado de la bóveda, gestión de identidades, copias de respaldo.
4. Designación formal de un responsable de protección de datos.
5. Prueba piloto del procedimiento con inspectores reales y evaluación de su carga de trabajo.
