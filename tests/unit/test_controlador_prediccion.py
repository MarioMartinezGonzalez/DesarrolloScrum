from pathlib import Path

import pytest

from gui.controllers.controlador_prediccion import ControladorPrediccion


def _crear_csv_valido(tmp_path: Path) -> Path:
    """Genera un archivo CSV temporal con 12 observaciones horarias válidas."""
    archivo_csv = tmp_path / "demanda_prueba.csv"
    lineas = ["fecha;demanda"]
    valores = [
        21000.0,
        20500.0,
        20100.0,
        19800.0,
        20200.0,
        21500.0,
        23400.0,
        25100.0,
        26300.0,
        26800.0,
        26500.0,
        25900.0,
    ]
    for hora, demanda in enumerate(valores):
        lineas.append(f"2026-01-10 {hora:02d}:00:00;{demanda}")

    archivo_csv.write_text("\n".join(lineas), encoding="utf-8")
    return archivo_csv


@pytest.mark.unit
def test_entrenar_sin_datos_devuelve_error_controlado() -> None:
    controlador = ControladorPrediccion()

    resultado = controlador.entrenar_y_evaluar()

    assert resultado["exito"] is False
    assert "No hay datos cargados" in resultado["mensaje"]


@pytest.mark.unit
def test_cargar_csv_inexistente_devuelve_error(tmp_path: Path) -> None:
    controlador = ControladorPrediccion()
    ruta_falsa = tmp_path / "no_existe.csv"

    resultado = controlador.cargar_datos(ruta_falsa)

    assert resultado["exito"] is False
    assert isinstance(resultado["mensaje"], str)
    assert len(resultado["mensaje"]) > 0


@pytest.mark.unit
@pytest.mark.parametrize(
    "nombre_modelo",
    ["Bosque aleatorio", "Regresión Ridge"],
)
def test_flujo_completo_devuelve_metricas_y_series_desacopladas(
    tmp_path: Path, nombre_modelo: str
) -> None:
    ruta_csv = _crear_csv_valido(tmp_path)
    controlador = ControladorPrediccion()

    res_carga = controlador.cargar_datos(ruta_csv)
    assert res_carga["exito"] is True
    assert res_carga["num_filas"] == 12

    res_prep = controlador.preprocesar(metodo="eliminar")
    assert res_prep["exito"] is True

    res_eval = controlador.entrenar_y_evaluar(
        retardos=(1, 2, 3),
        proporcion_validacion=0.25,
        nombre_modelo=nombre_modelo,
    )

    assert res_eval["exito"] is True
    assert res_eval["modelo"] == nombre_modelo
    assert isinstance(res_eval["metricas"], dict)
    assert "MAE" in res_eval["metricas"]
    assert "RMSE" in res_eval["metricas"]
    assert "MAPE" in res_eval["metricas"]
    assert all(isinstance(v, float) for v in res_eval["metricas"].values())

    serie = res_eval["serie_comparativa"]
    assert isinstance(serie["fechas"], list)
    assert isinstance(serie["real"], list)
    assert isinstance(serie["predicha"], list)
    assert len(serie["fechas"]) == len(serie["real"]) == len(serie["predicha"]) > 0
    assert all(isinstance(f, str) for f in serie["fechas"])
    assert all(isinstance(v, float) for v in serie["real"])
    assert all(isinstance(v, float) for v in serie["predicha"])


@pytest.mark.unit
def test_generar_pronostico_sin_modelo_devuelve_error() -> None:
    controlador = ControladorPrediccion()

    resultado = controlador.generar_pronostico(pasos=3)

    assert resultado["exito"] is False
    assert "entrenado" in resultado["mensaje"].lower()
