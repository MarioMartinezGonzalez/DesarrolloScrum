from io import StringIO
from pathlib import Path

import pandas as pd
import pytest

from data.carga_csv import cargar_csv, leer_tabla_csv
from data.serie_temporal import preparar_serie_temporal


@pytest.mark.integration
@pytest.mark.parametrize(
    ("nombre", "filas", "ultima_fecha"),
    [
        ("Dataset_Prevision_Demanda.csv", 114_048, "2026-01-31 23:55"),
        ("Dataset_Optimizacion_Demanda.csv", 201_312, "2026-11-30 23:55"),
    ],
)
def test_carga_demanda_real_de_los_datasets_del_campus(nombre, filas, ultima_fecha):
    ruta = (
        Path(__file__).resolve().parents[2] / "data" / "DatasetsCampusVirtual" / nombre
    )

    datos = cargar_csv(ruta)

    assert len(datos) == filas
    assert datos["fecha"].iloc[[0, -1]].tolist() == [
        pd.Timestamp("2025-01-01 00:00"),
        pd.Timestamp(ultima_fecha),
    ]
    assert datos["demanda"].iloc[:2].tolist() == [24620, 24701]


@pytest.mark.integration
def test_carga_el_dataset_mensual_de_ree():
    ruta = (
        Path(__file__).resolve().parents[2]
        / "data"
        / "Demanda"
        / "evolucion_demanda"
        / "Evolucion mensual de la demanda bc.csv"
    )

    datos = cargar_csv(ruta)

    assert list(datos.columns) == ["fecha", "demanda"]
    assert len(datos) == 24
    assert datos["fecha"].iloc[[0, -1]].tolist() == [
        pd.Timestamp("2024-01-01"),
        pd.Timestamp("2025-12-01"),
    ]
    assert datos["demanda"].iloc[0] == pytest.approx(22353.571734)

    entrenamiento, validacion = preparar_serie_temporal(datos)
    assert (len(entrenamiento), len(validacion)) == (16, 5)
    assert validacion["fecha"].iloc[0] == pd.Timestamp("2025-08-01")
    assert validacion["demanda_lag_1"].iloc[0] == entrenamiento["demanda"].iloc[-1]


@pytest.mark.integration
def test_descarta_filas_invalidas_y_conserva_el_orden(tmp_path):
    ruta = tmp_path / "demanda.csv"
    ruta.write_text(
        "zona, Fecha , DEMANDA \n"
        "norte,2025-02-01,200\n"
        'Fuente,2/1/2025 09:00,"10,5"\n'
        "sur,2025-02-01,0\n"
        "norte,2025-02-02,\n"
        "norte,2025-02-03,inf\n"
        "norte,2025-02-04,-5\n"
        "norte,2025-02-05,texto\n"
        "norte,13/13/2025,9\n"
        "norte,,8\n",
        encoding="utf-8-sig",
    )

    datos = cargar_csv(ruta)

    assert datos["fecha"].tolist() == [
        pd.Timestamp("2025-02-01"),
        pd.Timestamp("2025-01-02 09:00"),
        pd.Timestamp("2025-02-01"),
    ]
    assert datos["demanda"].tolist() == [200, 10.5, 0]
    assert cargar_csv(ruta, demanda_maxima=10.5)["demanda"].tolist() == [10.5, 0]


@pytest.mark.integration
@pytest.mark.parametrize(
    ("contenido", "mensaje"),
    [
        ("", "columnas obligatorias"),
        ("fecha;precio\n2025-01-01;50\n", "columnas obligatorias"),
        ("fecha;demanda;demanda\n2025-01-01;50;60\n", "deben ser únicas"),
        ("fecha;demanda\n2025-01-01;50;60\n", "línea 2"),
        ("fecha;demanda\n2025-01-01;\n", "ninguna fila|no contiene filas"),
    ],
)
def test_rechaza_csv_sin_datos_utilizables(tmp_path, contenido, mensaje):
    ruta = tmp_path / "demanda.csv"
    ruta.write_text(contenido, encoding="utf-8")

    with pytest.raises(ValueError, match=mensaje):
        cargar_csv(ruta)


@pytest.mark.integration
def test_rechaza_un_limite_de_demanda_invalido(tmp_path):
    ruta = tmp_path / "demanda.csv"
    ruta.write_text("fecha;demanda\n2025-01-01;10\n", encoding="utf-8")

    for limite in (float("inf"), -1.0):
        with pytest.raises(ValueError, match="finita y no negativa"):
            cargar_csv(ruta, demanda_maxima=limite)


@pytest.mark.integration
def test_rechaza_ficheros_que_no_son_utf8(tmp_path):
    ruta = tmp_path / "demanda.csv"
    ruta.write_bytes(b"fecha;demanda\n2025-01-01;\xff\xfe\n")

    with pytest.raises(ValueError, match="UTF-8"):
        cargar_csv(ruta)


@pytest.mark.integration
def test_rechaza_cabeceras_con_comillas_sin_cerrar(tmp_path):
    ruta = tmp_path / "demanda.csv"
    ruta.write_text('"fecha;demanda\n2025-01-01;10\n', encoding="utf-8")

    with pytest.raises(ValueError, match="columnas obligatorias"):
        cargar_csv(ruta)


@pytest.mark.integration
def test_leer_tabla_rechaza_csv_mal_formado_vacio_o_sin_datos():
    with pytest.raises(ValueError, match="tabla CSV válida"):
        leer_tabla_csv(StringIO('fecha;demanda\n2025-01-01;"10\n'))
    with pytest.raises(ValueError, match="cabecera y al menos una fila"):
        leer_tabla_csv(StringIO("fecha;demanda\n"))
    with pytest.raises(ValueError, match="CSV está vacío"):
        leer_tabla_csv(StringIO("\n\n"))
