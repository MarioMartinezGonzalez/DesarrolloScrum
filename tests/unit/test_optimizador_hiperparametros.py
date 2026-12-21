"""Pruebas unitarias para la optimización de hiperparámetros (Tarea 4)."""

import numpy as np
import pytest

from models.optimizador_hiperparametros import (
    ResultadoOptimizacion,
    optimizar_modelo,
)


class TestOptimizadorHiperparametros:
    """Suite de pruebas para verificar Grid Search, Train/Val y reserva de Test."""

    @staticmethod
    def _generar_serie_sintetica(n_muestras: int = 90):
        """Genera una serie temporal sintética con tendencia lineal y ruido."""
        rng = np.random.default_rng(42)
        t = np.arange(n_muestras, dtype=float).reshape(-1, 1)
        y = 3.5 * t.ravel() + 10.0 + rng.normal(0, 1.5, size=n_muestras)

        # Partición cronológica estricta: 60 train, 15 val, 15 test
        return (
            t[:60],
            y[:60],
            t[60:75],
            y[60:75],
            t[75:],
            y[75:],
        )

    def test_optimizar_regresion_lineal_flujo_completo(self):
        """Verifica optimización y métricas en Test para Regresión Lineal."""
        X_train, y_train, X_val, y_val, X_test, y_test = self._generar_serie_sintetica()

        resultado = optimizar_modelo(
            tipo_modelo="regresion_lineal",
            X_train=X_train,
            y_train=y_train,
            X_val=X_val,
            y_val=y_val,
            X_test=X_test,
            y_test=y_test,
        )

        assert isinstance(resultado, ResultadoOptimizacion)
        assert resultado.tipo_modelo == "regresion_lineal"
        assert "alpha" in resultado.mejores_hiperparametros
        assert "fit_intercept" in resultado.mejores_hiperparametros
        assert resultado.metrica_validacion_rmse >= 0.0
        assert resultado.metrica_test_rmse >= 0.0
        assert resultado.metrica_test_mae >= 0.0

        predicciones = resultado.modelo_entrenado.predict(X_test)
        assert predicciones.shape == y_test.shape

    def test_optimizar_random_forest_flujo_completo(self):
        """Verifica optimización con rejilla acotada para Random Forest."""
        X_train, y_train, X_val, y_val, X_test, y_test = self._generar_serie_sintetica()

        rejilla_rapida = {
            "n_estimators": [10, 20],
            "max_depth": [3, 5],
            "min_samples_split": [2],
            "min_samples_leaf": [1],
        }

        resultado = optimizar_modelo(
            tipo_modelo="random_forest",
            X_train=X_train,
            y_train=y_train,
            X_val=X_val,
            y_val=y_val,
            X_test=X_test,
            y_test=y_test,
            espacio_personalizado=rejilla_rapida,
        )

        assert resultado.tipo_modelo == "random_forest"
        assert resultado.mejores_hiperparametros["n_estimators"] in {10, 20}
        assert resultado.mejores_hiperparametros["max_depth"] in {3, 5}
        assert resultado.metrica_test_rmse >= 0.0

    def test_reserva_estricta_de_test_en_seleccion(self):
        """Comprueba que alterar y_test no modifica los hiperparámetros elegidos."""
        X_train, y_train, X_val, y_val, X_test, y_test = self._generar_serie_sintetica()
        y_test_corrupto = y_test + 50000.0

        res_original = optimizar_modelo(
            "regresion_lineal", X_train, y_train, X_val, y_val, X_test, y_test
        )
        res_corrupto = optimizar_modelo(
            "regresion_lineal", X_train, y_train, X_val, y_val, X_test, y_test_corrupto
        )

        # La selección de hiperparámetros depende solo de Train/Val, nunca de Test
        assert (
            res_original.mejores_hiperparametros == res_corrupto.mejores_hiperparametros
        )
        assert (
            res_original.metrica_validacion_rmse == res_corrupto.metrica_validacion_rmse
        )
        assert res_original.metrica_test_rmse != res_corrupto.metrica_test_rmse

    def test_error_modelo_no_soportado(self):
        """Verifica que se lanza ValueError si el tipo de modelo no existe."""
        X_train, y_train, X_val, y_val, X_test, y_test = self._generar_serie_sintetica()

        with pytest.raises(ValueError, match="no soportado"):
            optimizar_modelo(
                "red_neuronal_inexistente",
                X_train,
                y_train,
                X_val,
                y_val,
                X_test,
                y_test,
            )

    def test_error_conjuntos_vacios(self):
        """Verifica que se lanza ValueError si algún subconjunto está vacío."""
        vacio_x = np.empty((0, 1))
        vacio_y = np.empty((0,))

        with pytest.raises(ValueError, match="vacíos"):
            optimizar_modelo(
                "regresion_lineal", vacio_x, vacio_y, vacio_x, vacio_y, vacio_x, vacio_y
            )


def test_seleccion_acumula_validaciones_sin_consultar_test():
    historial = {}
    x = np.array([[0.0], [1.0]])
    y = np.array([0.0, 1.0])

    def buscar(valor, acumulado):
        return optimizar_modelo(
            "regresion_lineal",
            x,
            y,
            np.array([[10.0]]),
            np.array([valor]),
            x,
            y,
            {"alpha": [0.0, 1000.0]},
            historial_validacion=acumulado,
        )

    buscar(10.0, historial)
    assert buscar(4.0, {}).mejores_hiperparametros["alpha"] == 1000.0
    assert buscar(4.0, historial).mejores_hiperparametros["alpha"] == 0.0
