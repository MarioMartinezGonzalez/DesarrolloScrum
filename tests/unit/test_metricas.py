import pytest

from utils.metricas import calcular_metricas


@pytest.mark.unit
def test_calcular_metricas_valores_validos() -> None:
    y_real = [100.0, 200.0, 300.0]
    y_pred = [110.0, 190.0, 300.0]

    resultado = calcular_metricas(y_real, y_pred)

    assert set(resultado.keys()) == {"MAE", "RMSE", "MAPE", "R2"}
    assert resultado["MAE"] == pytest.approx(6.6667, rel=1e-3)
    assert resultado["MAPE"] == pytest.approx(5.0, rel=1e-3)


@pytest.mark.unit
def test_calcular_metricas_errores() -> None:
    with pytest.raises(ValueError):
        calcular_metricas([], [])
    with pytest.raises(ValueError):
        calcular_metricas([100.0, 200.0], [100.0])
    with pytest.raises(ValueError):
        calcular_metricas([0.0, 0.0], [1.0, 2.0])


@pytest.mark.unit
def test_calcular_metricas_rechaza_formas_y_valores_no_validos() -> None:
    with pytest.raises(ValueError, match="unidimensionales"):
        calcular_metricas([[1.0, 2.0]], [1.0])
    with pytest.raises(ValueError, match="finitos"):
        calcular_metricas([1.0, float("inf")], [1.0, 2.0])
