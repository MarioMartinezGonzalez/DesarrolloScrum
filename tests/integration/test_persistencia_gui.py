from io import StringIO
from pathlib import Path

import pandas as pd
import pytest

from data.serie_temporal import preparar_serie_temporal
from gui.controllers.entrenamiento_gui import (
    _optimizar,
    cargar_modelo_gui,
    ejecutar_entrenamiento_y_evaluacion_gui,
    guardar_ultimo_modelo_gui,
)
from models.persistencia import cargar_modelo
from models.prevision import REGRESION_LINEAL


@pytest.mark.integration
def test_guardar_cargar_y_reoptimizar_modelo_gui(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import gui.controllers.entrenamiento_gui as modulo_gui

    monkeypatch.setattr(modulo_gui, "DIRECTORIO_MODELOS_GUI", tmp_path)

    fechas = pd.date_range("2025-01-01", periods=30, freq="h")
    demandas = [200.0 + i * 2.0 for i in range(30)]
    csv_texto = "fecha,demanda\n" + "\n".join(
        f"{f.isoformat()},{d}" for f, d in zip(fechas, demandas, strict=True)
    )

    resultado = ejecutar_entrenamiento_y_evaluacion_gui(
        StringIO(csv_texto),
        nombre_modelo=REGRESION_LINEAL,
        metodo_nulos="eliminar",
        proporcion_test=0.2,
        optimizar=True,
    )
    assert resultado["exito"] is True

    res_guardar = guardar_ultimo_modelo_gui("modelo_test_gui.joblib")
    assert res_guardar["exito"] is True

    res_cargar = cargar_modelo_gui("modelo_test_gui.joblib")
    assert res_cargar["exito"] is True
    assert "hiperparametros" in res_cargar["metadatos"]

    # Verifica que el modelo recuperado predice y puede volver a optimizarse
    recuperado = cargar_modelo(
        tmp_path / "modelo_test_gui.joblib", directorio_confianza=tmp_path
    )
    modelo_cargado = recuperado["modelo"]
    datos = pd.DataFrame({"fecha": fechas, "demanda": demandas})
    entrenamiento, test = preparar_serie_temporal(datos, proporcion_validacion=0.2)

    predicciones = modelo_cargado.predecir(test)
    assert len(predicciones) == len(test)

    reoptimizado, resumen = _optimizar(
        REGRESION_LINEAL, modelo_cargado, entrenamiento, test
    )
    assert len(reoptimizado.predecir(test)) == len(test)
    assert "rmse_test" in resumen
