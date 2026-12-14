import pandas as pd
import pytest

from data.serie_temporal import (
    crear_retardos,
    preparar_serie_temporal,
    separar_ventanas,
)


def _serie_de_ejemplo() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "fecha": pd.date_range("2025-01-01", freq="D", periods=7),
            "demanda": [10, 20, 30, 40, 50, 60, 70],
        }
    )


@pytest.mark.unit
def test_ordena_y_genera_retardos_solo_con_observaciones_anteriores():
    datos = _serie_de_ejemplo().iloc[[4, 1, 6, 3, 0, 5, 2]]
    original = datos.copy()

    entrenamiento, validacion = preparar_serie_temporal(
        datos, retardos=(1, 3), proporcion_validacion=0.5
    )

    assert entrenamiento["demanda"].tolist() == [40, 50]
    assert validacion["demanda"].tolist() == [60, 70]
    assert entrenamiento["demanda_lag_1"].tolist() == [30, 40]
    assert entrenamiento["demanda_lag_3"].tolist() == [10, 20]
    assert validacion["demanda_lag_1"].tolist() == [50, 60]
    assert validacion["demanda_lag_3"].tolist() == [30, 40]
    assert entrenamiento["fecha"].max() < validacion["fecha"].min()
    pd.testing.assert_frame_equal(datos, original)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("opciones", "mensaje"),
    [
        ({"retardos": (0,)}, "enteros positivos"),
        ({"retardos": (1, 1)}, "deben ser distintos"),
        ({"retardos": (6,)}, "suficientes observaciones"),
        ({"proporcion_validacion": 1}, "entre 0 y 1"),
        ({"proporcion_validacion": 0.99}, "entrenamiento vacío"),
    ],
)
def test_rechaza_parametros_que_no_permiten_dividir_la_serie(opciones, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        preparar_serie_temporal(_serie_de_ejemplo(), **opciones)


@pytest.mark.unit
def test_rechaza_fechas_duplicadas():
    datos = _serie_de_ejemplo()
    datos.loc[2, "fecha"] = datos.loc[0, "fecha"]

    with pytest.raises(ValueError, match="fechas duplicadas"):
        preparar_serie_temporal(datos)


@pytest.mark.unit
def test_crear_retardos_exige_una_demanda_numerica():
    with pytest.raises(ValueError, match="columna demanda"):
        crear_retardos(pd.DataFrame({"fecha": pd.date_range("2025-01-01", periods=4)}))
    with pytest.raises(ValueError, match="demanda numérica"):
        crear_retardos(pd.DataFrame({"demanda": ["10", "20", "30", "40"]}))


@pytest.mark.unit
def test_rechaza_columnas_tipos_o_nulos_invalidos():
    serie = _serie_de_ejemplo()

    with pytest.raises(ValueError, match="columnas fecha y demanda"):
        preparar_serie_temporal(serie[["fecha"]])
    with pytest.raises(ValueError, match="fechas convertidas"):
        preparar_serie_temporal(serie.assign(fecha=serie["fecha"].astype("string")))
    with pytest.raises(ValueError, match="sin valores nulos"):
        preparar_serie_temporal(
            serie.assign(demanda=[10.0, None, 30.0, 40.0, 50.0, 60.0, 70.0])
        )


@pytest.mark.unit
def test_separar_ventanas_rechaza_series_cortas_o_ventanas_vacias():
    datos = _serie_de_ejemplo()

    with pytest.raises(ValueError, match="al menos dos fechas"):
        separar_ventanas(
            datos,
            pd.DateOffset(days=1),
            pd.DateOffset(days=1),
            datos["fecha"].iloc[:1],
        )
    with pytest.raises(ValueError, match="duración positiva"):
        separar_ventanas(
            datos, pd.DateOffset(days=1), pd.Timedelta(0), datos["fecha"]
        )
