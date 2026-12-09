import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, root_mean_squared_error

from models.modelo_demanda import ModeloDemanda

RETARDOS = (1, 2, 3)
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
    """Entrena el modelo seleccionado o ambos con los mismos retardos."""
    if len(entrenamiento) < max(RETARDOS) + 2:
        raise ValueError("Se necesitan al menos cinco filas de entrenamiento.")

    ejemplos = entrenamiento.copy()
    for retardo in RETARDOS:
        ejemplos[f"demanda_lag_{retardo}"] = ejemplos["demanda"].shift(retardo)
    ejemplos = ejemplos.iloc[max(RETARDOS) :]
    modelos = crear_modelos_demanda(nombre_modelo)
    for modelo in modelos.values():
        modelo.entrenar(ejemplos)
    return modelos, ejemplos


def pronosticar(
    modelo: ModeloDemanda, entrenamiento: pd.Series, pasos: int
) -> list[float]:
    """Pronostica la ventana completa usando las predicciones como nuevos retardos."""
    historial = entrenamiento.tail(max(RETARDOS)).tolist()
    predicciones = []
    for _ in range(pasos):
        fila = pd.DataFrame(
            [{f"demanda_lag_{retardo}": historial[-retardo] for retardo in RETARDOS}]
        )
        prediccion = float(modelo.predecir(fila).iat[0])
        predicciones.append(prediccion)
        historial.append(prediccion)
    return predicciones


def errores(reales: pd.Series, predicciones: pd.Series) -> str:
    """Resume el MAE y el RMSE en las unidades de la demanda."""
    mae = mean_absolute_error(reales, predicciones)
    rmse = root_mean_squared_error(reales, predicciones)
    return f"MAE {mae:.2f} · RMSE {rmse:.2f}"
