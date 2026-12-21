from math import isfinite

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
def test_prepara_los_retardos_al_entrenar_con_la_serie_limpia() -> None:
    fechas = pd.date_range("2025-01-01", periods=20, freq="D")
    datos = pd.DataFrame({"fecha": fechas, "demanda": [100.0 + i for i in range(20)]})

    modelo = ModeloDemanda(n_estimators=10, random_state=42)
    ejemplos = modelo.entrenar(datos)

    assert len(ejemplos) == 17
    assert modelo.columnas_caracteristicas == [
        "demanda_lag_1",
        "demanda_lag_2",
        "demanda_lag_3",
    ]
    assert modelo.predecir(datos).notna().all()
    assert isfinite(modelo.predecir_siguiente([100.0, 101.0, 102.0]))
    assert set(modelo.evaluar(datos)) == {"MAE", "RMSE", "MAPE", "R2"}


@pytest.mark.unit
def test_usa_los_retardos_configurados() -> None:
    datos = pd.DataFrame({"demanda": [10.0, 20.0, 30.0, 40.0, 50.0]})

    modelo = ModeloDemanda(n_estimators=5, random_state=42, retardos=(1, 2))
    ejemplos = modelo.entrenar(datos)

    assert modelo.columnas_caracteristicas == ["demanda_lag_1", "demanda_lag_2"]
    assert len(ejemplos) == 3
    with pytest.raises(ValueError):
        modelo.predecir_siguiente([10.0])


@pytest.mark.unit
def test_modelo_demanda_errores() -> None:
    modelo = ModeloDemanda()
    df_valido = pd.DataFrame({"demanda": [100.0], "demanda_lag_1": [95.0]})

    with pytest.raises(RuntimeError):
        modelo.predecir(df_valido)

    with pytest.raises(ValueError):
        modelo.entrenar(pd.DataFrame({"demanda": [100.0]}))


@pytest.mark.unit
def test_rechaza_entrenar_sin_demanda_o_con_nulos() -> None:
    modelo = ModeloDemanda(n_estimators=5, random_state=42)
    retardos = {"demanda_lag_1": [1.0], "demanda_lag_2": [2.0], "demanda_lag_3": [3.0]}

    with pytest.raises(ValueError, match="debe incluir 'demanda'"):
        modelo.entrenar(pd.DataFrame(retardos))
    with pytest.raises(ValueError, match="no puede contener nulos"):
        modelo.entrenar(pd.DataFrame({"demanda": [None], **retardos}))


@pytest.mark.unit
def test_predecir_y_evaluar_exigen_datos_utilizables() -> None:
    modelo = ModeloDemanda(n_estimators=5, random_state=42)
    modelo.entrenar(pd.DataFrame({"demanda": [10.0, 20.0, 30.0, 40.0, 50.0]}))

    with pytest.raises(ValueError, match="observaciones suficientes"):
        modelo.predecir(pd.DataFrame({"demanda": [1.0, 2.0]}))
    with pytest.raises(ValueError, match="columna 'demanda'"):
        modelo.evaluar(pd.DataFrame({"demanda_lag_1": [1.0]}))
