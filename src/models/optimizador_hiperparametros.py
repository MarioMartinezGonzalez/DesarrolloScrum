"""Módulo de optimización de hiperparámetros para modelos de series temporales.

Implementa búsqueda en rejilla (Grid Search) evaluando sobre conjuntos
de entrenamiento y validación cronológicos, reservando el conjunto de test
exclusivamente para la evaluación final del modelo seleccionado.
"""

from dataclasses import dataclass
from typing import Any

import numpy as np
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error
from sklearn.model_selection import ParameterGrid

from models.config_optimizacion import obtener_configuracion_optimizacion


@dataclass
class ResultadoOptimizacion:
    """Almacena el modelo óptimo, sus hiperparámetros y las métricas obtenidas."""

    tipo_modelo: str
    mejores_hiperparametros: dict[str, Any]
    metrica_validacion_rmse: float
    metrica_test_rmse: float
    metrica_test_mae: float
    modelo_entrenado: Any


def _calcular_rmse(y_real: np.ndarray, y_pred: np.ndarray) -> float:
    """Calcula la raíz del error cuadrático medio (RMSE)."""
    return float(np.sqrt(mean_squared_error(y_real, y_pred)))


def _crear_instancia_modelo(tipo_modelo: str, params: dict[str, Any]) -> Any:
    """Instancia el regresor correspondiente según el identificador del modelo."""
    if tipo_modelo == "regresion_lineal":
        return Ridge(**params)
    if tipo_modelo == "random_forest":
        return RandomForestRegressor(random_state=42, **params)
    raise ValueError(
        f"Tipo de modelo no soportado: '{tipo_modelo}'. "
        "Opciones válidas: 'regresion_lineal', 'random_forest'."
    )


def optimizar_modelo(
    tipo_modelo: str,
    X_train: np.ndarray,
    y_train: np.ndarray,
    X_val: np.ndarray,
    y_val: np.ndarray,
    X_test: np.ndarray,
    y_test: np.ndarray,
    espacio_personalizado: dict[str, list[Any]] | None = None,
    *,
    historial_validacion: dict[tuple, tuple[float, int]] | None = None,
) -> ResultadoOptimizacion:
    """Optimiza hiperparámetros con Train/Val y evalúa el ganador sobre Test.

    Args:
        tipo_modelo: 'regresion_lineal' o 'random_forest'.
        X_train: Características de entrenamiento.
        y_train: Variable objetivo de entrenamiento.
        X_val: Características de validación para selección de hiperparámetros.
        y_val: Variable objetivo de validación.
        X_test: Características de test (reservadas hasta elegir configuración).
        y_test: Variable objetivo de test.
        espacio_personalizado: Diccionario opcional para acotar la rejilla.
        historial_validacion: Suma y recuento de errores por configuración
            en los incrementos de esta búsqueda, en orden temporal.

    Returns:
        ResultadoOptimizacion con el modelo reentrenado en Train+Val y métricas en Test.
    """
    if tipo_modelo not in {"regresion_lineal", "random_forest"}:
        raise ValueError(
            f"Tipo de modelo no soportado: '{tipo_modelo}'. "
            "Opciones válidas: 'regresion_lineal', 'random_forest'."
        )

    if len(X_train) == 0 or len(X_val) == 0 or len(X_test) == 0:
        raise ValueError("Los conjuntos train, val y test no pueden estar vacíos.")

    config = obtener_configuracion_optimizacion()
    if espacio_personalizado is not None:
        rejilla = espacio_personalizado
    elif tipo_modelo in config.espacios_hiperparametros:
        rejilla = config.espacios_hiperparametros[tipo_modelo]
    else:
        raise ValueError(
            f"No hay espacio de hiperparámetros definido para '{tipo_modelo}'."
        )

    mejor_rmse_val = float("inf")
    mejores_params: dict[str, Any] = {}

    # 1. Fase de búsqueda: exclusivamente sobre Train y Validation (Test permanece intacto)
    for combinacion in ParameterGrid(rejilla):
        candidato = _crear_instancia_modelo(tipo_modelo, combinacion)
        candidato.fit(X_train, y_train)
        pred_val = candidato.predict(X_val)
        rmse_val = _calcular_rmse(y_val, pred_val)

        if historial_validacion is not None:
            # Cada test usa solo las validaciones disponibles hasta su fecha.
            clave = tuple(sorted(combinacion.items()))
            suma, cantidad = historial_validacion.get(clave, (0.0, 0))
            suma += rmse_val
            cantidad += 1
            historial_validacion[clave] = (suma, cantidad)
            rmse_val = suma / cantidad

        if rmse_val < mejor_rmse_val:
            mejor_rmse_val = rmse_val
            mejores_params = dict(combinacion)

    # 2. Ajuste final con Train + Validation usando la configuración ganadora
    X_train_val = np.vstack([X_train, X_val])
    y_train_val = np.concatenate([y_train, y_val])

    modelo_final = _crear_instancia_modelo(tipo_modelo, mejores_params)
    modelo_final.fit(X_train_val, y_train_val)

    # 3. Evaluación única sobre el conjunto de Test reservado
    pred_test = modelo_final.predict(X_test)
    rmse_test = _calcular_rmse(y_test, pred_test)
    mae_test = float(mean_absolute_error(y_test, pred_test))

    return ResultadoOptimizacion(
        tipo_modelo=tipo_modelo,
        mejores_hiperparametros=mejores_params,
        metrica_validacion_rmse=mejor_rmse_val,
        metrica_test_rmse=rmse_test,
        metrica_test_mae=mae_test,
        modelo_entrenado=modelo_final,
    )
