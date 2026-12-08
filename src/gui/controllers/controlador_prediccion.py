"""Controlador de predicción que desacopla la interfaz web de datos y modelos."""

from collections.abc import Sequence
from io import StringIO
from pathlib import Path
from typing import TextIO

import pandas as pd

from data.carga_csv import cargar_csv
from data.preprocesado import preprocesar_demanda
from data.serie_temporal import preparar_serie_temporal
from gui.views.grafica_comparativa import construir_grafica_comparativa
from models.modelo_demanda import ModeloDemanda
from models.prevision import RETARDOS, entrenar_modelos, pronosticar


class ControladorPrediccion:
    """Orquesta la carga, preprocesado, entrenamiento y formateo para la UI."""

    def __init__(self) -> None:
        self._datos_crudos: pd.DataFrame | None = None
        self._entrenamiento: pd.DataFrame | None = None
        self._validacion: pd.DataFrame | None = None
        self._modelos: dict[str, ModeloDemanda] = {}

    def cargar_datos(
        self,
        fuente_csv: str | Path | TextIO,
        *,
        demanda_maxima: float | None = None,
    ) -> dict[str, object]:
        """Carga un CSV desde ruta o flujo y almacena la serie en el estado."""
        try:
            if isinstance(fuente_csv, (str, Path)):
                ruta = Path(fuente_csv)
                if not ruta.exists():
                    return {
                        "ok": False,
                        "estado": "error",
                        "error": f"No existe el fichero: {ruta}",
                    }
                datos = cargar_csv(ruta, demanda_maxima=demanda_maxima)
            else:
                datos = cargar_csv(fuente_csv, demanda_maxima=demanda_maxima)
        except (OSError, ValueError) as error:
            return {
                "ok": False,
                "estado": "error",
                "error": str(error),
            }

        self._datos_crudos = datos
        self._entrenamiento = None
        self._validacion = None
        self._modelos = {}

        return {
            "ok": True,
            "estado": "ok",
            "filas": len(datos),
            "columnas": list(datos.columns),
        }

    def entrenar_y_evaluar(
        self,
        *,
        metodo_nulos: str = "eliminar",
        ventana: pd.Timedelta | None = None,
        constante: float | None = None,
        retardos: Sequence[int] = RETARDOS,
        proporcion_validacion: float = 0.2,
    ) -> dict[str, object]:
        """Preprocesa los datos cargados, entrena los modelos y genera comparativa."""
        if self._datos_crudos is None or self._datos_crudos.empty:
            return {
                "ok": False,
                "estado": "error",
                "error": "No hay datos cargados. Carga un CSV antes de entrenar.",
            }

        try:
            datos_limpios = preprocesar_demanda(
                self._datos_crudos,
                metodo=metodo_nulos,
                ventana=ventana,
                constante=constante,
            )
            entrenamiento, validacion = preparar_serie_temporal(
                datos_limpios,
                retardos=retardos,
                proporcion_validacion=proporcion_validacion,
            )
            modelos, _ = entrenar_modelos(entrenamiento)
        except ValueError as error:
            return {
                "ok": False,
                "estado": "error",
                "error": str(error),
            }

        self._entrenamiento = entrenamiento
        self._validacion = validacion
        self._modelos = modelos

        metricas: dict[str, dict[str, float]] = {}
        predicciones: dict[str, list[float]] = {}
        series_modelos: dict[str, dict[str, list[object]]] = {}

        fechas_val = [fecha.isoformat() for fecha in validacion["fecha"]]
        demanda_real = [float(v) for v in validacion["demanda"]]

        for nombre_modelo, modelo in modelos.items():
            metricas[nombre_modelo] = modelo.evaluar(validacion)
            y_pred = pronosticar(
                modelo,
                entrenamiento["demanda"],
                pasos=len(validacion),
            )
            predicciones[nombre_modelo] = y_pred
            series_modelos[nombre_modelo] = {
                "fechas": fechas_val,
                "real": demanda_real,
                "prediccion": y_pred,
            }

        grafica_comparativa = construir_grafica_comparativa(
            historico=entrenamiento[["fecha", "demanda"]],
            validacion=validacion[["fecha", "demanda"]],
            predicciones_modelos=predicciones,
        )

        return {
            "ok": True,
            "estado": "ok",
            "metricas": metricas,
            "series": series_modelos,
            "predicciones": predicciones,
            "grafica_comparativa": grafica_comparativa,
        }

    def generar_pronostico(
        self,
        pasos: int = 3,
        *,
        nombre_modelo: str | None = None,
    ) -> dict[str, object]:
        """Genera un pronóstico futuro de N pasos con los modelos ya entrenados."""
        if not self._modelos or self._entrenamiento is None:
            return {
                "ok": False,
                "estado": "error",
                "error": "No hay ningún modelo entrenado para generar pronósticos.",
            }

        if pasos < 1:
            return {
                "ok": False,
                "estado": "error",
                "error": "El número de pasos debe ser al menos 1.",
            }

        modelos_objetivo = (
            {nombre_modelo: self._modelos[nombre_modelo]}
            if nombre_modelo and nombre_modelo in self._modelos
            else self._modelos
        )

        serie_base = (
            pd.concat(
                [self._entrenamiento["demanda"], self._validacion["demanda"]],
                ignore_index=True,
            )
            if self._validacion is not None and not self._validacion.empty
            else self._entrenamiento["demanda"]
        )

        pronosticos: dict[str, list[float]] = {}
        for nombre, modelo in modelos_objetivo.items():
            pronosticos[nombre] = pronosticar(modelo, serie_base, pasos=pasos)

        return {
            "ok": True,
            "estado": "ok",
            "pasos": pasos,
            "pronosticos": pronosticos,
        }

    def ejecutar_prediccion(
        self,
        fuente_csv: str | Path | TextIO,
        *,
        metodo_nulos: str = "eliminar",
        ventana: pd.Timedelta | None = None,
        constante: float | None = None,
        retardos: Sequence[int] = RETARDOS,
        proporcion_validacion: float = 0.2,
    ) -> dict[str, object]:
        """Atajo de alto nivel que carga, entrena, evalúa y devuelve la comparativa."""
        fuente: str | Path | TextIO = fuente_csv
        if isinstance(fuente_csv, str) and not Path(fuente_csv).exists():
            fuente = StringIO(fuente_csv)

        res_carga = self.cargar_datos(fuente)
        if not res_carga.get("ok"):
            return res_carga

        return self.entrenar_y_evaluar(
            metodo_nulos=metodo_nulos,
            ventana=ventana,
            constante=constante,
            retardos=retardos,
            proporcion_validacion=proporcion_validacion,
        )
