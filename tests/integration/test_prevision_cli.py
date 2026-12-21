import sys

import pandas as pd
import pytest

from desarrolloscrum import main


@pytest.mark.integration
def test_consola_reintenta_preprocesado_y_evalua_ambos_modelos(
    tmp_path, monkeypatch, capsys
):
    csv = tmp_path / "demanda.csv"
    csv.write_text(
        "fecha;demanda;programada\n"
        "2025-01-01;;500\n"
        + "".join(f"2025-01-{dia:02d};{dia * 20};500\n" for dia in range(2, 10))
        + "2025-01-10;NaN;500\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(sys, "argv", ["desarrolloscrum", "prevision", str(csv)])
    respuestas = iter(
        ["2", "7 días", "s", "4", "0", "n", "4", "20", "s", "7 días", "3 días"]
    )
    monkeypatch.setattr("builtins.input", lambda _: next(respuestas))

    main()

    salida = capsys.readouterr().out
    assert "Primeras filas" in salida
    assert "inexistentes o inválidos: 2" in salida
    assert "Error de preprocesado" in salida
    assert "7 filas de entrenamiento y 3 de test" in salida
    assert "Observaciones reales para evaluar el test: 2" in salida
    for modelo in ("Random Forest", "Regresión lineal"):
        assert f"{modelo} | Entrenamiento: MAE" in salida
        assert f"{modelo} | Test: MAE" in salida


def _escribir_demanda(ruta, dias: int = 400, nulo_en: int | None = None):
    fechas = pd.date_range("2025-01-01", periods=dias, freq="D")
    lineas = ["fecha;demanda"]
    for indice, fecha in enumerate(fechas):
        if indice == nulo_en:
            lineas.append(f"{fecha:%Y-%m-%d};")
        else:
            lineas.append(
                f"{fecha:%Y-%m-%d};{100 + (indice % 7) * 5 + indice * 0.1:.1f}"
            )
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")


@pytest.mark.integration
def test_consola_no_interactiva_no_pide_respuestas(tmp_path, monkeypatch, capsys):
    csv = tmp_path / "demanda.csv"
    _escribir_demanda(csv)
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
        ],
    )

    def _prohibido(_):
        raise AssertionError("la consola no debe pedir respuestas")

    monkeypatch.setattr("builtins.input", _prohibido)

    main()

    salida = capsys.readouterr().out
    assert "400 filas" in salida
    assert "Preprocesado (eliminar): 400 filas" in salida
    assert "Entrenamiento:" in salida and "Test:" in salida
    assert "Modelo" in salida and "MAPE" in salida
    for modelo in ("Random Forest", "Regresión lineal"):
        assert modelo in salida


@pytest.mark.integration
def test_consola_no_interactiva_rellena_nulos(tmp_path, monkeypatch, capsys):
    csv = tmp_path / "demanda.csv"
    _escribir_demanda(csv, nulo_en=10)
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
            "--nulos",
            "media",
            "--ventana",
            "7 días",
        ],
    )

    def _prohibido(_):
        raise AssertionError("la consola no debe pedir respuestas")

    monkeypatch.setattr("builtins.input", _prohibido)

    main()

    salida = capsys.readouterr().out
    assert "1 nulos" in salida
    assert "Preprocesado (media): 400 filas" in salida


@pytest.mark.integration
def test_consola_no_interactiva_valida_las_opciones(tmp_path, monkeypatch, capsys):
    csv = tmp_path / "demanda.csv"
    _escribir_demanda(csv)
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
            "--nulos",
            "media",
        ],
    )

    with pytest.raises(SystemExit) as salida:
        main()

    assert salida.value.code == 1
    assert "--ventana" in capsys.readouterr().err


@pytest.mark.integration
@pytest.mark.parametrize("excepcion", [EOFError, KeyboardInterrupt])
def test_cancela_la_prevision_interactiva(tmp_path, monkeypatch, capsys, excepcion):
    csv = tmp_path / "demanda.csv"
    csv.write_text(
        "fecha;demanda\n"
        + "".join(f"2025-01-{dia:02d};{dia * 20}\n" for dia in range(1, 10)),
        encoding="utf-8",
    )
    monkeypatch.setattr(sys, "argv", ["desarrolloscrum", "prevision", str(csv)])

    def _cancelar(_):
        raise excepcion

    monkeypatch.setattr("builtins.input", _cancelar)

    with pytest.raises(SystemExit) as salida:
        main()

    assert salida.value.code == 1
    assert "cancelada" in capsys.readouterr().err


@pytest.mark.integration
def test_exige_entrenamiento_y_test_juntos(monkeypatch, capsys):
    monkeypatch.setattr(
        sys,
        "argv",
        ["desarrolloscrum", "prevision", "demanda.csv", "--entrenamiento", "1 mes"],
    )

    with pytest.raises(SystemExit) as salida:
        main()

    assert salida.value.code == 2
    assert "--test" in capsys.readouterr().err
