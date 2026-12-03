# Respuesta a incidentes y reauditoría

## 1. Respuesta a incidentes

Todo incidente se registra con la acción `incidente_registrado` en el registro de auditoría.

| Id. | Incidente | Cómo se detecta | Contención inmediata | Responsable | Comunicación |
|---|---|---|---|---|---|
| I1 | Brecha de datos de la bóveda | Alerta de seguridad; accesos anómalos en el registro | Revocar credenciales; aislar la bóveda | Responsable de datos | Personas afectadas y dirección, en el plazo que fije la norma |
| I2 | Discontinuidad del sensor o de FIRMS (p. ej., fin de Terra el 1/12/2026; cambios de hora de paso) | Ausencia de pasadas esperadas; avisos de FIRMS | Pasar a VIIRS como única fuente; declarar en las fichas el periodo sin cobertura | Equipo técnico | Coordinador y brigadas |
| I3 | Deriva del desempeño | Umbrales R2–R3 de la sección 2 | Suspender cualquier corrección estadística; reauditar | Auditor externo y equipo técnico | Dirección; ficha de modelo actualizada |
| I4 | Decisión basada en una alerta errónea | Apelación acogida; revisión de casos | Revisar los casos del mismo verificador y periodo | Jefe legal | Titular afectado |
| I5 | Uso indebido (sanción automática, certificación por ausencia de alerta) | Intentos denegados en el registro (C1, C3) | Bloqueo en el sistema; investigación interna | Dirección | Auditor externo |
| I6 | Registro manipulado | `RegistroAuditoria.verificar()` falla | Congelar el registro; restaurar la copia íntegra; investigar | Responsable de datos | Auditor externo |

## 2. Reauditoría: cuándo y con qué umbrales

La reauditoría repite este instrumento (`auditoria_quemas.ipynb`) con el mismo estimando y criterios fijados de antemano.

| Disparador | Umbral | Acción |
|---|---|---|
| R1. Calendario | Una vez por temporada de fuego (después de octubre) | Reauditoría completa y nueva ficha de modelo |
| R2. Disparidad | C = TPR(Q4) − TPR(Q1) con IC 95 % bajo > 0.10 | Mantener VIIRS como fuente primaria; no habilitar usos nuevos |
| R3. Calibración | Intercepto de calibración fuera de [−0.2; 0.2] o pendiente fuera de [0.8; 1.2] en una muestra mensual con VIIRS | Recalibrar la curva de detección y las fichas; revisar la corrección IPW |
| R4. Correspondencia | Más del 30 % de alertas del mes sin corroboración VIIRS (valor de referencia 2019: 18.7 %) | Investigar el sensor, la geolocalización o el tipo de fuego |
| R5. Cobertura | Menos del 60 % de los eventos VIIRS observables por MODIS en el mes (referencia 2019: 72.5 %) | Revisar la cobertura y el pareo de órbitas |
| R6. Cambio de sensor o de producto | Nueva colección MODIS/VIIRS, fin de un satélite, cambio de hora de paso | Reauditoría antes de seguir usando las fichas |
| R7. Apelaciones | Más del 20 % de apelaciones acogidas en un trimestre | Revisar el procedimiento de verificación |

Los umbrales son propuestas razonadas a partir de los valores de 2019 y deben calibrarse en un piloto.
