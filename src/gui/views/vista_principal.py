import tkinter as tk
from pathlib import Path
from tkinter import filedialog, font, ttk

import pandas as pd

from data.carga_csv import cargar_csv


class VistaPrincipal(ttk.Frame):
    """Presenta `datos` y el resumen del CSV cargado en la ventana `ventana`."""

    def __init__(self, ventana: tk.Tk) -> None:
        super().__init__(ventana)
        self.datos: pd.DataFrame | None = None

        fondo_cabecera = "#123B44"
        titulo = font.nametofont("TkDefaultFont").copy()
        titulo.configure(size=19, weight="bold")
        self._fuente_titulo = titulo

        cabecera = tk.Frame(self, background=fondo_cabecera, padx=24, pady=20)
        cabecera.pack(fill="x")
        tk.Label(
            cabecera,
            text="Visualizador de demanda",
            font=titulo,
            foreground="#FFFFFF",
            background=fondo_cabecera,
        ).pack(anchor="w")

        contenido = ttk.Frame(self, padding=(24, 20))
        contenido.pack(fill="both", expand=True)
        self._boton = ttk.Button(
            contenido, text="Abrir CSV…", command=self.seleccionar_csv
        )
        self._boton.pack(anchor="w")
        self._archivo = ttk.Label(
            contenido, text="Ningún archivo seleccionado", wraplength=480
        )
        self._archivo.pack(fill="x", pady=(16, 8))
        ttk.Separator(contenido).pack(fill="x", pady=(0, 12))
        self._estado = ttk.Label(
            contenido,
            text="Selecciona un CSV con fechas y valores de demanda.",
            wraplength=480,
        )
        self._estado.pack(fill="x")
        self._boton.focus_set()

    def seleccionar_csv(self) -> None:
        """Abre el selector de archivos y carga el CSV elegido."""
        ruta = filedialog.askopenfilename(
            parent=self,
            title="Seleccionar datos de demanda",
            filetypes=(("Archivos CSV", "*.csv"), ("Todos los archivos", "*")),
        )
        if ruta:
            self.cargar_archivo(ruta)

    def cargar_archivo(self, ruta: str | Path) -> None:
        """Carga `ruta` y actualiza los datos y el resumen visibles."""
        ruta = Path(ruta)
        self._archivo.configure(text=ruta.name)
        try:
            self.datos = cargar_csv(ruta)
        except (OSError, ValueError) as error:
            self.datos = None
            self._estado.configure(
                text=f"Error de carga\n{error}", foreground="#9C2B26"
            )
            return

        fechas = self.datos["fecha"]
        periodo = f"{fechas.min():%d/%m/%Y} a {fechas.max():%d/%m/%Y}"
        self._estado.configure(
            text=f"Observaciones válidas: {len(self.datos)}\nPeriodo: {periodo}",
            foreground="#245D4D",
        )


def abrir_vista_principal() -> None:
    """Abre la ventana principal del visualizador de demanda."""
    ventana = tk.Tk()
    ventana.title("Visualizador de demanda")
    ventana.geometry("620x360")
    ventana.minsize(540, 340)
    VistaPrincipal(ventana).pack(fill="both", expand=True)
    ventana.mainloop()
