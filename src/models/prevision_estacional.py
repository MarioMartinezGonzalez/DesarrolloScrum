from functools import partial

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import LinearRegression

from models.modelo_demanda import ModeloDemanda
from models.prevision import RANDOM_FOREST, REGRESION_LINEAL

SEMANA = pd.Timedelta(days=7)
VENTANA_RECIENTE = pd.Timedelta(hours=6)
_REGRESORES = {
    REGRESION_LINEAL: LinearRegression,
    RANDOM_FOREST: partial(
        RandomForestRegressor,
        n_estimators=40,
        max_depth=8,
        min_samples_leaf=32,
        max_samples=0.5,
        n_jobs=2,
        random_state=42,
    ),
}


def perfil_semanal(historial: pd.Series, fechas: pd.DatetimeIndex) -> pd.Series:
    """Recupera la demanda observada siete días antes de cada instante."""
    anteriores = historial.reindex(fechas - SEMANA)
    return pd.Series(anteriores.to_numpy(), index=fechas, name="perfil_semanal")


def _variables(
    historial: pd.Series,
    fechas: pd.DatetimeIndex,
    horizonte: pd.Timedelta,
    cambios_recientes: pd.Series,
) -> pd.DataFrame:
    ajuste = cambios_recientes.reindex(
        fechas - horizonte, method="ffill", tolerance=VENTANA_RECIENTE
    )
    fase_diaria = 2 * np.pi * (60 * fechas.hour + fechas.minute) / (24 * 60)
    return pd.DataFrame(
        {
            "perfil_semanal": perfil_semanal(historial, fechas),
            "cambio_reciente": ajuste.to_numpy(),
            "seno_hora": np.sin(fase_diaria),
            "coseno_hora": np.cos(fase_diaria),
            "fin_de_semana": fechas.day_of_week >= 5,
        },
        index=fechas,
    )


def pronosticar_estacional(
    historial: pd.Series,
    fechas: pd.DatetimeIndex,
    horizonte: pd.Timedelta,
    *,
    nombre_modelo: str,
) -> pd.Series | None:
    """Corrige el perfil semanal con el regresor elegido y el historial disponible."""
    if nombre_modelo not in _REGRESORES:
        raise ValueError(f"Modelo no soportado: {nombre_modelo}")
    if not pd.Timedelta(0) < horizonte <= SEMANA:
        raise ValueError(
            "El horizonte del modelo estacional debe ser de hasta siete días."
        )
    if historial.empty or (fechas <= historial.index[-1]).any():
        raise ValueError("La previsión debe empezar después de la última observación.")

    cambios = historial - perfil_semanal(historial, historial.index)
    cambios_recientes = cambios.rolling(VENTANA_RECIENTE, min_periods=1).mean().dropna()
    ejemplos = _variables(historial, historial.index, horizonte, cambios_recientes)
    objetivo = historial - ejemplos["perfil_semanal"]
    utilizables = ejemplos.notna().all(axis=1) & objetivo.notna()
    if utilizables.sum() < len(ejemplos.columns):
        return None

    variables = _variables(historial, fechas, horizonte, cambios_recientes)
    if variables.isna().any().any():
        return None
    modelo = _REGRESORES[nombre_modelo]()
    modelo.fit(ejemplos.loc[utilizables], objetivo.loc[utilizables])
    return (variables["perfil_semanal"] + modelo.predict(variables)).clip(lower=0)


def pronosticar_con_perfil(
    modelo: ModeloDemanda, historial: pd.Series, fechas: pd.DatetimeIndex
) -> tuple[pd.Series, bool]:
    """Combina el modelo a un paso con perfiles semanales ajustados al nivel actual."""
    recientes = historial.loc[historial.index > historial.index[-1] - VENTANA_RECIENTE]
    perfiles = []
    for semana in range(1, 5):
        desfase = semana * SEMANA
        anteriores = historial.reindex(recientes.index - desfase)
        anteriores.index = recientes.index
        ajuste = (recientes - anteriores).median()
        if pd.notna(ajuste):
            perfil = historial.reindex(fechas - desfase)
            perfil.index = fechas
            perfiles.append(perfil + ajuste)

    guia = pd.Series(index=fechas, dtype=float)
    if perfiles:
        guia = pd.concat(perfiles, axis=1).median(axis=1)

    valores = historial.tail(max(modelo.retardos)).tolist()
    predicciones = []
    for fecha, nivel in guia.items():
        prediccion = modelo.predecir_siguiente(valores)
        if pd.notna(nivel):
            # Al alejarse del último dato real se acumula el error recursivo.
            horas = (fecha - historial.index[-1]) / pd.Timedelta(hours=1)
            peso = min(0.5, horas / 2)
            prediccion += peso * (nivel - prediccion)
        predicciones.append(prediccion)
        valores.append(prediccion)
    return pd.Series(predicciones, index=fechas), bool(guia.notna().any())
