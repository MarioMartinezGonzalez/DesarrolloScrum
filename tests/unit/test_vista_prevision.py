"""Tests de la ventana de previsión, ejecutables sin pantalla."""

import sys
import types
from pathlib import Path

import pandas as pd
import pytest
from matplotlib.backends.backend_agg import FigureCanvasAgg


class _Widget:
    """Doble mínimo de un widget de customtkinter."""

    def __init__(self, *args, **kwargs):
        self.opciones = dict(kwargs)
        self.texto = ""

    def pack(self, *args, **kwargs):
        return self

    def grid(self, *args, **kwargs):
        return self

    def grid_propagate(self, *args, **kwargs):
        return self

    def grid_columnconfigure(self, *args, **kwargs):
        return None

    def grid_rowconfigure(self, *args, **kwargs):
        return None

    def configure(self, **kwargs):
        self.opciones.update(kwargs)

    def cget(self, clave):
        return self.opciones.get(clave)

    def insert(self, indice, texto):
        self.texto += texto

    def delete(self, *args):
        self.texto = ""

    def get(self):
        return self.texto

    def set(self, valor):
        self.texto = valor


class _Ventana(_Widget):
    def title(self, *args, **kwargs):
        return None

    def geometry(self, *args, **kwargs):
        return None

    def minsize(self, *args, **kwargs):
        return None

    def grid_columnconfigure(self, *args, **kwargs):
        return None

    def grid_rowconfigure(self, *args, **kwargs):
        return None

    def update_idletasks(self):
        return None

    def mainloop(self):
        return None


class _Variable:
    """Doble de ``StringVar`` sin necesidad de un intérprete Tk."""

    def __init__(self, valor=""):
        self.valor = valor

    def get(self):
        return self.valor

    def set(self, valor):
        self.valor = str(valor)


class _Lienzo:
    """Sustituye el lienzo de Tk por uno de Agg, que no abre ventanas."""

    def __init__(self, figura, master=None):
        self.figura = figura
        self.graficos_agg = FigureCanvasAgg(figura)
        self.dibujos = 0

    def get_tk_widget(self):
        return _Widget()

    def draw(self):
        self.dibujos += 1


def _sin_efecto(*args, **kwargs):
    return None


def _modulo_customtkinter() -> types.ModuleType:
    modulo = types.ModuleType("customtkinter")
    modulo.CTk = _Ventana
    for nombre in (
        "CTkButton",
        "CTkComboBox",
        "CTkEntry",
        "CTkFrame",
        "CTkLabel",
        "CTkTextbox",
    ):
        setattr(modulo, nombre, _Widget)
    modulo.CTkFont = _Widget
    modulo.StringVar = _Variable
    modulo.set_appearance_mode = _sin_efecto
    return modulo


@pytest.fixture(scope="module")
def vista():
    sys.modules["customtkinter"] = _modulo_customtkinter()
    with pytest.MonkeyPatch.context() as parche:
        import gui.views.vista_prevision as modulo

        parche.setattr(modulo, "FigureCanvasTkAgg", _Lienzo)
        yield modulo


def _csv_demanda(ruta: Path, dias: int = 500, nulo_en: int | None = None) -> Path:
    fechas = pd.date_range("2024-01-01", periods=dias, freq="D")
    lineas = ["fecha;demanda"]
    for indice, fecha in enumerate(fechas):
        if indice == nulo_en:
            lineas.append(f"{fecha:%Y-%m-%d};")
        else:
            lineas.append(
                f"{fecha:%Y-%m-%d};{100 + (indice % 7) * 5 + indice * 0.1:.1f}"
            )
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    return ruta


def _abrir(vista, monkeypatch, demo: Path | None):
    monkeypatch.setattr(vista, "ruta_demo", lambda: demo)
    return vista.VentanaPrevision()


def _capturar(monkeypatch, vista, nombre: str) -> list:
    mensajes = []
    monkeypatch.setattr(
        vista.messagebox, nombre, lambda *args, **kwargs: mensajes.append(args)
    )
    return mensajes


@pytest.mark.unit
def test_precarga_el_csv_de_demo_al_iniciar(vista, monkeypatch, tmp_path):
    demo = _csv_demanda(tmp_path / "demo.csv")

    ventana = _abrir(vista, monkeypatch, demo)

    assert ventana._ruta.get() == str(demo)
    assert ventana._controlador is not None
    assert ventana._ruta_cargada == demo
    assert "500 filas" in ventana._resumen_label.cget("text")
    assert "Demostración" in ventana._estado.cget("text")


@pytest.mark.unit
def test_sin_demo_la_ventana_arranca_vacia(vista, monkeypatch):
    ventana = _abrir(vista, monkeypatch, None)

    assert ventana._ruta.get() == ""
    assert ventana._controlador is None
    assert ventana._resumen_label.cget("text") == "Ningún CSV cargado."
    assert "Selecciona un CSV" in ventana._estado.cget("text")


