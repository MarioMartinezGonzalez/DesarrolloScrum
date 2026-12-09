"""Interfaz de escritorio para ejecutar el flujo de previsiones."""

from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
import pandas as pd
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from gui.controllers.controlador_prevision import (
    METODOS_PREPROCESADO,
    ControladorPrevision,
    ResultadoPrevision,
    ResumenCsv,
    formatear_metricas,
    interpretar_duracion,
    interpretar_ventana,
)

COLORES_MODELOS = ("#60a5fa", "#f59e0b")
FONDO_GRAFICA = "#1f2937"
TEXTO_GRAFICA = "#e5e7eb"
RUTA_DEMO = Path(__file__).resolve().parents[3] / "data" / "demo" / "demanda_demo.csv"


def ruta_demo() -> Path | None:
    """Devuelve el CSV de demostración del repositorio, si está disponible."""
    return RUTA_DEMO if RUTA_DEMO.is_file() else None


class VentanaPrevision(ctk.CTk):
    """Ventana para configurar, ejecutar y visualizar las previsiones."""

    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title("Previsión de demanda eléctrica")
        self.geometry("1200x740")
        self.minsize(1000, 640)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._controlador: ControladorPrevision | None = None
        self._ruta_cargada: Path | None = None
        self._resumen: ResumenCsv | None = None

        self._construir_panel_lateral()
        self._construir_area_resultados()
        self._precargar_demo()

    def _construir_panel_lateral(self) -> None:
        panel = ctk.CTkFrame(self, width=340, corner_radius=0, fg_color="#111827")
        panel.grid(row=0, column=0, sticky="nsew")
        panel.grid_propagate(False)

        ctk.CTkLabel(
            panel,
            text="Previsión de demanda",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).pack(anchor="w", padx=20, pady=(24, 4))
        ctk.CTkLabel(
            panel,
            text="Carga, entrenamiento y evaluación en un solo flujo.",
            text_color="#9ca3af",
            justify="left",
            wraplength=290,
        ).pack(anchor="w", padx=20)

        ctk.CTkLabel(panel, text="Archivo CSV", anchor="w").pack(
            fill="x", padx=20, pady=(20, 4)
        )
        fila_archivo = ctk.CTkFrame(panel, fg_color="transparent")
        fila_archivo.pack(fill="x", padx=20)
        self._ruta = ctk.StringVar()
        ctk.CTkEntry(fila_archivo, textvariable=self._ruta).pack(
            side="left", fill="x", expand=True, padx=(0, 8)
        )
        ctk.CTkButton(
            fila_archivo, text="Examinar", width=90, command=self._examinar
        ).pack(side="left")

        self._resumen_label = ctk.CTkLabel(
            panel,
            text="Ningún CSV cargado.",
            anchor="w",
            justify="left",
            wraplength=290,
            text_color="#9ca3af",
        )
        self._resumen_label.pack(fill="x", padx=20, pady=(10, 16))

        ctk.CTkFrame(panel, height=1, fg_color="#374151").pack(
            fill="x", padx=20
        )

        ctk.CTkLabel(panel, text="Preprocesado de nulos", anchor="w").pack(
            fill="x", padx=20, pady=(16, 4)
        )
        self._metodo_combo = ctk.CTkComboBox(
            panel,
            values=list(METODOS_PREPROCESADO),
            command=self._cambiar_metodo,
        )
        self._metodo_combo.set("Eliminar filas")
        self._metodo_combo.pack(fill="x", padx=20)

        ctk.CTkLabel(
            panel, text="Ventana previa (horas o días)", anchor="w"
        ).pack(fill="x", padx=20, pady=(12, 4))
        self._parametro_ventana = ctk.CTkEntry(panel, placeholder_text="7 días")
        self._parametro_ventana.insert(0, "7 días")
        self._parametro_ventana.configure(state="disabled")
        self._parametro_ventana.pack(fill="x", padx=20)

        ctk.CTkLabel(panel, text="Valor constante", anchor="w").pack(
            fill="x", padx=20, pady=(12, 4)
        )
        self._parametro_constante = ctk.CTkEntry(panel, placeholder_text="0")
        self._parametro_constante.insert(0, "0")
        self._parametro_constante.configure(state="disabled")
        self._parametro_constante.pack(fill="x", padx=20)

        ctk.CTkFrame(panel, height=1, fg_color="#374151").pack(
            fill="x", padx=20, pady=(18, 0)
        )

        ctk.CTkLabel(panel, text="Ventanas de evaluación", anchor="w").pack(
            fill="x", padx=20, pady=(16, 4)
        )
        ctk.CTkLabel(panel, text="Duración del entrenamiento", anchor="w").pack(
            fill="x", padx=20
        )
        self._entrenamiento = ctk.CTkEntry(panel)
        self._entrenamiento.insert(0, "12 meses")
        self._entrenamiento.pack(fill="x", padx=20, pady=(4, 10))

        ctk.CTkLabel(panel, text="Duración del test", anchor="w").pack(
            fill="x", padx=20
        )
        self._test = ctk.CTkEntry(panel)
        self._test.insert(0, "1 mes")
        self._test.pack(fill="x", padx=20, pady=(4, 16))

        self._boton = ctk.CTkButton(
            panel,
            text="Ejecutar previsión",
            height=42,
            fg_color="#2563eb",
            hover_color="#1d4ed8",
            command=self._ejecutar,
        )
        self._boton.pack(fill="x", padx=20)

        self._estado = ctk.CTkLabel(
            panel,
            text="Selecciona un CSV y pulsa ejecutar.",
            justify="left",
            wraplength=290,
            text_color="#9ca3af",
        )
        self._estado.pack(fill="x", padx=20, pady=(12, 20))

    def _construir_area_resultados(self) -> None:
        area = ctk.CTkFrame(self, corner_radius=0, fg_color="#0f172a")
        area.grid(row=0, column=1, sticky="nsew")
        area.grid_columnconfigure(0, weight=1)
        area.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(
            area,
            text="Resultados",
            font=ctk.CTkFont(size=20, weight="bold"),
        ).grid(row=0, column=0, sticky="w", padx=24, pady=(24, 8))

        self._metricas = ctk.CTkTextbox(
            area,
            height=150,
            font=("Consolas", 12),
            fg_color="#111827",
            text_color=TEXTO_GRAFICA,
        )
        self._metricas.grid(row=1, column=0, sticky="ew", padx=24)
        self._metricas.insert(
            "1.0", "Ejecuta una previsión para ver las métricas."
        )
        self._metricas.configure(state="disabled")

        self._marco_grafica = ctk.CTkFrame(
            area, fg_color=FONDO_GRAFICA, corner_radius=12
        )
        self._marco_grafica.grid(
            row=2, column=0, sticky="nsew", padx=24, pady=(16, 24)
        )
        self._figura = Figure(figsize=(7.6, 4.4), dpi=100)
        self._ejes = self._figura.add_subplot(111)
        self._lienzo = FigureCanvasTkAgg(
            self._figura, master=self._marco_grafica
        )
        self._lienzo.get_tk_widget().pack(
            fill="both", expand=True, padx=10, pady=10
        )
        self._dibujar_estado_inicial()

    def _cambiar_metodo(self, valor: str) -> None:
        metodo = METODOS_PREPROCESADO[valor]
        ventana = "normal" if metodo in ("media", "mediana") else "disabled"
        constante = "normal" if metodo == "constante" else "disabled"
        self._parametro_ventana.configure(state=ventana)
        self._parametro_constante.configure(state=constante)

    def _examinar(self) -> None:
        seleccion = filedialog.askopenfilename(
            parent=self,
            title="Selecciona un CSV de demanda",
            filetypes=[("Archivos CSV", "*.csv")],
        )
        if not seleccion:
            return
        self._ruta.set(seleccion)
        self._cargar(seleccion)

    def _cargar(self, ruta: str | Path) -> bool:
        """Carga el CSV en el controlador y actualiza el resumen."""
        try:
            controlador = ControladorPrevision()
            resumen = controlador.cargar(ruta)
        except (OSError, ValueError, OverflowError) as error:
            self._resumen_label.configure(
                text=f"No se pudo leer el CSV: {error}", text_color="#f87171"
            )
            return False
        self._controlador = controlador
        self._ruta_cargada = Path(ruta)
        self._resumen = resumen
        self._mostrar_resumen(resumen)
        return True

    def _precargar_demo(self) -> None:
        """Carga el CSV de demostración al abrir la ventana, si está disponible."""
        ruta = ruta_demo()
        if ruta is None:
            return
        self._ruta.set(str(ruta))
        if self._cargar(ruta):
            self._estado.configure(
                text="Demostración cargada: pulsa ejecutar para ver las métricas.",
                text_color="#9ca3af",
            )
        else:
            self._ruta.set("")

    def _mostrar_resumen(self, resumen: ResumenCsv) -> None:
        self._resumen_label.configure(
            text=(
                f"{resumen.filas} filas · {resumen.nulos} nulos\n"
                f"{resumen.inicio:%d/%m/%Y} – {resumen.fin:%d/%m/%Y}"
            ),
            text_color="#9ca3af",
        )

    def _leer_preprocesado(
        self,
    ) -> tuple[str, pd.Timedelta | None, float | None]:
        metodo = METODOS_PREPROCESADO[self._metodo_combo.get()]
        ventana = None
        constante = None
        if metodo in ("media", "mediana"):
            ventana = interpretar_ventana(self._parametro_ventana.get())
        elif metodo == "constante":
            texto = self._parametro_constante.get().strip().replace(",", ".")
            try:
                constante = float(texto)
            except ValueError as error:
                raise ValueError(
                    "Introduce un valor numérico para la constante."
                ) from error
        return metodo, ventana, constante

    def _ejecutar(self) -> None:
        ruta = self._ruta.get().strip()
        if not ruta:
            messagebox.showwarning(
                "Falta el CSV", "Selecciona un archivo CSV.", parent=self
            )
            return
        try:
            metodo, ventana, constante = self._leer_preprocesado()
            entrenamiento = interpretar_duracion(self._entrenamiento.get())
            test = interpretar_duracion(self._test.get())
        except (KeyError, ValueError) as error:
            messagebox.showerror("Datos incompletos", str(error), parent=self)
            return

        self._boton.configure(state="disabled", text="Calculando…")
        self._estado.configure(
            text="Entrenando modelos y calculando métricas…",
            text_color="#fbbf24",
        )
        self.update_idletasks()

        try:
            controlador = self._controlador
            if controlador is None or self._ruta_cargada != Path(ruta):
                controlador = ControladorPrevision()
                self._resumen = controlador.cargar(ruta)
                self._controlador = controlador
                self._ruta_cargada = Path(ruta)
            filas = controlador.preprocesar(
                metodo, ventana=ventana, constante=constante
            )
            resultado = controlador.ejecutar(entrenamiento, test)
        except (
            OSError,
            ValueError,
            OverflowError,
            RuntimeError,
            KeyError,
            TypeError,
        ) as error:
            self._boton.configure(state="normal", text="Ejecutar previsión")
            self._estado.configure(
                text=f"Error: {error}", text_color="#f87171"
            )
            messagebox.showerror(
                "No se pudo ejecutar la previsión", str(error), parent=self
            )
            return

        self._boton.configure(state="normal", text="Ejecutar previsión")
        self._mostrar_metricas(resultado)
        self._dibujar(resultado)
        self._estado.configure(
            text=(
                f"Previsión completada: {filas} filas limpias y "
                f"{len(resultado.test)} de test."
            ),
            text_color="#34d399",
        )

    def _mostrar_metricas(self, resultado: ResultadoPrevision) -> None:
        self._metricas.configure(state="normal")
        self._metricas.delete("1.0", "end")
        self._metricas.insert("1.0", formatear_metricas(resultado))
        self._metricas.configure(state="disabled")

    def _estilo_ejes(self) -> None:
        self._figura.patch.set_facecolor(FONDO_GRAFICA)
        self._ejes.set_facecolor(FONDO_GRAFICA)
        self._ejes.tick_params(colors="#9ca3af")
        for lado in self._ejes.spines.values():
            lado.set_color("#374151")
        self._ejes.grid(color="#374151", linewidth=0.6, alpha=0.5)

    def _dibujar_estado_inicial(self) -> None:
        self._ejes.clear()
        self._estilo_ejes()
        self._ejes.text(
            0.5,
            0.5,
            "Sin resultados todavía",
            transform=self._ejes.transAxes,
            ha="center",
            va="center",
            color="#9ca3af",
            fontsize=12,
        )
        self._ejes.set_xticks([])
        self._ejes.set_yticks([])
        self._lienzo.draw()

    def _dibujar(self, resultado: ResultadoPrevision) -> None:
        self._ejes.clear()
        self._estilo_ejes()
        self._ejes.plot(
            resultado.observadas.index,
            resultado.observadas.to_numpy(),
            label="Demanda real",
            color="#f9fafb",
            linewidth=2.2,
        )
        for (nombre, serie), color in zip(
            resultado.predicciones.items(), COLORES_MODELOS, strict=True
        ):
            self._ejes.plot(
                serie.index,
                serie.to_numpy(),
                label=nombre,
                color=color,
                linewidth=1.6,
            )
        self._ejes.set_title(
            "Demanda real y predicciones en la ventana de test",
            color=TEXTO_GRAFICA,
            fontsize=12,
        )
        self._ejes.set_xlabel("Fecha", color=TEXTO_GRAFICA)
        self._ejes.set_ylabel("Demanda", color=TEXTO_GRAFICA)
        self._ejes.legend(
            facecolor="#111827", edgecolor="#374151", labelcolor=TEXTO_GRAFICA
        )
        self._ejes.margins(x=0.01)
        self._figura.autofmt_xdate()
        self._figura.tight_layout()
        self._lienzo.draw()


def ejecutar_interfaz() -> None:
    """Abre la ventana de escritorio de previsión."""
    ctk.set_appearance_mode("dark")
    VentanaPrevision().mainloop()
