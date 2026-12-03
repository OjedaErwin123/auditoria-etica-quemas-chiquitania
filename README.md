# Quién queda fuera del radar

**Auditoría ética de un sistema hipotético de alerta de quemas basado en MODIS y su disparidad de sensibilidad según la potencia radiativa del fuego en la Chiquitanía boliviana (2019)**

| | |
|---|---|
| **Materia** | Aspectos éticos y sociales de la inteligencia artificial |
| **Docente** | Ing. Edgar Jaldin |
| **Alumno** | Erwin Alejandro Ojeda Justiniano |
| **Carrera** | Ingeniería en Inteligencia Artificial — Universidad Católica Boliviana “San Pablo”, Santa Cruz |
| **Fecha** | Diciembre de 2026 (versión 3, corregida tras la revisión) |

📄 **Informe completo (formato artículo científico):** [`informe/Auditoria_etica_SAQ-M.pdf`](informe/Auditoria_etica_SAQ-M.pdf) · versión editable: [`.docx`](informe/Auditoria_etica_SAQ-M.docx)

📓 **Notebook ejecutado con datos reales:** [`auditoria_quemas.ipynb`](auditoria_quemas.ipynb)

---

## Qué se audita y qué no

Se audita el **SAQ-M**, un sistema hipotético pero técnicamente realista que emitiría alertas de quema (para inspección, sanción y asignación de brigadas) a partir de las detecciones de fuego activo de **MODIS Aqua** (~1 km). Su sensibilidad se mide **relativa a VIIRS S-NPP** (375 m), que pasa a una hora similar y **no es verdad de campo**.

- **Sí se mide:** una **disparidad técnica de sensibilidad** entre eventos de distinta potencia radiativa (FRP).
- **No se mide:** falsas alarmas (todos los eventos tienen Y = 1), sensibilidad absoluta, ni disparidad entre **grupos sociales** (solo entre lugares: cobertura del suelo y municipios). Los cuartiles de FRP son niveles físicos de intensidad, no grupos de personas; la relación con tipos de actor (p. ej., pequeños productores) es una hipótesis no evaluada.

## Datos y conteos

| Etapa | MODIS | VIIRS |
|---|---|---|
| Descargados (NASA FIRMS, jul–oct 2019) | 40 641 (23 413 Aqua) | 203 334 |
| Tras filtros (Aqua/S-NPP, zona, type = 0, sin VIIRS de baja confianza) | 23 359 en 226 pasadas | 190 464 en 302 pasadas |
| Cobertura MODIS | 338 gránulos MYD14 (NASA CMR) en 276 órbitas | — |
| Pareo mutuo de pasadas (\|Δt\| ≤ 50 min) | 214 órbitas; 20 881 detecciones | 214 pasadas |
| Eventos (DBSCAN por pasada) | — | 46 487 |
| Observables (centroide dentro de la huella MYD14) | 9 223 detectados | 33 700 (72.5 %) |

## Resultados principales

**Estimando primario (fijado antes del análisis):** C = TPR(Q4) − TPR(Q1), cuartiles de FRP con cortes fijos (3.43 / 7.60 / 21.49 MW), IC 95 % por *bootstrap* bidireccional día × celda de 0.5°, umbral de relevancia δ = 0.10.

| Cuartil de FRP | TPR relativa a VIIRS | IC 95 % (bootstrap por días) |
|---|---|---|
| Q1 (≤ 3.43 MW) | **3.6 %** | [2.8; 4.6] |
| Q2 | 14.1 % | [11.3; 17.5] |
| Q3 | 29.0 % | [24.6; 33.9] |
| Q4 (> 21.49 MW) | **62.8 %** | [57.7; 67.8] |

- **C = 0.592**, IC 95 % [0.537; 0.641] → disparidad material (IC bajo > δ). Razón Q4/Q1 = 17.4 [13.4; 23.0].
- **Dentro de la misma pasada y celda** (Mantel-Haenszel): C = 0.498 [0.444; 0.550].
- **Sensibilidad:** el criterio prerregistrado (C material y orden Q1<Q2<Q3<Q4) se cumple en **22/22** configuraciones (C entre 0.577 y 0.614) y en los 11 subconjuntos evaluados (día, noche, geometría, desfase, mes).
- **Validación Monte Carlo** (20 conjuntos sintéticos con sesgo conocido): sesgo de C = −0.041 [−0.049; −0.032], cobertura del IC 95 % = 95 %, orden recuperado 20/20. El instrumento es levemente **conservador**.
- **Modelo logístico (asociativo):** FRP ×10 multiplica las odds de detección por 12.0; FRP₅₀ = **16 MW** [12; 21] de día en el nadir (Δt = 0), por encima de la FRP del **69 %** de los eventos.
- **Corrección IPW (solo diagnóstico retrospectivo, requiere etiquetas VIIRS):** con validación temporal (ajuste jul–ago, prueba sep–oct) reduce la distorsión distributiva un 78 % [65; 88], pero recupera solo el 55 % [33; 86] de los eventos de Q1; el modelo sobreestima la detección en sep–oct (intercepto de calibración −0.27).
- El **18.7 %** de detecciones MODIS sin píxel VIIRS coincidente es **no correspondencia entre sensores**, no una tasa de falsos positivos.

