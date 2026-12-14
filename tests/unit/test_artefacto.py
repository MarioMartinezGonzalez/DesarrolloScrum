import pandas as pd
import pytest

from models.artefacto import (
    ArtefactoModelo,
    cargar_modelos,
    construir_ficha,
    formatear_ficha,
    guardar_modelos,
)
from models.prevision import entrenar_modelos
from utils.metricas import calcular_metricas


def _entrenamiento(dias: int = 60) -> pd.DataFrame:
    fechas = pd.date_range("2025-01-01", periods=dias, freq="D")
    return pd.DataFrame(
        {"fecha": fechas, "demanda": [100 + indice * 0.5 for indice in range(dias)]}
    )


def _artefacto() -> ArtefactoModelo:
    entrenamiento = _entrenamiento()
    modelos, ejemplos = entrenar_modelos(entrenamiento)
    nombre = "Regresión Ridge"
    modelo = modelos[nombre]
    metricas = {
        "Entrenamiento": calcular_metricas(
            ejemplos["demanda"], modelo.predecir(ejemplos)
        )
    }
    ficha = construir_ficha(
        nombre,
        modelo,
        origen="demanda.csv",
        entrenamiento=entrenamiento,
        metricas=metricas,
    )
    return ArtefactoModelo(fichas={nombre: ficha}, modelos={nombre: modelo})


@pytest.mark.unit
def test_guardar_y_cargar_conserva_los_modelos_y_su_ficha(tmp_path):
    artefacto = _artefacto()
    nombre = artefacto.nombres[0]
    origen = artefacto.modelos[nombre]

    destino = guardar_modelos(tmp_path / "modelo.pkl", artefacto)
    recuperado = cargar_modelos(destino)

    assert recuperado.nombres == [nombre]
    assert recuperado.fichas[nombre] == artefacto.fichas[nombre]
    fila = pd.DataFrame({"demanda_lag_1": [10.0], "demanda_lag_2": [9.0], "demanda_lag_3": [8.0]})
    assert recuperado.modelos[nombre].predecir(fila).iat[0] == pytest.approx(
        origen.predecir(fila).iat[0]
    )


@pytest.mark.unit
def test_la_ficha_resume_algoritmo_retardos_y_metricas(tmp_path):
    artefacto = _artefacto()
    ficha = artefacto.fichas["Regresión Ridge"]

    assert ficha.algoritmo == "Ridge"
    assert ficha.retardos == (1, 2, 3)
    assert ficha.filas_entrenamiento == 60
    assert ficha.parametros["alpha"] == 1.0

    texto = formatear_ficha(ficha)

    assert texto.startswith("Ficha del modelo: Regresión Ridge")
    assert "Algoritmo: Ridge" in texto
    assert "lag 1, lag 2, lag 3" in texto
    assert "01/01/2025 – 01/03/2025" in texto
    assert "Entrenamiento: MAE" in texto


@pytest.mark.unit
def test_rechaza_ficheros_que_no_son_modelos(tmp_path):
    with pytest.raises(ValueError):
        cargar_modelos(tmp_path / "no-existe.pkl")

    ajeno = tmp_path / "ajeno.pkl"
    ajeno.write_bytes(b"no es un modelo")
    with pytest.raises(ValueError):
        cargar_modelos(ajeno)


@pytest.mark.unit
def test_no_guarda_un_artefacto_sin_modelos(tmp_path):
    with pytest.raises(ValueError):
        guardar_modelos(
            tmp_path / "modelo.pkl", ArtefactoModelo(fichas={}, modelos={})
        )
