from importlib.metadata import distribution

import pytest


@pytest.mark.integration
def test_punto_de_entrada_instalado(monkeypatch, capsys):
    paquete = distribution("desarrolloscrum")
    entrada = paquete.entry_points.select(group="console_scripts")[
        "desarrolloscrum"
    ].load()

    monkeypatch.setattr("sys.argv", ["desarrolloscrum", "--help"])
    with pytest.raises(SystemExit) as salida_ayuda:
        entrada()
    assert salida_ayuda.value.code == 0
    ayuda = capsys.readouterr().out
    assert "Previsión y visualización de la demanda eléctrica" in ayuda

    monkeypatch.setattr("sys.argv", ["desarrolloscrum", "--version"])
    with pytest.raises(SystemExit) as salida:
        entrada()
    assert salida.value.code == 0
    assert capsys.readouterr().out.strip() == f"desarrolloscrum {paquete.version}"


@pytest.mark.integration
def test_punto_de_entrada_abre_la_vista(monkeypatch):
    from desarrolloscrum import main
    from gui.views import vista_principal

    llamadas = []
    monkeypatch.setattr("sys.argv", ["desarrolloscrum"])
    monkeypatch.setattr(
        vista_principal, "abrir_vista_principal", lambda: llamadas.append(True)
    )

    main()

    assert llamadas == [True]