La disparidad **persiste tras los controles evaluados** (cobertura real, geometría del píxel, día/noche, desfase, misma pasada y zona, 22 variantes del analista). No se evaluaron nubes y humo más allá de la pasada, cobertura del suelo, tipo de quema, persistencia del fuego ni saturación del sensor; el resultado no establece causalidad.

**Dictamen:** el SAQ-M **no debe usarse para sanción automática ni como evidencia administrativa autónoma**. Para priorización de brigadas, solo como piloto controlado con VIIRS como fuente primaria y las condiciones de la sección 9 del informe.

![Curva de detección](resultados/diagnosticos.png)

## Cambios respecto de la versión revisada (informe SIRA)

| Grupo | Problema señalado | Corrección |
|---|---|---|
| A | Observabilidad por proxy (detección MODIS ≤ 150 km) condicionaba al resultado | Huellas reales de gránulos MYD14 (NASA CMR) y modelo de geometría orbital validado (error mediano 0.025 km) |
| B | IC de Δ_EO = máx − mín no es criterio válido | Contraste prerregistrado Q4−Q1 con cortes fijos, bootstrap día × celda, umbral δ, intra-estrato, permutación, FRP₅₀ con Δt = 0 e IC, 22 configuraciones, Monte Carlo |
| C | IPW sin diagnósticos | Validación temporal, calibración, pesos, ESS, truncamiento; reencuadrada como diagnóstico retrospectivo |
| D | Afirmaciones excesivas | Título por FRP, «disparidad técnica de sensibilidad», sin lenguaje causal, Kleinberg/Chouldechova acotados, conteos por etapa, 18.7 % como no correspondencia |
| E | Controles solo declarados (sin SOP, RACI, logs, DPIA, explicación local) | Prototipo de gobernanza implementado y probado (`gobernanza/`, 15 pruebas): ficha de alerta con incertidumbre, registro encadenado por hash, bóveda con retención, procedimiento con controles C1–C6, mapa de detectabilidad, DPIA, RACI, incidentes y reauditoría con umbrales |
| F | Dimensión social ausente | Cruce con cobertura del suelo (ESA WorldCover 2020) y municipios (GADM 4.1): la disparidad persiste en todas las coberturas (C 0.575–0.668) y la detección municipal (20.6 %–40.4 %) se explica casi por completo por la FRP de los fuegos (r = 0.95). Describe lugares, no personas |

| G | Dependencias sin fijar; sin tests, CI, LICENSE, checksums ni diccionario | Rangos en `requirements.txt` y versiones exactas en `requirements-lock.txt`; `entorno.py` (manifiesto de entorno y SHA-256 de datos crudos y resultados, `--verificar`); 25 pruebas con `pytest` (geometría, eventos, pareo, inferencia, punta a punta sintética, gobernanza); CI en GitHub Actions; `LICENSE` (MIT); `docs/DICCIONARIO_DATOS.md`; `docs/PROCEDENCIA_Y_LICENCIAS.md`; `CITATION.cff` |
| H | Citas y normativa sin fuente oficial o desactualizadas | Gaceta Oficial para DS 3973 y DS 4333; texto del PL 178/2024-2025 en el portal del Senado y estado a diciembre de 2026; PL 538/2025-2026 (datos personales) en el portal de Diputados; AGETIC con URL y versión; FIRMS separado en API, FAQ, descargo LANCE y avisos de fin de Terra y S-NPP; DOI/URL en todas las referencias académicas; se retiró la atribución a NASA no sustentada; notas sobre `min_samples = 1` y el bloque de un día |
| I | Formato de Revista 3I | Versión de manuscrito (`informe/Manuscrito_3I_SAQ-M.*`) con título bilingüe, afiliación, ORCID, resumen estructurado y declaraciones; anexos extensos en `informe/Material_suplementario_SAQ-M.*`. Se conserva la versión del curso |

## Dimensión territorial (`ejecutar_territorio.py`)

![Territorio](figuras/fig8_territorio.png)

Los dos municipios con menor detección (San Miguel y San Antonio de Lomerío) se superponen con el territorio indígena de Lomerío. **No** demuestra discriminación contra ese pueblo (sus diferencias respecto de lo esperado por FRP están dentro de los intervalos, y es una inferencia ecológica), pero indica dónde debería empezar la consulta si el sistema se desplegara.

