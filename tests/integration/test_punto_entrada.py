from importlib.metadata import distribution
from unittest.mock import Mock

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
def test_punto_de_entrada_inicia_el_visor_local(monkeypatch):
    from desarrolloscrum import main
    from gui.views import vista_principal

    aplicacion = Mock()
    monkeypatch.setattr("sys.argv", ["desarrolloscrum", "--port", "8766"])
    monkeypatch.setattr(vista_principal, "crear_aplicacion", lambda: aplicacion)

    main()

    aplicacion.run.assert_called_once_with(host="127.0.0.1", port=8766)
