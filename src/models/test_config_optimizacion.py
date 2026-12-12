"""Pruebas unitarias para la configuración y selección del método de optimización."""

from src.models.config_optimizacion import (
    ESPACIOS_HIPERPARAMETROS,
    EstrategiaOptimizacion,
    obtener_configuracion_optimizacion,
)


class TestConfigOptimizacion:
    """Suite de pruebas unitarias para validar la Tarea 5."""

    def test_metodo_elegido_es_grid_search(self):
        """Verifica que el método seleccionado y justificado es Grid Search."""
        config = obtener_configuracion_optimizacion()

        assert isinstance(config, EstrategiaOptimizacion)
        assert config.metodo_elegido == "grid_search"
        assert len(config.justificacion.strip()) > 50
        assert "Random Search" in config.justificacion
        assert "Optimización Bayesiana" in config.justificacion

    def test_hiperparametros_regresion_lineal_definidos(self):
        """Verifica que Regresión Lineal tiene definidos sus hiperparámetros clave."""
        config = obtener_configuracion_optimizacion()

        assert "regresion_lineal" in config.espacios_hiperparametros
        params_rl = config.espacios_hiperparametros["regresion_lineal"]

        assert "alpha" in params_rl
        assert "fit_intercept" in params_rl
        assert all(alpha > 0 for alpha in params_rl["alpha"])
        assert set(params_rl["fit_intercept"]) == {True, False}

    def test_hiperparametros_random_forest_definidos(self):
        """Verifica que Random Forest tiene definidos sus hiperparámetros clave."""
        config = obtener_configuracion_optimizacion()

        assert "random_forest" in config.espacios_hiperparametros
        params_rf = config.espacios_hiperparametros["random_forest"]

        claves_esperadas = {
            "n_estimators",
            "max_depth",
            "min_samples_split",
            "min_samples_leaf",
        }
        assert claves_esperadas.issubset(params_rf.keys())
        assert all(n > 0 for n in params_rf["n_estimators"])
        assert all(s >= 2 for s in params_rf["min_samples_split"])
        assert all(leaf >= 1 for leaf in params_rf["min_samples_leaf"])

    def test_consistencia_con_constante_global(self):
        """Verifica que la función fábrica devuelve exactamente los espacios definidos."""
        config = obtener_configuracion_optimizacion()
        assert config.espacios_hiperparametros == ESPACIOS_HIPERPARAMETROS
