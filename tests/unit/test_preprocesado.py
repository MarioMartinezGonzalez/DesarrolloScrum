import pandas as pd
import pytest

from data.preprocesado import preprocesar_demanda
from data.serie_temporal import separar_ventanas


@pytest.mark.unit
@pytest.mark.parametrize(
    ("metodo", "opciones", "esperados"),
    [
        ("eliminar", {}, [10.0, 20.0, 60.0, 200.0]),
        ("media", {"ventana": pd.Timedelta(days=3)}, [10.0, 20.0, 60.0, 30.0, 200.0]),
        ("mediana", {"ventana": pd.Timedelta(days=3)}, [10.0, 20.0, 60.0, 20.0, 200.0]),
        ("constante", {"constante": 0.0}, [10.0, 20.0, 60.0, 0.0, 200.0]),
    ],
)
def test_trata_nulos_sin_usar_observaciones_posteriores(metodo, opciones, esperados):
    datos = pd.DataFrame(
        {
            "fecha": pd.date_range("2025-01-01", periods=5),
            "demanda": [10, 20, 60, None, 200],
        }
    )
    resultado = preprocesar_demanda(datos, metodo, **opciones)
    assert resultado["demanda"].tolist() == esperados
    assert datos["demanda"].isna().sum() == 1


@pytest.mark.unit
def test_separacion_mensual_con_hueco_en_limite():
    fechas = pd.Series(pd.date_range("2024-01-01", periods=13, freq="MS"))
    datos = pd.DataFrame({"fecha": fechas, "demanda": 42.0}).drop(index=0)

    entrenamiento, test = separar_ventanas(
        datos, pd.DateOffset(months=12), pd.DateOffset(months=1), fechas
    )

    assert len(entrenamiento) == 11
    assert len(test) == 1
    assert entrenamiento["fecha"].max() < test["fecha"].min()
    with pytest.raises(ValueError, match="no cubre ambas ventanas"):
        separar_ventanas(
            datos, pd.DateOffset(months=13), pd.DateOffset(months=1), fechas
        )
