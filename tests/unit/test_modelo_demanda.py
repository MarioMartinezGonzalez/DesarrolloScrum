import pandas as pd
import pytest

from data.serie_temporal import preparar_serie_temporal
from models.modelo_demanda import ModeloDemanda


@pytest.mark.unit
def test_modelo_demanda_entrena_predice_y_evalua() -> None:
    fechas = pd.date_range("2025-01-01", periods=15, freq="D")
    demandas = [100.0 + i * 5.0 for i in range(15)]
    datos = pd.DataFrame({"fecha": fechas, "demanda": demandas})

    entrenamiento, validacion = preparar_serie_temporal(
        datos, retardos=(1, 2, 3), proporcion_validacion=0.25
    )

    modelo = ModeloDemanda(n_estimators=20, random_state=42)
    modelo.entrenar(entrenamiento)

    predicciones = modelo.predecir(validacion)
    assert len(predicciones) == len(validacion)

    metricas = modelo.evaluar(validacion)
    assert set(metricas.keys()) == {"MAE", "RMSE", "MAPE", "R2"}


@pytest.mark.unit
def test_modelo_demanda_errores() -> None:
    modelo = ModeloDemanda()
    df_valido = pd.DataFrame({"demanda": [100.0], "demanda_lag_1": [95.0]})

    with pytest.raises(RuntimeError):
        modelo.predecir(df_valido)

    with pytest.raises(ValueError):
        modelo.entrenar(pd.DataFrame({"demanda": [100.0]}))
