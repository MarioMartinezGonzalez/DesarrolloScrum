import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

from models.modelo_demanda import RETARDOS, ModeloDemanda

REGRESION_LINEAL = "Regresión lineal"
RANDOM_FOREST = "Random Forest"
MODELOS_DEMANDA = {
    REGRESION_LINEAL: lambda: ModeloDemanda(regresor=LinearRegression()),
    RANDOM_FOREST: ModeloDemanda,
}


def crear_modelos_demanda(nombre: str | None = None) -> dict[str, ModeloDemanda]:
    """Crea un modelo por nombre o todos los modelos disponibles."""
    if nombre is not None and nombre not in MODELOS_DEMANDA:
        raise ValueError(f"Modelo no soportado: {nombre}")
    nombres = MODELOS_DEMANDA if nombre is None else (nombre,)
    return {clave: MODELOS_DEMANDA[clave]() for clave in nombres}


def entrenar_modelos(
    entrenamiento: pd.DataFrame, *, nombre_modelo: str | None = None
) -> tuple[dict[str, ModeloDemanda], pd.DataFrame]:
    """Entrena el modelo seleccionado o ambos con los mismos retardos.

    Cada modelo prepara sus retardos a partir de la ventana recibida, así que
    basta con pasarle la serie limpia de ``fecha`` y ``demanda``.
    """
    if len(entrenamiento) < max(RETARDOS) + 2:
        raise ValueError("Se necesitan al menos cinco filas de entrenamiento.")

    modelos = crear_modelos_demanda(nombre_modelo)
    ejemplos = entrenamiento
    for modelo in modelos.values():
        ejemplos = modelo.entrenar(entrenamiento)
    return modelos, ejemplos


def pronosticar(
    modelo: ModeloDemanda, entrenamiento: pd.Series, pasos: int
) -> list[float]:
    """Pronostica la ventana completa usando las predicciones como nuevos retardos."""
    maximo = max(modelo.retardos)
    if len(entrenamiento) < maximo:
        raise ValueError("El historial no cubre los retardos del modelo.")

    historial = entrenamiento.tail(maximo).tolist()
    predicciones = []
    for _ in range(pasos):
        prediccion = modelo.predecir_siguiente(historial)
        predicciones.append(prediccion)
        historial.append(prediccion)
    return predicciones


def errores(reales: pd.Series, predicciones: pd.Series) -> str:
    """Resume el MAE y el RMSE en las unidades de la demanda."""
    mae = mean_absolute_error(reales, predicciones)
    rmse = root_mean_squared_error(reales, predicciones)
    return f"MAE {mae:.2f} · RMSE {rmse:.2f}"
