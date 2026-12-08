import pytest

from gui.views.componente_metricas import (
    construir_tarjetas_metricas,
    formatear_numero_es,
    formatear_valor_metrica,
    renderizar_panel_metricas_html,
)


@pytest.mark.unit
@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        (125.456, "125,46"),
        (1250.4, "1.250,40"),
        (0.0, "0,00"),
    ],
)
def test_formatear_numero_es(valor: float, esperado: str) -> None:
    assert formatear_numero_es(valor) == esperado


@pytest.mark.unit
@pytest.mark.parametrize(
    ("nombre", "valor", "esperado"),
    [
        ("MAE", 142.35, "142,35"),
        ("RMSE", 1210.1, "1.210,10"),
        ("MAPE", 0.0154, "1,54 %"),
        ("MAPE", 1.85, "1,85 %"),
        ("MAE", None, "--"),
    ],
)
def test_formatear_valor_metrica(
    nombre: str, valor: float | None, esperado: str
) -> None:
    assert formatear_valor_metrica(nombre, valor) == esperado


@pytest.mark.unit
def test_construir_tarjetas_metricas_estado_vacio() -> None:
    tarjetas = construir_tarjetas_metricas(None)

    assert [t["codigo"] for t in tarjetas] == ["MAE", "RMSE", "MAPE"]
    assert all(t["valor_formateado"] == "--" for t in tarjetas)


@pytest.mark.unit
def test_renderizar_panel_metricas_html_muestra_valores_formateados() -> None:
    metricas = {"MAE": 84.321, "RMSE": 1112.9, "MAPE": 0.014}

    html = renderizar_panel_metricas_html(metricas)

    assert 'id="panel-metricas"' in html
    assert 'data-metrica="MAE"' in html
    assert "84,32" in html
    assert "1.112,90" in html
    assert "1,40 %" in html
