import pandas as pd
import pytest

from src.gui.views.grafica_comparativa import construir_grafica_comparativa


@pytest.fixture
def series_ejemplo():
    """Prepara DataFrames de entrenamiento y validación válidos."""
    historico = pd.DataFrame(
        {
            "fecha": pd.date_range("2026-01-01", periods=3, freq="D"),
            "demanda": [20000.0, 21000.0, 20500.0],
        }
    )
    validacion = pd.DataFrame(
        {
            "fecha": pd.date_range("2026-01-04", periods=2, freq="D"),
            "demanda": [22000.0, 21500.0],
        }
    )
    predicciones = {
        "Bosque aleatorio": [21900.0, 21600.0],
        "Regresión Ridge": [22100.0, 21400.0],
    }
    return historico, validacion, predicciones


class TestGraficaComparativa:
    """Suite de pruebas unitarias para construir_grafica_comparativa."""

    def test_construye_estructura_completa_con_varios_modelos(self, series_ejemplo):
        historico, validacion, predicciones = series_ejemplo

        resultado = construir_grafica_comparativa(
            historico=historico,
            validacion=validacion,
            predicciones_modelos=predicciones,
        )

        # 1 serie histórica + 1 real + 2 modelos = 4 series
        assert len(resultado["series"]) == 4
        assert resultado["total_puntos_validacion"] == 2
        assert resultado["modelos_comparados"] == [
            "Bosque aleatorio",
            "Regresión Ridge",
        ]
        assert resultado["rango_y"] == {"min": 20000.0, "max": 22100.0}
        assert len(resultado["eje_x"]) == 5

    def test_funciona_sin_historico(self, series_ejemplo):
        _, validacion, predicciones = series_ejemplo
        historico_vacio = pd.DataFrame(columns=["fecha", "demanda"])

        resultado = construir_grafica_comparativa(
            historico=historico_vacio,
            validacion=validacion,
            predicciones_modelos={"Bosque aleatorio": [21900.0, 21600.0]},
        )

        # Solo 1 real + 1 modelo = 2 series
        assert len(resultado["series"]) == 2
        assert resultado["series"][0]["id"] == "real"

    def test_falla_si_longitud_prediccion_no_coincide(self, series_ejemplo):
        historico, validacion, _ = series_ejemplo

        with pytest.raises(ValueError, match="tiene 1 puntos, pero validación tiene 2"):
            construir_grafica_comparativa(
                historico=historico,
                validacion=validacion,
                predicciones_modelos={"Bosque aleatorio": [21900.0]},
            )

    def test_falla_si_faltan_columnas_requeridas(self, series_ejemplo):
        _, validacion, predicciones = series_ejemplo
        df_mal = pd.DataFrame({"dia": ["2026-01-01"], "valor": [100.0]})

        with pytest.raises(ValueError, match="columnas 'fecha' y 'demanda'"):
            construir_grafica_comparativa(
                historico=df_mal,
                validacion=validacion,
                predicciones_modelos=predicciones,
            )

    def test_falla_si_prediccion_contiene_nan(self, series_ejemplo):
        historico, validacion, _ = series_ejemplo

        with pytest.raises(ValueError, match="valores no finitos"):
            construir_grafica_comparativa(
                historico=historico,
                validacion=validacion,
                predicciones_modelos={"Regresión Ridge": [22000.0, float("nan")]},
            )
