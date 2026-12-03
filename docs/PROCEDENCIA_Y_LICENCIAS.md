# Procedencia y licencias de los datos

| Fuente | Qué se usó | Cómo se obtiene | Condiciones de uso | Versionado aquí |
|---|---|---|---|---|
| **NASA FIRMS, API de área** | Detecciones MODIS_SP (Aqua) y VIIRS_SNPP_SP, Chiquitanía (19–15° S, 62.5–58° O), 1 jul – 31 oct 2019 | `descargar_firms.py` (bloques de 5 días; la MAP_KEY se pide en tiempo de ejecución y no se guarda). Consulta: noviembre de 2026 | Uso y redistribución abiertos con atribución; los datos se entregan «tal cual» y el usuario asume toda la responsabilidad por su uso (descargo LANCE: https://www.earthdata.nasa.gov/data/projects/lance/disclaimer) | No (tamaño). SHA-256, tamaño y filas en `manifiesto_entorno.json` |
| **NASA CMR** | Huellas de gránulos MYD14 (Aqua) del mismo periodo y zona | `src/cobertura.py`, consulta pública sin autenticación | Metadatos EOSDIS de uso abierto | Sí: `datos/cobertura/MYD14_granulos.json` (incluye los parámetros de la consulta) |
| **ESA WorldCover 10 m 2020 v100** | Clase de cobertura en el centroide de cada evento (leída a ~80 m) | `src/territorio.py`, lectura directa de las teselas COG del bucket público `esa-worldcover` | CC BY 4.0. Atribución: © ESA WorldCover project 2020 / Contains modified Copernicus Sentinel data (2020) processed by ESA WorldCover consortium | No (se lee bajo demanda) |
| **GADM 4.1, nivel 3** | Municipio de cada evento | `src/territorio.py` (descarga desde geodata.ucdavis.edu) | Uso académico y no comercial; no se permite redistribuir los límites sin permiso | No (se descarga bajo demanda) |
| **Datos sintéticos** | Validación del instrumento | `generar_sinteticos.py --semilla N` | Generados por este proyecto (MIT) | Se regeneran; no hace falta versionarlos |

## Atribución de FIRMS

> We acknowledge the use of data and/or imagery from NASA's Fire Information for Resource Management System (FIRMS) (https://earthdata.nasa.gov/firms), part of NASA's Earth Science Data and Information System (ESDIS).

## Avisos de servicio que afectan la reproducción

- Terra dejó de adquirir observaciones nuevas el 1 de diciembre de 2026; FIRMS dejó de producir datos nuevos de S-NPP VIIRS el 2 de noviembre de 2026. El **archivo histórico** (que es lo que usa esta auditoría) sigue disponible.
- FIRMS puede reprocesar productos SP. Si una nueva descarga no coincide con el SHA-256 registrado, compare primero el número de filas y la columna `version` antes de comparar resultados.

## Cómo comprobar que los resultados publicados no cambiaron

```bash
python entorno.py --verificar      # o: sha256sum -c resultados/CHECKSUMS.sha256
```

## Licencias de este repositorio

- Código: MIT (`LICENSE`).
- Informe y figuras: CC BY 4.0.
- Datos de terceros: las condiciones de la tabla anterior prevalecen.
