# Quién queda fuera del radar

**Auditoría ética de un sistema hipotético de alerta de quemas basado en MODIS y su sesgo de detección según el tamaño del fuego en la Chiquitanía boliviana (2019)**

| | |
|---|---|
| **Materia** | Aspectos éticos y sociales de la inteligencia artificial |
| **Docente** | Ing. Edgar Jaldin |
| **Alumno** | Erwin Alejandro Ojeda Justiniano |
| **Carrera** | Ingeniería en Inteligencia Artificial — Universidad Católica Boliviana “San Pablo”, Santa Cruz |
| **Fecha** | Noviembre de 2026 |

📄 **Informe completo (formato artículo científico):** [`informe/Auditoria_etica_SAQ-M.pdf`](informe/Auditoria_etica_SAQ-M.pdf) · versión editable: [`.docx`](informe/Auditoria_etica_SAQ-M.docx)

📓 **Notebook ejecutado con datos reales:** [`auditoria_quemas.ipynb`](auditoria_quemas.ipynb)

---

## Resumen

Se audita el **SAQ-M**, un sistema hipotético pero técnicamente realista que emite alertas de quema (para inspección, sanción y asignación de brigadas) a partir de las detecciones de fuego activo del sensor **MODIS Aqua** (~1 km). Como referencia se usa **VIIRS S-NPP** (375 m), que pasa a una hora similar. Los datos reales provienen de **NASA FIRMS** (Chiquitanía, julio–octubre de 2019): 40 641 detecciones MODIS y 203 334 píxeles VIIRS, de los que se forman 46 487 eventos de fuego (33 615 observables por ambos sensores).

La equidad se mide con el criterio de **igualdad de oportunidades** (tasa de verdaderos positivos por cuartil de potencia radiativa del fuego, FRP), con intervalos por *bootstrap* por bloques diarios, control por geometría del sensor y un análisis de sensibilidad de 18 configuraciones con criterio de robustez fijado de antemano.

## Resultados principales

| Cuartil de FRP | TPR (fuegos detectados) | IC 95 % |
|---|---|---|
| Q1 (fuegos más pequeños) | **4.0 %** | [3.1; 5.2] |
| Q2 | 14.5 % | [11.4; 18.4] |
| Q3 | 29.5 % | [24.5; 35.1] |
| Q4 (fuegos más grandes) | **61.7 %** | [55.5; 67.6] |

- **Δ_EO = 0.577** (IC 95 % [0.518; 0.631]); un fuego grande tiene ~15 veces más probabilidad de ser detectado.
- **Robusto** en 18/18 configuraciones, dentro de cada estrato de tamaño de píxel, de día y de noche, y en el peor caso del supuesto de observabilidad.
- **Modelo explicativo:** multiplicar la FRP por 10 multiplica las odds de detección por **11.2**; en las mejores condiciones el sistema necesita **14.6 MW** para detectar un fuego con probabilidad 0.5, umbral que **no alcanza el 66.4 %** de los fuegos.
- **Mitigación medida:** la corrección por ponderación inversa de la probabilidad (IPW) reduce en **75 %** la distorsión que el sistema introduciría en la asignación de recursos (validación cruzada por días).

**Dictamen:** el SAQ-M **no debe desplegarse como mecanismo de sanción automática**; solo es aceptable como herramienta de priorización bajo cinco condiciones de gobernanza (sección 9 del informe).

![Curva de detección](resultados/diagnosticos.png)

## Correspondencia con la rúbrica

| Criterio | Pts | Dónde está |
|---|---|---|
| Descripción del sistema y objetivo | 10 | Informe §3 |
| Stakeholders y datos utilizados | 10 | Informe §4 (Tablas 1–2) |
| Sesgos y análisis de fairness | 15 | Informe §5, §6.2–6.5, §7.1 · `ejecutar_auditoria.py` |
| Privacidad y explicabilidad | 15 | Informe §6.6, §7.2–7.3 · `ejecutar_diagnosticos.py` |
| Supervisión humana, seguridad y responsabilidad | 20 | Informe §7.4–7.6 |
| Impacto social y riesgos | 15 | Informe §7.7–7.8 |
| Medidas de mitigación y conclusión | 15 | Informe §6.7, §8, §9 · `ejecutar_mitigacion.py` |

## Estructura del repositorio

