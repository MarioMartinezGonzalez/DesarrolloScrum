"""Controlador de predicción que desacopla la interfaz web de datos y modelos."""

from collections.abc import Sequence
from io import StringIO
from pathlib import Path
from typing import TextIO

import pandas as pd

from data.carga_csv import cargar_csv
from data.preprocesado import preprocesar_demanda
from data.serie_temporal import preparar_serie_temporal
from gui.views.componente_metricas import construir_resumen_metricas
from gui.views.grafica_comparativa import construir_grafica_comparativa
from models.prevision import entrenar_modelos, pronosticar


class ControladorPrediccion:
    """Orquesta la carga, preprocesado, entrenamiento y formateo para la UI."""

    def ejecutar_prediccion(
        self,
        fuente_csv: str | Path | TextIO,
        *,
        metodo_nulos: str = "eliminar",
        ventana: pd.Timedelta | None = None,
        constante: float | None = None,
        retardos: Sequence[int] = (1, 2, 3),
        proporcion_validacion: float = 0.2,
    ) -> dict[str, object]:
        """Ejecuta el flujo completo de predicción y devuelve datos listos para la vista."""
        datos_brutos = self._cargar_fuente(fuente_csv)
        datos_limpios = preprocesar_demanda(
            datos_brutos,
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

        predicciones_modelos: dict[str, list[float]] = {}
        metricas_modelos: dict[str, dict[str, float]] = {}

        for nombre_modelo, modelo in modelos.items():
            y_pred = pronosticar(
                modelo,
                entrenamiento["demanda"],
                pasos=len(validacion),
            )
            predicciones_modelos[nombre_modelo] = y_pred
            metricas_modelos[nombre_modelo] = modelo.evaluar(validacion)

        resumen_metricas = construir_resumen_metricas(metricas_modelos)
        grafica_comparativa = construir_grafica_comparativa(
            historico=entrenamiento[["fecha", "demanda"]],
            validacion=validacion[["fecha", "demanda"]],
            predicciones_modelos=predicciones_modelos,
        )

        return {
            "estado": "ok",
            "total_entrenamiento": len(entrenamiento),
            "total_validacion": len(validacion),
            "metricas": resumen_metricas,
            "grafica_comparativa": grafica_comparativa,
        }

    @staticmethod
    def _cargar_fuente(fuente_csv: str | Path | TextIO) -> pd.DataFrame:
        """Admite una ruta de fichero, un flujo abierto o el contenido CSV en texto."""
        if isinstance(fuente_csv, str):
            ruta = Path(fuente_csv)
            if ruta.exists():
                return cargar_csv(ruta)
            return cargar_csv(StringIO(fuente_csv))
        return cargar_csv(fuente_csv)