## Prototipo de gobernanza (`gobernanza/`)

Implementado y probado, **no validado** con una institución ni con personas afectadas; plazos y roles son propuestas.

| Control | Qué bloquea | Prueba |
|---|---|---|
| C1 | Decidir sin verificación de campo con evidencia | `test_C1_*` |
| C2 | Que quien verificó decida; revisor de apelación no independiente | `test_C2_*` |
| C3 | Certificar cumplimiento por ausencia de alerta | `test_C3_*` |
| C4 | Decidir antes del plazo de apelación; apelar fuera de plazo | `test_C4_*` |
| C5 | Consultar el catastro sin rol o fuera de un caso en verificación | `test_C5_*` |
| C6 | Conservar datos personales después del plazo | `test_C6_*` |

Además: registro de auditoría encadenado por hash (detecta alteraciones y borrados), ficha de alerta con huella, corroboración VIIRS, FRP₅₀ local con IC 95 % y avisos de uso, mapa de detectabilidad por pasada y ficha de modelo generada desde los resultados. Documentos: [`DPIA.md`](gobernanza/DPIA.md), [`RACI.md`](gobernanza/RACI.md), [`PROCEDIMIENTO.md`](gobernanza/PROCEDIMIENTO.md), [`INCIDENTES_Y_REAUDITORIA.md`](gobernanza/INCIDENTES_Y_REAUDITORIA.md), [`FICHA_MODELO.md`](gobernanza/FICHA_MODELO.md).

```bash
python -m pytest -q tests
python ejecutar_gobernanza.py
```

![Mapa de detectabilidad](figuras/fig7_mapa.png)

## Correspondencia con la rúbrica

| Criterio | Pts | Dónde está |
|---|---|---|
| Descripción del sistema y objetivo | 10 | Informe §3 |
| Stakeholders y datos utilizados | 10 | Informe §4 (Tablas 1–2) |
| Sesgos y análisis de fairness | 15 | Informe §5, §6.2–6.5, §7.1 · `ejecutar_auditoria.py`, `src/inferencia.py` |
| Privacidad y explicabilidad | 15 | Informe §6.6, §7.2–7.3 · `ejecutar_diagnosticos.py` |
| Supervisión humana, seguridad y responsabilidad | 20 | Informe §7.4–7.6 |
| Impacto social y riesgos | 15 | Informe §7.7–7.8 |
| Medidas de mitigación y conclusión | 15 | Informe §6.7, §8, §9 · `ejecutar_mitigacion.py` |

## Estructura del repositorio

```
├── informe/
│   ├── Auditoria_etica_SAQ-M.pdf/.docx          ← informe final (versión del curso)
│   ├── Manuscrito_3I_SAQ-M.pdf/.docx            ← versión en formato Revista 3I
│   ├── Material_suplementario_SAQ-M.pdf/.docx   ← anexos S1–S7 de la versión 3I
│   └── fuente/                        ← construir.sh, variantes.py, contenido_*.js y figuras.py
├── auditoria_quemas.ipynb             ← notebook ejecutado en Colab (con salidas)
├── config.py                          ← decisiones metodológicas, malla y variantes de sensibilidad
├── descargar_firms.py                 ← FIRMS (bloques de 5 días) y huellas MYD14 (NASA CMR)
├── src/
│   ├── carga.py                       ← lectura y filtros
│   ├── geo.py                         ← grados → km
│   ├── geometria_orbital.py           ← píxel MODIS (scan, track) según distancia a la traza
│   ├── cobertura.py                   ← huellas de gránulos y prueba de pertenencia
│   ├── pasadas.py                     ← reconstrucción de pasadas
│   ├── eventos.py                     ← DBSCAN por pasada (unidad de análisis)
│   ├── emparejamiento.py              ← pareo mutuo, observabilidad por huella, Ŷ por solapamiento
│   ├── metricas.py                    ← TPR por grupo con bootstrap por días
│   ├── inferencia.py                  ← contraste C, bootstraps por conglomerados, permutación, FRP₅₀
│   └── pipeline.py                    ← orquestación y sensibilidad con cortes fijos
├── ejecutar_cobertura.py              ← criterio anterior vs. cobertura real; validación geométrica
├── ejecutar_eda.py                    ← análisis exploratorio
├── ejecutar_auditoria.py              ← TPR, inferencia prerregistrada, subconjuntos, 22 configuraciones
├── ejecutar_diagnosticos.py           ← observabilidad, desfase, día/noche, logit, FRP₅₀
├── ejecutar_mitigacion.py             ← IPW: validación temporal, calibración, truncamiento
├── generar_sinteticos.py              ← datos con sesgo conocido
├── validar_instrumento.py             ← validación Monte Carlo (20 réplicas)
├── ejecutar_territorio.py             ← cobertura del suelo y municipios (dimensión territorial)
├── gobernanza/                        ← prototipo de gobernanza (código y documentos)
├── ejecutar_gobernanza.py             ← fichas de alerta, mapa, procedimiento de demostración, ficha de modelo
├── tests/                             ← 25 pruebas: instrumento, punta a punta sintética y gobernanza
├── entorno.py                         ← manifiesto de entorno y sumas SHA-256 (--verificar)
├── docs/                              ← diccionario de datos; procedencia y licencias
├── .github/workflows/pruebas.yml      ← integración continua (pytest + sumas)
├── requirements.txt / requirements-lock.txt
├── LICENSE · CITATION.cff
├── resultados/                        ← tablas, manifiesto_entorno.json y CHECKSUMS.sha256
└── figuras/                           ← figuras del informe
```

