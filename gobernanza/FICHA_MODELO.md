# Ficha de modelo — SAQ-M (sistema hipotético)

*Generada por `ejecutar_gobernanza.py` a partir de `resultados/`. No editar a mano.*
Formato basado en Mitchell et al. (2019), adaptado a un detector satelital usado para decisiones.

## Detalles
- **Sistema:** alerta de quemas a partir de detecciones de fuego activo MODIS Aqua (FIRMS, MODIS C6.1, ~1 km).
- **Componente que decide la detección:** algoritmo contextual MODIS (Giglio et al., 2016), fijo; el SAQ-M no lo entrena.
- **Versión de la curva de detección:** 1.0 · datos sha256 `fa12626dda475149…` · periodo 2019-07-01 a 2019-10-30.

## Usos
| Previsto (con condiciones) | Fuera de alcance |
|---|---|
| Priorización de verificación de campo y de brigadas en piloto controlado, con VIIRS como fuente primaria | Sanción automática |
| Monitoreo agregado con diagnóstico retrospectivo de la distorsión | Evidencia administrativa autónoma |
| | Certificar cumplimiento por ausencia de alertas |

## Desempeño desagregado (sensibilidad relativa a VIIRS S-NPP, Chiquitanía, jul–oct 2019)
| Cuartil de FRP | Eventos | TPR | IC 95 % |
|---|---|---|---|
| Q1 (menor FRP) | 8437 | 0.036 | [0.028; 0.046] |
| Q2 | 8422 | 0.141 | [0.113; 0.175] |
| Q3 | 8416 | 0.290 | [0.246; 0.339] |
| Q4 (mayor FRP) | 8425 | 0.628 | [0.577; 0.678] |

- **Contraste Q4 − Q1:** 0.592 [0.537; 0.641] (bootstrap día × celda); intra-estrato 0.498 [0.444; 0.550].
- **Día / noche:** 0.380 / 0.119.
- **Sensibilidad:** criterio prerregistrado cumplido en 22/22 configuraciones (C de 0.577 a 0.614).
- **Umbral FRP₅₀ (Δt = 0):** día scan 1 km: 16 MW, día scan 2 km: 32 MW, día scan 3.5 km: 90 MW, noche scan 1 km: 29 MW, noche scan 2 km: 58 MW, noche scan 3.5 km: 163 MW.

## Validación del instrumento de medida
- Monte Carlo, 20 réplicas sintéticas: sesgo de C -0.041; cobertura del IC 95 % 95%.

## Factores y limitaciones
- **Referencia imperfecta:** VIIRS no es verdad de campo; la sensibilidad absoluta sería menor.
- **No medido:** falsas alarmas (no hay negativos verificados), calibración de un puntaje, equidad entre grupos sociales.
- **Deriva temporal:** la curva ajustada en jul–ago sobreestima la detección en sep–oct (intercepto de calibración < 0).
- **Corrección IPW (retrospectiva):** reducción de la distorsión 78% [65%; 88%], pero Q1 recuperado al 55%; requiere etiquetas VIIRS.
- **Zona:** rectángulo provisional; una sola temporada.

## Consideraciones éticas
- La ausencia de alerta no prueba ausencia de fuego (ver FRP₅₀).
- Cada alerta se entrega con su ficha (`gobernanza/ficha_alerta.py`): huella, corroboración, detectabilidad local y avisos de uso.
- Controles de procedimiento implementados y probados en `gobernanza/flujo.py` y `tests/test_gobernanza.py`; no validados con una institución.
