import pandas as pd
import pytest

from data.serie_temporal import generar_ventanas_incrementales


def _crear_serie(n_filas: int) -> pd.DataFrame:
    fechas = pd.date_range("2025-01-01", periods=n_filas, freq="D")
    return pd.DataFrame(
        {"fecha": fechas, "demanda": [100.0 + float(i) for i in range(n_filas)]}
    )


@pytest.mark.unit
def test_generar_ventanas_incrementales_orden_y_disjuncion() -> None:
    datos = _crear_serie(60)
    incrementos = generar_ventanas_incrementales(
        datos,
        tamano_entrenamiento_inicial=30,
        tamano_validacion=7,
        tamano_test=7,
    )

    assert len(incrementos) == 3

    for idx, inc in enumerate(incrementos):
        train, val, test = inc["entrenamiento"], inc["validacion"], inc["test"]
        assert len(train) == 30 + idx * 7
        assert len(val) == 7
        assert len(test) == 7

        # Orden cronológico estricto y conjuntos disjuntos
        assert train["fecha"].max() < val["fecha"].min()
        assert val["fecha"].max() < test["fecha"].min()

        fechas_train = set(train["fecha"])
        fechas_val = set(val["fecha"])
        fechas_test = set(test["fecha"])
        assert fechas_train.isdisjoint(fechas_val)
        assert fechas_val.isdisjoint(fechas_test)
        assert fechas_train.isdisjoint(fechas_test)


@pytest.mark.unit
@pytest.mark.parametrize("tamano_invalido", [0, -5, 1.5])
def test_rechaza_tamanos_invalidos(tamano_invalido: float) -> None:
    datos = _crear_serie(30)
    with pytest.raises(ValueError, match="entero positivo"):
        generar_ventanas_incrementales(
            datos,
            tamano_entrenamiento_inicial=tamano_invalido,  # type: ignore[arg-type]
            tamano_validacion=5,
            tamano_test=5,
        )


@pytest.mark.unit
def test_rechaza_datos_insuficientes() -> None:
    datos = _crear_serie(20)
    with pytest.raises(ValueError, match="Datos insuficientes"):
        generar_ventanas_incrementales(
            datos,
            tamano_entrenamiento_inicial=30,
            tamano_validacion=7,
            tamano_test=7,
        )
