import sys

import pandas as pd
import pytest

from desarrolloscrum import main


def _escribir_demanda_con_fechas(ruta, dias: int = 400) -> None:
    fechas = pd.date_range("2025-01-01", periods=dias, freq="D")
    lineas = ["fecha;demanda"]
    for indice, fecha in enumerate(fechas):
        lineas.append(f"{fecha:%Y-%m-%d};{100 + (indice % 7) * 5 + indice * 0.1:.1f}")
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")


@pytest.mark.integration
def test_prevision_guarda_el_modelo_y_la_consola_muestra_su_ficha(
    tmp_path, monkeypatch, capsys
):
    csv = tmp_path / "demanda.csv"
    _escribir_demanda_con_fechas(csv)
    modelo = tmp_path / "modelos" / "demanda.pkl"

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "desarrolloscrum",
            "prevision",
            str(csv),
            "--entrenamiento",
            "5 meses",
            "--test",
            "1 mes",
            "--guardar-modelo",
            str(modelo),
        ],
    )
    main()
    capsys.readouterr()
    assert modelo.is_file()

    monkeypatch.setattr(
        sys, "argv", ["desarrolloscrum", "modelo", "cargar", str(modelo)]
    )
    main()
    salida = capsys.readouterr().out
    assert "Modelo cargado desde" in salida
    assert "Paso temporal: 1 days" in salida
    assert "Variable observada: Demanda real" in salida
    corrupto = tmp_path / "roto.pkl"
    corrupto.write_bytes(b"incorrecto")
    monkeypatch.setattr("builtins.input", lambda mensaje: str(modelo))
    monkeypatch.setattr(
        sys, "argv", ["desarrolloscrum", "modelo", "cargar", str(corrupto)]
    )
    main()
    assert "Modelo cargado desde" in capsys.readouterr().out
    assert "Random Forest" in salida and "Regresión lineal" in salida

    monkeypatch.setattr(
        sys, "argv", ["desarrolloscrum", "modelo", "ficha", str(modelo)]
    )
    main()
    ficha = capsys.readouterr().out
    assert "Ficha del modelo: Random Forest" in ficha
    assert "Ficha del modelo: Regresión lineal" in ficha
    assert "Algoritmo: RandomForestRegressor" in ficha
    assert "Algoritmo: LinearRegression" in ficha
    assert "Periodo de entrenamiento: " in ficha
    assert "Filas de entrenamiento: 150" not in ficha
    assert "Filas de entrenamiento: 153" in ficha
    assert "Retardos: lag 1, lag 2, lag 3" in ficha
    assert "Test: MAE" in ficha


@pytest.mark.integration
def test_modelo_ficha_avisa_si_el_fichero_no_existe(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "argv",
        ["desarrolloscrum", "modelo", "ficha", str(tmp_path / "ausente.pkl")],
    )

    with pytest.raises(SystemExit) as salida:
        main()

    assert salida.value.code == 1
    assert "No existe el modelo indicado" in capsys.readouterr().err
