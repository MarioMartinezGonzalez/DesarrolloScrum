from collections.abc import Sequence
from math import sqrt

import numpy as np
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def calcular_metricas(
    y_real: Sequence[float], y_pred: Sequence[float]
) -> dict[str, float]:
    """Calcula métricas de evaluación entre valores reales y predichos.

    Devuelve un diccionario con ``MAE``, ``RMSE``, ``MAPE`` (porcentaje) y ``R2``.
    Lanza ValueError si las secuencias están vacías, tienen distinta longitud
    o contienen valores no finitos.
    """
    reales = np.asarray(y_real, dtype="float64")
    predichos = np.asarray(y_pred, dtype="float64")

    if reales.ndim != 1 or predichos.ndim != 1:
        raise ValueError("Las series real y predicha deben ser unidimensionales.")
    if len(reales) == 0 or len(reales) != len(predichos):
        raise ValueError(
            "Las series deben contener al menos un valor y tener la misma longitud."
        )
    if not np.isfinite(reales).all() or not np.isfinite(predichos).all():
        raise ValueError("Los valores reales y predichos deben ser finitos.")

    mae = float(mean_absolute_error(reales, predichos))
    rmse = float(sqrt(mean_squared_error(reales, predichos)))
    r2 = float(r2_score(reales, predichos)) if len(reales) >= 2 else float("nan")

    no_cero = reales != 0
    if not np.any(no_cero):
        raise ValueError(
            "No se puede calcular el MAPE cuando toda la demanda real es 0."
        )
    mape = float(
        np.mean(np.abs((reales[no_cero] - predichos[no_cero]) / reales[no_cero])) * 100
    )

    return {
        "MAE": round(mae, 4),
        "RMSE": round(rmse, 4),
        "MAPE": round(mape, 4),
        "R2": round(r2, 4),
    }