@pytest.mark.unit
def test_una_demo_ilegible_no_impide_abrir_la_ventana(vista, monkeypatch, tmp_path):
    demo = tmp_path / "demo.csv"
    demo.write_text("otra;cosa\n2025-01-01;10\n", encoding="utf-8")

    ventana = _abrir(vista, monkeypatch, demo)

    assert ventana._ruta.get() == ""
    assert "No se pudo leer el CSV" in ventana._resumen_label.cget("text")


@pytest.mark.unit
def test_examinar_carga_el_archivo_seleccionado(vista, monkeypatch, tmp_path):
    ventana = _abrir(vista, monkeypatch, None)
    csv = _csv_demanda(tmp_path / "demanda.csv", dias=30)
    monkeypatch.setattr(
        vista.filedialog, "askopenfilename", lambda **kwargs: str(csv)
    )

    ventana._examinar()

    assert ventana._ruta.get() == str(csv)
    assert ventana._controlador is not None
    assert "30 filas" in ventana._resumen_label.cget("text")


@pytest.mark.unit
def test_examinar_cancelado_no_cambia_la_ruta(vista, monkeypatch):
    ventana = _abrir(vista, monkeypatch, None)
    monkeypatch.setattr(vista.filedialog, "askopenfilename", lambda **kwargs: "")

    ventana._examinar()

    assert ventana._ruta.get() == ""


@pytest.mark.unit
def test_ejecutar_sin_csv_avisa(vista, monkeypatch):
    ventana = _abrir(vista, monkeypatch, None)
    avisos = _capturar(monkeypatch, vista, "showwarning")

    ventana._ejecutar()

    assert avisos
    assert ventana._metricas.get() == "Ejecuta una previsión para ver las métricas."


@pytest.mark.unit
def test_ejecutar_rechaza_duraciones_invalidas(vista, monkeypatch, tmp_path):
    ventana = _abrir(vista, monkeypatch, _csv_demanda(tmp_path / "demo.csv"))
    ventana._entrenamiento.set("doce meses")
    errores = _capturar(monkeypatch, vista, "showerror")

    ventana._ejecutar()

    assert errores
    assert "Demostración" in ventana._estado.cget("text")


@pytest.mark.unit
def test_ejecutar_exige_ventana_para_media_movil(vista, monkeypatch, tmp_path):
    ventana = _abrir(vista, monkeypatch, _csv_demanda(tmp_path / "demo.csv"))
    ventana._metodo_combo.set("Media móvil")
    ventana._parametro_ventana.set("1 mes")
    errores = _capturar(monkeypatch, vista, "showerror")

    ventana._ejecutar()

    assert errores
    assert "horas o días" in str(errores[0])


@pytest.mark.unit
def test_ejecutar_muestra_metricas_y_grafica(vista, monkeypatch, tmp_path):
    ventana = _abrir(vista, monkeypatch, _csv_demanda(tmp_path / "demo.csv"))
    errores = _capturar(monkeypatch, vista, "showerror")

    ventana._ejecutar()

    assert not errores
    metricas = ventana._metricas.get()
    assert "Modelo" in metricas
    assert "Bosque aleatorio" in metricas
    assert "Regresión Ridge" in metricas
    assert "Previsión completada" in ventana._estado.cget("text")
    assert len(ventana._ejes.lines) == 3
    assert ventana._lienzo.dibujos >= 2


@pytest.mark.unit
def test_un_csv_corto_muestra_el_error_sin_romper_la_ventana(
    vista, monkeypatch, tmp_path
):
    ventana = _abrir(vista, monkeypatch, _csv_demanda(tmp_path / "demo.csv", dias=30))
    errores = _capturar(monkeypatch, vista, "showerror")

    ventana._ejecutar()

    assert errores
    assert ventana._estado.cget("text").startswith("Error:")
    assert ventana._boton.cget("state") == "normal"


@pytest.mark.unit
def test_cambiar_metodo_habilita_solo_sus_parametros(vista, monkeypatch):
    ventana = _abrir(vista, monkeypatch, None)

    ventana._cambiar_metodo("Media móvil")
    assert ventana._parametro_ventana.cget("state") == "normal"
    assert ventana._parametro_constante.cget("state") == "disabled"

    ventana._cambiar_metodo("Constante")
    assert ventana._parametro_ventana.cget("state") == "disabled"
    assert ventana._parametro_constante.cget("state") == "normal"

    ventana._cambiar_metodo("Eliminar filas")
    assert ventana._parametro_ventana.cget("state") == "disabled"
    assert ventana._parametro_constante.cget("state") == "disabled"
