import os
import sys
import tkinter as tk
from pathlib import Path

import pytest

from gui.views import vista_principal


@pytest.fixture
def vista():
    if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
        pytest.skip("La prueba de la ventana requiere una pantalla o Xvfb.")
    ventana = tk.Tk()
    ventana.withdraw()
    try:
        yield vista_principal.VistaPrincipal(ventana)
    finally:
        ventana.destroy()


@pytest.mark.integration
def test_abre_un_csv_y_muestra_el_resumen(vista, monkeypatch):
    ruta = (
        Path(__file__).resolve().parents[2]
        / "data"
        / "Demanda"
        / "evolucion_demanda"
        / "Evolucion mensual de la demanda bc.csv"
    )
    monkeypatch.setattr(
        vista_principal.filedialog, "askopenfilename", lambda **_: str(ruta)
    )

    vista._boton.invoke()

    assert len(vista.datos) == 24
    assert vista._archivo.cget("text") == ruta.name
    assert "Observaciones válidas: 24" in vista._estado.cget("text")
    assert "01/01/2024 a 01/12/2025" in vista._estado.cget("text")

    monkeypatch.setattr(vista_principal.filedialog, "askopenfilename", lambda **_: "")
    vista._boton.invoke()
    assert len(vista.datos) == 24


@pytest.mark.integration
def test_un_csv_invalido_muestra_el_error_y_limpia_los_datos(vista, tmp_path):
    ruta = tmp_path / "demanda.csv"
    ruta.write_text("fecha,demanda\n2025-01-01,10\n", encoding="utf-8")
    vista.cargar_archivo(ruta)
    assert len(vista.datos) == 1

    ruta.write_text("fecha,precio\n2025-01-01,10\n", encoding="utf-8")
    vista.cargar_archivo(ruta)

    assert vista.datos is None
    assert "columnas obligatorias" in vista._estado.cget("text")
