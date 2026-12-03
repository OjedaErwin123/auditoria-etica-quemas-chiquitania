#!/bin/sh
# Construye las tres versiones (curso, manuscrito Revista 3I y material suplementario).
# Requiere node con el paquete docx; ejecutar desde informe/fuente/ (datos.json, fig/ y logo_ucb.png en esta carpeta).
set -e
python3 variantes.py
cat cabeza_v3.js contenido_v3.js cola_v3.js > build_v3.js && node build_v3.js
cat cabeza_3i.js contenido_3i.js cola_3i.js > build_3i.js && node build_3i.js
cat cabeza_sup.js contenido_sup.js cola_sup.js > build_sup.js && node build_sup.js
