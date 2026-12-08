import sys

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
    for modelo in ("Bosque aleatorio", "Regresión Ridge"):
        assert f"{modelo} | Entrenamiento: MAE" in salida
        assert f"{modelo} | Test: MAE" in salida
