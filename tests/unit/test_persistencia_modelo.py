from pathlib import Path

import pandas as pd
import pytest

from data.serie_temporal import preparar_serie_temporal
from models.modelo_demanda import ModeloDemanda
from models.persistencia import cargar_modelo, guardar_modelo


def _crear_modelo_entrenado() -> tuple[ModeloDemanda, pd.DataFrame, dict[str, float]]:
    fechas = pd.date_range("2025-01-01", periods=20, freq="D")
    demandas = [100.0 + i * 4.5 for i in range(20)]
    datos = pd.DataFrame({"fecha": fechas, "demanda": demandas})

    entrenamiento, validacion = preparar_serie_temporal(
        datos, retardos=(1, 2, 3), proporcion_validacion=0.25
    )
    modelo = ModeloDemanda(n_estimators=15, random_state=42)
    modelo.entrenar(entrenamiento)
    metricas = modelo.evaluar(validacion)
    return modelo, validacion, metricas


@pytest.mark.unit
def test_guardar_y_cargar_modelo_conserva_predicciones_y_metadatos(
    tmp_path: Path,
) -> None:
    modelo, validacion, metricas = _crear_modelo_entrenado()
    predicciones_originales = modelo.predecir(validacion)

    ruta_modelo = tmp_path / "modelo_ree.joblib"
    guardar_modelo(
        modelo,
        ruta_modelo,
        descripcion="Modelo diario de previsión de demanda peninsular",
        paso_temporal="diario",
        variable_observada="demanda",
        metricas=metricas,
    )

    recuperado = cargar_modelo(ruta_modelo, directorio_confianza=tmp_path)
    modelo_cargado = recuperado["modelo"]
    metadatos = recuperado["metadatos"]

    predicciones_cargadas = modelo_cargado.predecir(validacion)
    pd.testing.assert_series_equal(predicciones_originales, predicciones_cargadas)

    assert (
        metadatos["descripcion"] == "Modelo diario de previsión de demanda peninsular"
    )
    assert metadatos["paso_temporal"] == "diario"
    assert metadatos["variable_observada"] == "demanda"
    assert metadatos["metodo_predictivo"] == "RandomForestRegressor"
    assert metadatos["hiperparametros"]["n_estimators"] == 15
    assert metadatos["metricas"] == metricas


@pytest.mark.unit
def test_cargar_modelo_rechaza_archivo_corrupto_o_fuera_de_confianza(
    tmp_path: Path,
) -> None:
    modelo, _, metricas = _crear_modelo_entrenado()
    ruta_modelo = tmp_path / "modelo_seguro.joblib"
    guardar_modelo(
        modelo,
        ruta_modelo,
        descripcion="Prueba integridad",
        paso_temporal="horario",
        metricas=metricas,
    )

    # Rechaza ruta fuera del directorio de confianza
    otro_dir = tmp_path / "otro"
    otro_dir.mkdir()
    with pytest.raises(ValueError, match="confianza"):
        cargar_modelo(ruta_modelo, directorio_confianza=otro_dir)

    # Rechaza archivo modificado/corrupto
    ruta_modelo.write_bytes(b"datos corruptos")
    with pytest.raises(ValueError, match="corrupto"):
        cargar_modelo(ruta_modelo, directorio_confianza=tmp_path)


@pytest.mark.unit
def test_guardar_modelo_valida_estado_y_extension(tmp_path: Path) -> None:
    modelo_sin_entrenar = ModeloDemanda()
    with pytest.raises(ValueError, match="entrenado"):
        guardar_modelo(
            modelo_sin_entrenar,
            tmp_path / "vacio.joblib",
            descripcion="No entrenado",
            paso_temporal="diario",
        )

    modelo, _, _ = _crear_modelo_entrenado()
    with pytest.raises(ValueError, match="Extensión|Formato"):
        guardar_modelo(
            modelo,
            tmp_path / "modelo.pkl",
            descripcion="Extensión incorrecta",
            paso_temporal="diario",
        )
