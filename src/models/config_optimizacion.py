"""Módulo de configuración y justificación de optimización de hiperparámetros.

Define la estrategia seleccionada (Grid Search con validación temporal)
y los espacios de búsqueda para Regresión Lineal y Random Forest.
"""

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class EstrategiaOptimizacion:
    """Especificación formal del método de búsqueda de hiperparámetros."""

    metodo_elegido: str
    justificacion: str
    espacios_hiperparametros: dict[str, dict[str, list[Any]]]


JUSTIFICACION_GRID_SEARCH = (
    "Se selecciona Grid Search (búsqueda exhaustiva en rejilla) frente a Random Search "
    "y Optimización Bayesiana por tres motivos técnicos: "
    "(1) El espacio de búsqueda de Regresión Lineal (Ridge) y Random Forest en series "
    "temporales univariantes es acotado y discreto; "
    "(2) Garantiza reproducibilidad determinista en cada ejecución sin depender "
    "de semillas estocásticas ni librerías externas pesadas (como optuna o scikit-optimize), "
    "manteniendo ligero el entorno de CI en GitHub Actions; "
    "(3) Permite evaluar todas las combinaciones exactas mediante validación "
    "temporal con un coste computacional asumible."
)

ESPACIOS_HIPERPARAMETROS: dict[str, dict[str, list[Any]]] = {
    "regresion_lineal": {
        # Regularización L2 (Ridge) y ajuste de intercepto para controlar colinealidad en retardos
        "alpha": [0.01, 0.1, 1.0, 10.0, 100.0],
        "fit_intercept": [True, False],
    },
    "random_forest": {
        # Control de complejidad, varianza y sobreajuste en series temporales
        "n_estimators": [50, 100, 200],
        "max_depth": [None, 5, 10, 20],
        "min_samples_split": [2, 5, 10],
        "min_samples_leaf": [1, 2, 4],
    },
}


def obtener_configuracion_optimizacion() -> EstrategiaOptimizacion:
    """Devuelve la configuración validada de optimización para los modelos del sistema."""
    return EstrategiaOptimizacion(
        metodo_elegido="grid_search",
        justificacion=JUSTIFICACION_GRID_SEARCH,
        espacios_hiperparametros=ESPACIOS_HIPERPARAMETROS,
    )
