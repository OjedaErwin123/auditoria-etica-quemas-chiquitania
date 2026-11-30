"""
Configuración central de la auditoría.

Cada parámetro aquí es una DECISIÓN METODOLÓGICA que debe justificarse en el
informe. Los valores por defecto son la configuración "base"; la corrida de
sensibilidad varía los marcados con (S).
"""
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent
DIR_DATOS = RAIZ / "datos" / "crudos"
DIR_SALIDAS = RAIZ / "salidas"

# Archivos descargados de FIRMS (Archive Download, versión SP, CSV).
# Ajusta los nombres si FIRMS los entrega distinto.
ARCHIVO_MODIS = DIR_DATOS / "modis_2019_Bolivia.csv"
ARCHIVO_VIIRS = DIR_DATOS / "viirs-snpp_2019_Bolivia.csv"

# Zona de estudio: rectángulo PROVISIONAL de la Chiquitanía boliviana
# (contiene Concepción, San Ignacio de Velasco, San José de Chiquitos, Roboré).
# Limitación declarada: un rectángulo incluye zonas que no son Chiquitanía.
# Reemplazar por polígonos municipales cuando se incorporen (grupo G3).
BBOX = dict(lat_min=-19.0, lat_max=-15.0, lon_min=-62.5, lon_max=-58.0)
FECHA_INICIO = "2019-07-01"
FECHA_FIN = "2019-10-31"

R_TIERRA_KM = 6371.0088  # radio medio terrestre (IUGG)


@dataclass(frozen=True)
class Parametros:
    # --- Emparejamiento (definición de Ŷ) ---
    regla: str = "rectangulo"     # (S) "rectangulo" | "circulo"
    k: float = 1.0                # (S) multiplicador de la tolerancia geométrica
    eps_geo_km: float = 0.1       # tolerancia por error de geolocalización
    dt_max_min: float = 50.0      # ventana máxima entre pasada Aqua y S-NPP

    # --- Eventos (unidad de análisis) ---
    eps_cluster_km: float = 0.75  # (S) eps de DBSCAN dentro de cada pasada

    # --- Pasadas ---
    gap_pasada_min: float = 20.0  # hueco temporal que separa dos pasadas

    # --- Observabilidad (supuesto A3, ver README) ---
    r_cobertura_km: float = 150.0

    # --- Filtros de calidad ---
    excluir_viirs_baja_conf: bool = True  # la referencia Y debe ser confiable

    def etiqueta(self) -> str:
        return f"{self.regla}|k={self.k}|eps={self.eps_cluster_km}"


BASE = Parametros()

# Malla de sensibilidad: 2 reglas × 3 k × 3 eps = 18 configuraciones
MALLA_SENSIBILIDAD = dict(
    regla=["rectangulo", "circulo"],
    k=[0.75, 1.0, 1.5],
    eps_cluster_km=[0.5, 0.75, 1.0],
)

N_BOOTSTRAP = 1000
SEMILLA = 42