## Cómo reproducir

1. Abrir `auditoria_quemas.ipynb` en Google Colab (o ejecutar localmente con Python ≥ 3.10).
2. Instalar dependencias: `pip install -r requirements.txt` (rangos probados) o `pip install -r requirements-lock.txt` (versiones exactas del entorno de desarrollo, Python 3.13). Comprobar con `python -m pytest -q` (25 pruebas, ~6 s).
3. Obtener una MAP_KEY gratuita de FIRMS: <https://firms.modaps.eosdis.nasa.gov/api/map_key/>. El notebook la pide al ejecutar y no la guarda. Las huellas MYD14 se descargan de NASA CMR sin clave.
4. Ejecutar las celdas en orden o correr los scripts:

```bash
python -c "import descargar_firms; descargar_firms.descargar_todo('TU_MAP_KEY'); descargar_firms.descargar_cobertura()"
python ejecutar_cobertura.py
python ejecutar_eda.py
python ejecutar_auditoria.py
python ejecutar_diagnosticos.py
python ejecutar_mitigacion.py
python validar_instrumento.py
python entorno.py --carpeta salidas    # manifiesto de entorno y SHA-256 de lo producido
```

Para verificar que las cifras publicadas en `resultados/` y `figuras/` no cambiaron: `python entorno.py --verificar`.

Los datos crudos de FIRMS no se incluyen (~20 MB). `resultados/eventos_base.csv` contiene la tabla de eventos ya procesada, así que los diagnósticos y la corrección IPW pueden correrse sin descargar nada:

```bash
python ejecutar_diagnosticos.py --salida resultados
python ejecutar_mitigacion.py --salida resultados
```

**Prueba sin MAP_KEY** (datos sintéticos con sesgo conocido):

```bash
python generar_sinteticos.py
python ejecutar_auditoria.py --modis datos/sinteticos/modis_sintetico.csv --viirs datos/sinteticos/viirs_sintetico.csv --granulos datos/sinteticos/MYD14_granulos_sintetico.json --salida salidas/sintetico
python validar_instrumento.py --replicas 20
```

## Supuestos declarados

| Id. | Supuesto | Tratamiento |
|---|---|---|
| A1 | VIIRS S-NPP es una referencia válida (se mide sensibilidad relativa) | Declarado; la sensibilidad absoluta sería menor |
| A2 | Geometría del píxel según el modelo orbital | Validado contra FIRMS (error mediano 0.025 km); regla del círculo en la sensibilidad |
| A3 | Observable si el centroide cae en la huella MYD14 de la órbita pareada | Comparación de excluidos; TPR operativa Q1 2.7 % vs. Q4 44.5 % |
| A4 | La FRP baja se asocia con tipos de actor | **No evaluado**: limitación principal |
| A5 | Fuegos bajo nubes o humo son invisibles a ambos sensores | Límite epistémico declarado |

## Fuentes de datos

Detalle de licencias, atribuciones y avisos de servicio en [`docs/PROCEDENCIA_Y_LICENCIAS.md`](docs/PROCEDENCIA_Y_LICENCIAS.md); columnas en [`docs/DICCIONARIO_DATOS.md`](docs/DICCIONARIO_DATOS.md).

- NASA FIRMS — MODIS Collection 6.1 (MODIS_SP) y VIIRS S-NPP 375 m (VIIRS_SNPP_SP), versión estándar (SP). API de área: <https://firms.modaps.eosdis.nasa.gov/api/area/>. Datos entregados «tal cual» ([descargo LANCE](https://www.earthdata.nasa.gov/data/projects/lance/disclaimer)).
- NASA CMR — metadatos y huellas de gránulos MYD14 (MODIS/Aqua Thermal Anomalies/Fire 5-Min L2). <https://cmr.earthdata.nasa.gov/>

## Licencia

Código: MIT (`LICENSE`). Informe y figuras: CC BY 4.0. Los datos de terceros conservan sus condiciones (ver `docs/PROCEDENCIA_Y_LICENCIAS.md`).
