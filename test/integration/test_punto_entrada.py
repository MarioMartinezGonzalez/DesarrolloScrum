from importlib.metadata import distribution

import pytest


@pytest.mark.integration
def test_punto_de_entrada_instalado(monkeypatch, capsys):
    paquete = distribution("desarrolloscrum")
    entrada = paquete.entry_points.select(group="console_scripts")[
        "desarrolloscrum"
    ].load()

    monkeypatch.setattr("sys.argv", ["desarrolloscrum"])
    entrada()
    ayuda = capsys.readouterr().out
    assert "Previsión y visualización de la demanda eléctrica" in ayuda

    monkeypatch.setattr("sys.argv", ["desarrolloscrum", "--version"])
    with pytest.raises(SystemExit) as salida:
        entrada()
    assert salida.value.code == 0
    assert capsys.readouterr().out.strip() == f"desarrolloscrum {paquete.version}"
