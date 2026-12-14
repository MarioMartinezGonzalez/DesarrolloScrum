"""Pruebas del entrenamiento y la evaluación cronológica en el visor."""

from io import StringIO

import pandas as pd
import pytest

from gui.controllers.entrenamiento_gui import ejecutar_entrenamiento_y_evaluacion_gui
from models.modelo_demanda import ModeloDemanda


def _csv_demanda(filas):
    fechas = pd.date_range("2026-01-01", periods=len(filas), freq="h")
    return StringIO(
        "".join(
            [
                "Hora,Real\n",
                *(f"{fecha},{valor}\n" for fecha, valor in zip(fechas, filas)),
            ]
        )
    )


@pytest.mark.parametrize("nombre_modelo", ["Regresión lineal", "Random Forest"])
def test_evalua_ambos_modelos_con_test_cronologico(nombre_modelo, monkeypatch):
    ajustes = []
    entrenar = ModeloDemanda.entrenar

    def registrar_ajuste(self, entrenamiento):
        ajustes.append(entrenamiento["fecha"].tolist())
        entrenar(self, entrenamiento)

    monkeypatch.setattr(ModeloDemanda, "entrenar", registrar_ajuste)
    salida = ejecutar_entrenamiento_y_evaluacion_gui(
        _csv_demanda(range(100, 143)),
        nombre_modelo=nombre_modelo,
        metodo_nulos="eliminar",
        proporcion_test=0.25,
    )
    grafica = salida["grafica_modelo"]
    assert salida["exito"] is True
    assert salida["total_entrenamiento"] == 30
    assert salida["total_validacion"] == 10
    assert len(ajustes) == 1
    assert len(ajustes[0]) == 30
    assert ajustes[0][-1] < pd.Timestamp(grafica["eje_x"]["valores"][0])
    assert grafica["ficha"]["metodo"] == nombre_modelo
    assert grafica["ficha"]["paso_temporal"] == "60 min"
    assert grafica["ficha"]["hiperparametros"]
    assert len(grafica["series"][1]["valores"]) == 10
    assert salida["metricas"]["RMSE"] >= 0


@pytest.mark.unit
def test_optimiza_hiperparametros_y_resume_los_resultados():
    salida = ejecutar_entrenamiento_y_evaluacion_gui(
        _csv_demanda(range(100, 143)),
        nombre_modelo="Regresión lineal",
        metodo_nulos="eliminar",
        proporcion_test=0.25,
        optimizar=True,
    )
    optimizacion = salida["optimizacion"]

    assert salida["exito"] is True
    assert "optimizado" in salida["mensaje"]
    assert optimizacion["metodo"] == "grid_search"
    assert optimizacion["tipo_modelo"] == "regresion_lineal"
    assert optimizacion["combinaciones"] == 10
    assert optimizacion["filas_validacion"] == 8
    assert set(optimizacion["mejores_hiperparametros"]) == {"alpha", "fit_intercept"}
    assert optimizacion["rmse_validacion"] >= 0
    assert optimizacion["mejora_rmse"] == pytest.approx(
        optimizacion["rmse_test_sin_optimizar"] - optimizacion["rmse_test"]
    )
    assert optimizacion["rmse_test"] == pytest.approx(
        salida["metricas"]["RMSE"], abs=0.001
    )
    assert (
        salida["grafica_modelo"]["ficha"]["hiperparametros"]
        == optimizacion["mejores_hiperparametros"]
    )


@pytest.mark.unit
def test_la_optimizacion_exige_historial_suficiente():
    with pytest.raises(ValueError, match="optimizar"):
        ejecutar_entrenamiento_y_evaluacion_gui(
            _csv_demanda(range(5)),
            nombre_modelo="Random Forest",
            metodo_nulos="eliminar",
            proporcion_test=0.2,
            optimizar=True,
        )


@pytest.mark.parametrize(
    ("csv", "mensaje"),
    [
        ("Categoria,Valor\nA,10\n", "columnas"),
        ("Hora,Real\n2026-01-01,10\n", "suficientes"),
        ("Hora,Real\nno-fecha,10\n", "fechas inválidas"),
    ],
)
def test_entrenamiento_explica_los_errores_de_datos(csv, mensaje):
    with pytest.raises(ValueError, match=mensaje):
        ejecutar_entrenamiento_y_evaluacion_gui(
            StringIO(csv),
            nombre_modelo="Regresión lineal",
            metodo_nulos="eliminar",
            proporcion_test=0.2,
        )
