# Matriz RACI del SAQ-M

**R** responsable de ejecutar · **A** rinde cuentas (una sola por actividad) · **C** consultado · **I** informado.
Roles propuestos para un sistema hipotético; deben ajustarse a la estructura de la institución que lo opere.

| Actividad | Dirección de la autoridad | Coordinador de alertas | Verificador de campo | Jefe legal | Revisor independiente | Responsable de datos | Equipo técnico | Auditor externo | Titular / comunidad |
|---|---|---|---|---|---|---|---|---|---|
| Operar la ingesta y emitir fichas de alerta | I | A | | | | I | R | | |
| Asignar verificación (≤ 72 h) | | A/R | I | | | | | | |
| Verificar en campo con evidencia | | A | R | | | | | | |
| Cruzar con catastro | | | R | C | | A | | | |
| Notificar al titular con paquete de evidencia | | I | | A/R | | C | | | I |
| Presentar apelación (≤ 15 días) | | | | I | I | | | | R |
| Resolver apelación | | | | I | A/R | | | | I |
| Decidir sin apelación | I | | | A/R | | | | | I |
| Aplicar retención y borrado | | | | | | A | R | | |
| Gestionar incidentes | A | C | | C | | R (datos) | R (técnicos) | I | I (si les afecta) |
| Reauditoría por temporada | A | C | C | | | C | C | R | C |
| Publicar ficha de modelo y reportes agregados | A | | | | | C | R | C | I |
| Consulta con comunidades | A | C | | C | | C | | C | R (participa) |

**Separación de funciones que el código hace cumplir (`gobernanza/flujo.py`):**
- Quien verifica no decide (C2).
- Quien resuelve una apelación no participó antes en el caso (C2).
- Solo el verificador asignado o el jefe legal acceden al catastro, y solo en los estados permitidos (C5).