```
├── informe/
│   ├── Auditoria_etica_SAQ-M.pdf      ← informe final
│   ├── Auditoria_etica_SAQ-M.docx
│   └── fuente/                        ← scripts que generan el .docx y las figuras
├── auditoria_quemas.ipynb             ← notebook ejecutado en Colab (con salidas)
├── config.py                          ← todas las decisiones metodológicas
├── descargar_firms.py                 ← descarga por API de FIRMS (bloques de 5 días, reanudable)
├── src/
│   ├── carga.py                       ← lectura y filtros (Aqua / S-NPP, zona, periodo, type=0)
│   ├── geo.py                         ← grados → km: Δx = R·cos φ̄·Δλ, Δy = R·Δφ
│   ├── pasadas.py                     ← reconstrucción y pareo de pasadas
│   ├── eventos.py                     ← DBSCAN por pasada (unidad de análisis)
│   ├── emparejamiento.py              ← Ŷ por solapamiento de huellas scan × track
│   ├── metricas.py                    ← TPR, Δ_EO, bootstrap por bloques diarios
│   └── pipeline.py                    ← orquestación y malla de sensibilidad
├── ejecutar_eda.py                    ← análisis exploratorio
├── ejecutar_auditoria.py              ← métricas, estratificación y 18 configuraciones
├── ejecutar_diagnosticos.py           ← amenazas a la validez y modelo logístico
├── ejecutar_mitigacion.py             ← corrección IPW con validación cruzada
├── generar_sinteticos.py              ← datos con sesgo conocido (validación del instrumento)
├── resultados/                        ← tablas y gráficos obtenidos con los datos reales
└── figuras/                           ← figuras del informe
```

## Cómo reproducir

1. Abrir `auditoria_quemas.ipynb` en Google Colab (o ejecutar localmente con Python ≥ 3.10).
2. Instalar dependencias: `pip install -r requirements.txt`.
3. Obtener una MAP_KEY gratuita de FIRMS: <https://firms.modaps.eosdis.nasa.gov/api/map_key/>. El notebook la pide al ejecutar y no la guarda.
4. Ejecutar las celdas en orden o correr los scripts:

```bash
python -c "import descargar_firms; descargar_firms.descargar_todo('TU_MAP_KEY')"
python ejecutar_eda.py
python ejecutar_auditoria.py
python ejecutar_diagnosticos.py
python ejecutar_mitigacion.py
```

Los datos crudos de FIRMS no se incluyen en el repositorio (son ~20 MB y se descargan con el paso 3 en unos 2 minutos). `resultados/eventos_base.csv` contiene la tabla de eventos ya procesada, de modo que `ejecutar_diagnosticos.py` y `ejecutar_mitigacion.py` pueden correrse sin descargar nada:

```bash
python ejecutar_diagnosticos.py --salida resultados
python ejecutar_mitigacion.py --salida resultados
```

**Prueba sin MAP_KEY** (datos sintéticos con sesgo conocido):

```bash
python generar_sinteticos.py
python ejecutar_auditoria.py --modis datos/sinteticos/modis_sintetico.csv --viirs datos/sinteticos/viirs_sintetico.csv --salida salidas/sintetico
```

## Supuestos y limitaciones declarados

| Id. | Supuesto | Tratamiento |
|---|---|---|
| A1 | VIIRS S-NPP es una referencia válida (se mide sensibilidad relativa) | Declarado |
| A2 | Scan ≈ este-oeste, track ≈ norte-sur | Regla alternativa del círculo en la sensibilidad |
| A3 | Un evento es observable si hay MODIS a ≤ 150 km en la pasada | Cota de peor caso: Δ_EO = 0.419, razón Q4/Q1 = 15.4 |
| A4 | FRP baja como proxy de pequeño productor | **Limitación principal**: no se cruzó con datos de tenencia |
| A5 | Fuegos bajo nubes o humo son invisibles a ambos sensores | Límite epistémico declarado |

El instrumento se validó con datos sintéticos: recupera el orden y el signo del sesgo, pero lo **subestima** (Δ_EO medido 0.363 frente a 0.403 verdadero), por lo que es conservador.

## Fuente de datos

NASA FIRMS — *Fire Information for Resource Management System*: MODIS Collection 6.1 (MODIS_SP) y VIIRS S-NPP 375 m (VIIRS_SNPP_SP), versión de calidad científica (SP). <https://firms.modaps.eosdis.nasa.gov/>
