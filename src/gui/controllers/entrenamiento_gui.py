"""Controlador de entrenamiento y evaluación de modelos desde la interfaz gráfica.

Desacopla la lógica de entrenamiento, validación, evaluación en test y manejo
de errores explicativos de los componentes visuales de la GUI.
"""

from dataclasses import dataclass
from typing import Any

import numpy as np

from models.optimizador_hiperparametros import (
    ResultadoOptimizacion,
    optimizar_modelo,
)


@dataclass
class RespuestaEntrenamientoGUI:
    """Estructura estandarizada que consume la vista gráfica tras entrenar."""

    exito: bool
    mensaje: str
    tipo_modelo: str | None = None
    hiperparametros: dict[str, Any] | None = None
    metricas_test: dict[str, float] | None = None
    predicciones_test: np.ndarray | None = None
    modelo_entrenado: Any = None


def dividir_serie_cronologica(
    X: np.ndarray,
    y: np.ndarray,
    proporcion_train: float = 0.70,
    proporcion_val: float = 0.15,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Divide la serie temporal respetando estrictamente el orden cronológico.

    Args:
        X: Matriz de características ordenadas temporalmente.
        y: Vector objetivo ordenado temporalmente.
        proporcion_train: Fracción destinada a entrenamiento.
        proporcion_val: Fracción destinada a validación.

    Returns:
        Tupla (X_train, y_train, X_val, y_val, X_test, y_test).
    """
    if X is None or y is None:
        raise ValueError("No se han cargado datos de entrada para entrenar el modelo.")

    X_arr = np.asarray(X, dtype=float)
    y_arr = np.asarray(y, dtype=float)

    if X_arr.ndim == 1:
        X_arr = X_arr.reshape(-1, 1)

    if len(X_arr) != len(y_arr):
        raise ValueError(
            f"Inconsistencia de dimensiones: X tiene {len(X_arr)} filas "
            f"e y tiene {len(y_arr)} elementos."
        )

    if len(X_arr) < 10:
        raise ValueError(
            "La serie temporal debe contener al menos 10 observaciones "
            "para dividir en entrenamiento, validación y test."
        )

    if np.isnan(X_arr).any() or np.isnan(y_arr).any():
        raise ValueError(
            "Los datos contienen valores nulos (NaN). "
            "Ejecuta el preprocesado antes de entrenar."
        )

    if (
        proporcion_train <= 0
        or proporcion_val <= 0
        or (proporcion_train + proporcion_val) >= 1.0
    ):
        raise ValueError(
            "Las proporciones de train y val deben ser positivas y sumar menos de 1.0."
        )

    n_total = len(X_arr)
    idx_train = int(n_total * proporcion_train)
    idx_val = int(n_total * (proporcion_train + proporcion_val))

    if idx_train == 0 or idx_val <= idx_train or idx_val >= n_total:
        raise ValueError(
            "El tamaño de la serie no permite generar subconjuntos no vacíos."
        )

    return (
        X_arr[:idx_train],
        y_arr[:idx_train],
        X_arr[idx_train:idx_val],
        y_arr[idx_train:idx_val],
        X_arr[idx_val:],
        y_arr[idx_val:],
    )


def ejecutar_entrenamiento_y_evaluacion_gui(
    tipo_modelo: str,
    X: np.ndarray | None,
    y: np.ndarray | None,
    proporcion_train: float = 0.70,
    proporcion_val: float = 0.15,
    espacio_personalizado: dict[str, list[Any]] | None = None,
) -> RespuestaEntrenamientoGUI:
    """Entrena con train/val, evalúa en test y genera respuesta para la GUI.

    Captura cualquier error de validación o ajuste y devuelve un mensaje
    explicativo apto para mostrar directamente en la interfaz gráfica.
    """
    try:
        X_train, y_train, X_val, y_val, X_test, y_test = dividir_serie_cronologica(
            X=X,
            y=y,
            proporcion_train=proporcion_train,
            proporcion_val=proporcion_val,
        )

        resultado: ResultadoOptimizacion = optimizar_modelo(
            tipo_modelo=tipo_modelo,
            X_train=X_train,
            y_train=y_train,
            X_val=X_val,
            y_val=y_val,
            X_test=X_test,
            y_test=y_test,
            espacio_personalizado=espacio_personalizado,
        )

        predicciones_test = resultado.modelo_entrenado.predict(X_test)
        metricas = {
            "rmse_validacion": round(resultado.metrica_validacion_rmse, 4),
            "rmse_test": round(resultado.metrica_test_rmse, 4),
            "mae_test": round(resultado.metrica_test_mae, 4),
        }

        mensaje_ok = (
            f"Modelo '{tipo_modelo}' entrenado y evaluado correctamente. "
            f"RMSE en test: {metricas['rmse_test']} | "
            f"MAE en test: {metricas['mae_test']}."
        )

        return RespuestaEntrenamientoGUI(
            exito=True,
            mensaje=mensaje_ok,
            tipo_modelo=tipo_modelo,
            hiperparametros=resultado.mejores_hiperparametros,
            metricas_test=metricas,
            predicciones_test=predicciones_test,
            modelo_entrenado=resultado.modelo_entrenado,
        )

    except (ValueError, TypeError) as exc:
        return RespuestaEntrenamientoGUI(
            exito=False,
            mensaje=f"Error al entrenar o evaluar el modelo: {exc}",
        )
