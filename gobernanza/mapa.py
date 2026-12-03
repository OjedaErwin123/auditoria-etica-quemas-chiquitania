"""
Mapa de detectabilidad por pasada (medida M4): para cada punto de la zona, la
FRP necesaria para que el sistema detecte un fuego con probabilidad 0.5, según
la geometría real de la órbita Aqua (huellas MYD14 + modelo orbital).
Fuera de la huella el sistema no observa: ahí la FRP50 es infinita.
"""
import numpy as np

from gobernanza import modelo_deteccion as MD
from src.cobertura import dentro
from src.geometria_orbital import pixel_en_punto


def grilla_frp50(gran_orbita, modelo, bbox, paso=0.05):
    lats = np.arange(bbox["lat_min"], bbox["lat_max"] + 1e-9, paso)
    lons = np.arange(bbox["lon_min"], bbox["lon_max"] + 1e-9, paso)
    LO, LA = np.meshgrid(lons, lats)
    scan = np.full(LA.shape, np.nan)
    fla, flo = LA.ravel(), LO.ravel()
    sc = scan.ravel()
    for _, g in gran_orbita.iterrows():
        m = dentro(g, fla, flo) & np.isnan(sc)
        if m.any():
            sc[m] = pixel_en_punto(fla[m], flo[m], g["lat_c"], g["lon_c"], g["ascendente"])[0]
    scan = sc.reshape(LA.shape)
    noche = 0 if str(gran_orbita["daynight"].iloc[0]).upper().startswith("D") else 1
    b = np.asarray(modelo["coef"])
    f50 = 10 ** (-(b[0] + b[2] * scan + b[3] * noche) / b[1])
    return LA, LO, scan, f50, noche


def orbita_mas_desfavorable(gran, modelo, bbox, paso=0.25, cobertura_min=0.5):
    """Órbita que cubre al menos la mitad de la zona con la FRP50 mediana más alta (borde de franja, noche)."""
    mejor, valor = None, -np.inf
    for orb, g in gran.groupby("orbita"):
        _, _, _, f50, _ = grilla_frp50(g, modelo, bbox, paso)
        cub = np.isfinite(f50)
        if cub.mean() >= cobertura_min:
            v = np.median(f50[cub])
            if v > valor:
                mejor, valor = orb, v
    return mejor, valor


def dibujar(paneles, ruta):
    """paneles: lista de (LA, LO, F50, titulo, puntos o None). Escala común para comparar."""
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LogNorm
    niveles = [10, 15, 20, 30, 50, 80, 120, 200, 400]
    fig, axs = plt.subplots(1, len(paneles), figsize=(5.6 * len(paneles) + 1, 5.2), squeeze=False)
    for ax, (LA, LO, f50, titulo, puntos) in zip(axs[0], paneles):
        cs = ax.contourf(LO, LA, f50, levels=niveles, norm=LogNorm(10, 400), cmap="Blues", extend="both")
        ax.contour(LO, LA, f50, levels=[20, 50, 100, 200], colors="#333", linewidths=.6)
        sin = np.isnan(f50)
        if sin.any():
            ax.contourf(LO, LA, sin.astype(float), levels=[.5, 1.5], colors=["#d9d9d9"])
        if puntos is not None and len(puntos):
            ax.scatter(puntos["longitude"], puntos["latitude"], s=4, c="#eb6834", lw=0, label="alertas de la pasada")
            ax.legend(loc="lower left", frameon=True, fontsize=8)
        ax.set(xlabel="Longitud", ylabel="Latitud", title=titulo)
        ax.title.set_fontsize(9.5)
    cb = fig.colorbar(cs, ax=axs[0].tolist(), shrink=.85, ticks=niveles)
    cb.ax.set_yticklabels([str(n) for n in niveles]); cb.ax.minorticks_off()
    cb.set_label("FRP₅₀ (MW): potencia con la que se detecta la mitad de los fuegos")
    fig.savefig(ruta, dpi=160, bbox_inches="tight"); plt.close(fig)
