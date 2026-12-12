"""Pruebas unitarias para la gráfica temporal y ficha del modelo (Tarea 2)."""

import numpy as np
import pytest

from gui.views.ficha_y_grafica_modelo import (
    DatosGraficaModelo,
    FichaModelo,
    construir_especificacion_grafica,
    construir_ficha_modelo,
    formatear_ficha_texto,
    preparar_datos_grafica,
)


class TestFichaYGraficaModelo:
    """Suite de pruebas para validar la gráfica y ficha técnica del modelo."""

    def test_construir_y_formatear_ficha_completa(self):
        """Verifica que la ficha incluye variable, paso, método, params y métricas."""
        ficha = construir_ficha_modelo(
            variable="Demanda eléctrica (MW)",
            metodo="Random Forest",
            hiperparametros={"n_estimators": 100, "max_depth": 10},
            metricas={"rmse_test": 125.4567, "mae_test": 98.1234},
        )

        assert isinstance(ficha, FichaModelo)
        assert ficha.variable == "Demanda eléctrica (MW)"
        assert ficha.paso_temporal == "1 paso (por defecto)"
        assert ficha.metodo == "Random Forest"
        assert ficha.hiperparametros == {"n_estimators": 100, "max_depth": 10}
        assert ficha.metricas == {"rmse_test": 125.4567, "mae_test": 98.1234}

        texto = formatear_ficha_texto(ficha)
        assert "Variable: Demanda eléctrica (MW)" in texto
        assert "Paso temporal: 1 paso (por defecto)" in texto
        assert "Método: Random Forest" in texto
        assert "n_estimators=100" in texto
        assert "rmse_test: 125.4567" in texto

    def test_preparar_datos_y_construir_grafica_mismo_eje(self):
        """Comprueba que se representan observados y predicción en el mismo eje."""
        eje = ["2025-01-01", "2025-01-02", "2025-01-03", "2025-01-04"]
        observados = [21000.0, 22500.0, 23100.0, 22800.0]
        predichos = [21100.0, 22400.0, 23000.0, 22950.0]

        datos = preparar_datos_grafica(
            eje_temporal=eje,
            valores_observados=observados,
            curva_predicha=predichos,
            variable="Demanda eléctrica (MW)",
        )
        assert isinstance(datos, DatosGraficaModelo)
        assert datos.paso_temporal == "1 paso (por defecto)"

        ficha = construir_ficha_modelo(
            variable="Demanda eléctrica (MW)",
            metodo="Regresión Lineal",
            hiperparametros={"alpha": 1.0, "fit_intercept": True},
            metricas={"rmse_test": 118.5},
        )

        grafica = construir_especificacion_grafica(datos=datos, ficha=ficha)
        assert grafica["eje_x"]["valores"] == eje
        assert len(grafica["series"]) == 2
        assert grafica["series"][0]["tipo"] == "puntos"
        assert grafica["series"][0]["valores"] == observados
        assert grafica["series"][1]["tipo"] == "linea"
        assert grafica["series"][1]["valores"] == predichos
        assert grafica["ficha"]["paso_temporal"] == "1 paso (por defecto)"

    def test_error_si_longitudes_no_coinciden(self):
        """Verifica ValueError si eje temporal, observados y predichos difieren."""
        with pytest.raises(ValueError, match="misma longitud"):
            preparar_datos_grafica(
                eje_temporal=[0, 1, 2],
                valores_observados=[10.0, 20.0, 30.0],
                curva_predicha=[11.0, 21.0],
                variable="Demanda",
            )

    def test_error_si_hay_valores_nan_en_series(self):
        """Verifica ValueError si las series contienen NaN."""
        with pytest.raises(ValueError, match="NaN"):
            preparar_datos_grafica(
                eje_temporal=[0, 1],
                valores_observados=[10.0, np.nan],
                curva_predicha=[10.5, 20.5],
                variable="Demanda",
            )

    def test_error_ficha_sin_metricas_o_variable_vacia(self):
        """Verifica validaciones de campos obligatorios en la ficha técnica."""
        with pytest.raises(ValueError, match="variable"):
            construir_ficha_modelo("", "Ridge", {}, {"rmse": 1.0})

        with pytest.raises(ValueError, match="métrica"):
            construir_ficha_modelo("Demanda", "Ridge", {}, {})
