from math import isfinite

import pandas as pd


def preprocesar_demanda(
    datos: pd.DataFrame,
    metodo: str,
    *,
    ventana: pd.Timedelta | None = None,
    constante: float | None = None,
) -> pd.DataFrame:
    """Resuelve los nulos con la opción elegida y devuelve la serie ordenada."""
    serie = datos.sort_values("fecha", ignore_index=True)
    if serie["fecha"].isna().any():
        raise ValueError("Hay fechas inválidas. Corrige el CSV y vuelve a cargarlo.")
    if serie["fecha"].duplicated().any():
        raise ValueError("Hay fechas duplicadas. Deja una observación por fecha.")

    if metodo == "eliminar":
        serie = serie.dropna(subset=["demanda"])
    elif metodo == "constante":
        if constante is None or not isfinite(constante) or constante < 0:
            raise ValueError("Introduce una constante finita y no negativa.")
        serie["demanda"] = serie["demanda"].fillna(constante)
    elif metodo in ("media", "mediana"):
        if ventana is None or ventana <= pd.Timedelta(0):
            raise ValueError("La ventana debe tener una duración positiva.")
        demanda = serie.set_index("fecha")["demanda"]
        historial = demanda.rolling(ventana, min_periods=1, closed="left")
        estimaciones = historial.mean() if metodo == "media" else historial.median()
        serie["demanda"] = demanda.fillna(estimaciones).to_numpy()
    else:
        raise ValueError("Elige eliminar, media, mediana o constante.")

    if serie.empty:
        raise ValueError("No queda ninguna observación tras el preprocesado.")
    if serie["demanda"].isna().any():
        raise ValueError(
            "Hay nulos sin observaciones previas en la ventana. "
            "Amplía la ventana o elige eliminar filas o rellenar con una constante."
        )
    return serie.reset_index(drop=True)
