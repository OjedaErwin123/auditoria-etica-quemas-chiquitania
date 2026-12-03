"""
Manifiesto de entorno, procedencia y sumas de verificación (grupo G de la revisión).

Escribe:
  resultados/manifiesto_entorno.json  Python, sistema, versiones de paquetes, commit de git,
                                      parámetros de la consulta (BBOX, fechas, fuentes FIRMS)
                                      y SHA-256 + tamaño + n.º de filas de cada archivo de
                                      datos crudos y de cobertura.
  resultados/CHECKSUMS.sha256         SHA-256 de todos los archivos de resultados/ y figuras/
                                      (formato de `sha256sum`, verificable con `sha256sum -c`).

Uso:
  python entorno.py              # genera ambos archivos
  python entorno.py --verificar  # comprueba resultados/ y figuras/ contra CHECKSUMS.sha256
  python entorno.py --carpeta salidas   # en Colab: suma salidas/ y deja ahí los dos archivos

No registra la MAP_KEY ni ninguna variable de entorno.
"""
import argparse
import hashlib
import json
import platform
import subprocess
import sys
from datetime import datetime, timezone
from importlib import metadata
from pathlib import Path

import config as C

RAIZ = Path(__file__).resolve().parent
PAQUETES = ["pandas", "numpy", "scipy", "scikit-learn", "matplotlib", "requests",
            "statsmodels", "jsonschema", "pytest", "rasterio", "shapely"]
CARPETAS = ["resultados", "figuras"]
SALIDA_MANIFIESTO = RAIZ / "resultados" / "manifiesto_entorno.json"
SALIDA_SUMAS = RAIZ / "resultados" / "CHECKSUMS.sha256"


def usar_carpeta(nombre):
    """Cambia el destino: sumar solo <nombre>/ y escribir ahí manifiesto y sumas."""
    global CARPETAS, SALIDA_MANIFIESTO, SALIDA_SUMAS
    CARPETAS = [nombre]
    (RAIZ / nombre).mkdir(exist_ok=True)
    SALIDA_MANIFIESTO = RAIZ / nombre / "manifiesto_entorno.json"
    SALIDA_SUMAS = RAIZ / nombre / "CHECKSUMS.sha256"


def sha256(ruta, bloque=1 << 20):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for trozo in iter(lambda: f.read(bloque), b""):
            h.update(trozo)
    return h.hexdigest()


def _commit():
    try:
        c = subprocess.run(["git", "rev-parse", "HEAD"], cwd=RAIZ, capture_output=True,
                           text=True, check=True).stdout.strip()
        sucio = subprocess.run(["git", "status", "--porcelain"], cwd=RAIZ, capture_output=True,
                               text=True).stdout.strip() != ""
        return dict(commit=c, cambios_sin_commit=sucio)
    except Exception:
        return dict(commit=None, cambios_sin_commit=None)


def _describir(ruta):
    ruta = Path(ruta)
    if not ruta.exists():
        return dict(archivo=str(ruta.relative_to(RAIZ)), presente=False)
    d = dict(archivo=str(ruta.relative_to(RAIZ)), presente=True,
             bytes=ruta.stat().st_size, sha256=sha256(ruta),
             modificado_utc=datetime.fromtimestamp(ruta.stat().st_mtime, timezone.utc).isoformat())
    if ruta.suffix == ".csv":
        with open(ruta, "rb") as f:
            d["filas_sin_encabezado"] = max(sum(1 for _ in f) - 1, 0)
    return d


def manifiesto():
    versiones = {}
    for p in PAQUETES:
        try:
            versiones[p] = metadata.version(p)
        except metadata.PackageNotFoundError:
            versiones[p] = None
    en_colab = "google.colab" in sys.modules
    return dict(
        generado_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        python=platform.python_version(),
        sistema=f"{platform.system()} {platform.release()} {platform.machine()}",
        entorno="Google Colab" if en_colab else "local",
        paquetes=versiones,
        git=_commit(),
        consulta=dict(
            fuentes_firms=["MODIS_SP (procesamiento estándar, Terra y Aqua; se usa Aqua)",
                           "VIIRS_SNPP_SP (procesamiento estándar, 375 m)"],
            version_producto="ver la columna 'version' de cada CSV crudo",
            api="https://firms.modaps.eosdis.nasa.gov/api/area/csv/[MAP_KEY]/[FUENTE]/[BBOX]/[DIAS]/[FECHA]",
            cobertura="NASA CMR, colección MYD14 (huellas de gránulos Aqua)",
            bbox=C.BBOX, fecha_inicio=C.FECHA_INICIO, fecha_fin=C.FECHA_FIN,
        ),
        datos=[_describir(r) for r in (C.ARCHIVO_MODIS, C.ARCHIVO_VIIRS, C.ARCHIVO_GRANULOS)],
        nota=("Los datos crudos no se versionan en git (datos/ está en .gitignore). Las sumas "
              "SHA-256 permiten comprobar que una nueva descarga coincide con la usada. FIRMS "
              "reprocesa productos SP con poca frecuencia; si la suma no coincide, comparar "
              "conteos de filas antes de comparar resultados."),
    )


def archivos_sumados():
    for carpeta in CARPETAS:
        for r in sorted((RAIZ / carpeta).rglob("*")):
            if r.is_file() and r.name not in {SALIDA_SUMAS.name, SALIDA_MANIFIESTO.name}:
                yield r


def escribir():
    SALIDA_MANIFIESTO.write_text(json.dumps(manifiesto(), indent=2, ensure_ascii=False),
                                 encoding="utf-8")
    lineas = [f"{sha256(r)}  {r.relative_to(RAIZ).as_posix()}" for r in archivos_sumados()]
    SALIDA_SUMAS.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"Escrito {SALIDA_MANIFIESTO.relative_to(RAIZ)} y "
          f"{SALIDA_SUMAS.relative_to(RAIZ)} ({len(lineas)} archivos)")


def verificar():
    malos = 0
    for linea in SALIDA_SUMAS.read_text(encoding="utf-8").splitlines():
        suma, nombre = linea.split("  ", 1)
        r = RAIZ / nombre
        ok = r.exists() and sha256(r) == suma
        malos += not ok
        if not ok:
            print("DIFIERE" if r.exists() else "FALTA", nombre)
    print("Todo coincide." if malos == 0 else f"{malos} archivo(s) no coinciden.")
    return malos == 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--verificar", action="store_true")
    ap.add_argument("--carpeta", help="carpeta a sumar en lugar de resultados/ y figuras/")
    a = ap.parse_args()
    if a.carpeta:
        usar_carpeta(a.carpeta)
    sys.exit(0 if verificar() else 1) if a.verificar else escribir()
