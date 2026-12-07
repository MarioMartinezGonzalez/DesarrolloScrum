from collections.abc import Sequence
from math import ceil

import pandas as pd
from pandas.api.types import is_datetime64_any_dtype, is_numeric_dtype


def preparar_serie_temporal(
    datos: pd.DataFrame,
    *,
    retardos: Sequence[int] = (1, 2, 3),
    proporcion_validacion: float = 0.2,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Devuelve las particiones de entrenamiento y validación, en ese orden.

    ``datos`` es la salida de ``cargar_csv``. ``retardos`` indica cuántas
    observaciones anteriores usar y debe contener enteros positivos distintos.
    ``proporcion_validacion`` reserva la última fracción de las filas utilizables,
    redondeando hacia arriba. Ambas particiones deben contener al menos una fila.

    Cada partición contiene ``fecha``, ``demanda`` y una columna ``demanda_lag_n``
    por retardo. Las fechas deben ser únicas. Los retardos cuentan observaciones,
    aunque haya huecos en el calendario. En validación paso a paso, cada fila
    puede usar las demandas observadas antes de su fecha.
    """
    retardos = tuple(retardos)
    if not retardos or any(
        type(retardo) is not int or retardo < 1 for retardo in retardos
    ):
        raise ValueError("Los retardos deben ser enteros positivos.")
    if len(set(retardos)) != len(retardos):
        raise ValueError("Los retardos deben ser distintos.")
    if not 0 < proporcion_validacion < 1:
        raise ValueError("La proporción de validación debe estar entre 0 y 1.")

    columnas = ["fecha", "demanda"]
    if not all(columna in datos for columna in columnas):
        raise ValueError("Se requieren las columnas fecha y demanda.")
    if not is_datetime64_any_dtype(datos["fecha"]) or not is_numeric_dtype(
        datos["demanda"]
    ):
        raise ValueError("Se requieren fechas convertidas y demanda numérica.")

    serie = datos.loc[:, columnas].sort_values("fecha", ignore_index=True)
    if serie.isna().any().any():
        raise ValueError("La serie debe estar limpia y sin valores nulos.")
    if serie["fecha"].duplicated().any():
        raise ValueError("La serie contiene fechas duplicadas.")

    historial = max(retardos)
    total_util = len(serie) - historial
    if total_util < 2:
        raise ValueError(
            "No hay suficientes observaciones para los retardos y la división."
        )
    corte = total_util - ceil(total_util * proporcion_validacion)
    if corte == 0:
        raise ValueError("La proporción de validación deja el entrenamiento vacío.")

    for retardo in retardos:
        serie[f"demanda_lag_{retardo}"] = serie["demanda"].shift(retardo)

    utilizables = serie.iloc[historial:]
    entrenamiento = utilizables.iloc[:corte].reset_index(drop=True)
    validacion = utilizables.iloc[corte:].reset_index(drop=True)
    return entrenamiento, validacion
