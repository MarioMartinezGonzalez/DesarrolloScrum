from collections.abc import Sequence
from os import PathLike
from typing import Any

import pandas as pd

from data.cargacsv import cargar_csv
from data.preprocesado import preprocesar_demanda
from data.serie_temporal import preparar_serie_temporal
from models.modelo_demanda import ModeloDemanda
from models.prevision import RETARDOS, entrenar_modelos, pronosticar


class ControladorPrediccion:
    """Orquesta el flujo entre la vista (UI) y las capas de datos y modelos sin acoplarlas."""

    def __init__(self) -> None:
        self._datos_crudos: pd.DataFrame | None = None
        self._datos_limpios: pd.DataFrame | None = None
        self._entrenamiento: pd.DataFrame | None = None
        self._validacion: pd.DataFrame | None = None
        self._modelos: dict[str, ModeloDemanda] = {}
        self._modelo_activo: str | None = None

    def cargar_datos(
        self,
        ruta: str | PathLike[str],
        *,
        demanda_maxima: float | None = None,
    ) -> dict[str, Any]:
        """Carga el CSV y devuelve metadatos formateados para la interfaz."""
        try:
            self._datos_crudos = cargar_csv(ruta, demanda_maxima=demanda_maxima)
            self._datos_limpios = None
            self._modelos.clear()
            self._modelo_activo = None

            return {
                "exito": True,
                "mensaje": f"CSV cargado correctamente ({len(self._datos_crudos)} registros).",
                "num_filas": int(len(self._datos_crudos)),
                "fecha_inicio": self._datos_crudos["fecha"].min().strftime("%Y-%m-%d %H:%M"),
                "fecha_fin": self._datos_crudos["fecha"].max().strftime("%Y-%m-%d %H:%M"),
            }
        except (ValueError, OSError) as error:
            return {"exito": False, "mensaje": str(error)}

    def preprocesar(
        self,
        metodo: str,
        *,
        horas_ventana: int | None = None,
        constante: float | None = None,
    ) -> dict[str, Any]:
        """Ejecuta el tratamiento de nulos sobre los datos cargados."""
        if self._datos_crudos is None:
            return {"exito": False, "mensaje": "Primero debes cargar un archivo CSV."}

        try:
            ventana = (
                pd.Timedelta(hours=horas_ventana)
                if horas_ventana is not None
                else None
            )
            self._datos_limpios = preprocesar_demanda(
                self._datos_crudos,
                metodo=metodo,
                ventana=ventana,
                constante=constante,
            )
            return {
                "exito": True,
                "mensaje": f"Preprocesado aplicado ({metodo}). Filas resultantes: {len(self._datos_limpios)}.",
                "num_filas": int(len(self._datos_limpios)),
            }
        except ValueError as error:
            return {"exito": False, "mensaje": str(error)}

    def entrenar_y_evaluar(
        self,
        *,
        retardos: Sequence[int] = RETARDOS,
        proporcion_validacion: float = 0.2,
        nombre_modelo: str = "Bosque aleatorio",
    ) -> dict[str, Any]:
        """Divide la serie, entrena los modelos, evalúa métricas y formatea series para graficar."""
        serie_base = (
            self._datos_limpios
            if self._datos_limpios is not None
            else self._datos_crudos
        )
        if serie_base is None:
            return {"exito": False, "mensaje": "No hay datos cargados para entrenar."}

        try:
            entrenamiento, validacion = preparar_serie_temporal(
                serie_base,
                retardos=retardos,
                proporcion_validacion=proporcion_validacion,
            )
            self._entrenamiento = entrenamiento
            self._validacion = validacion

            # Entrena el diccionario de modelos ('Bosque aleatorio', 'Regresión Ridge')
            self._modelos, _ = entrenar_modelos(entrenamiento[["fecha", "demanda"]])

            if nombre_modelo not in self._modelos:
                return {
                    "exito": False,
                    "mensaje": f"Modelo '{nombre_modelo}' no disponible. Opciones: {list(self._modelos.keys())}",
                }

            self._modelo_activo = nombre_modelo
            modelo = self._modelos[nombre_modelo]

            # Evaluación y obtención de predicciones en validación
            metricas_crudas = modelo.evaluar(validacion)
            predicciones_serie = modelo.predecir(validacion)

            # Formateo desacoplado de pandas (tipos nativos de Python para la UI)
            metricas_formateadas = {
                clave: round(float(valor), 4)
                for clave, valor in metricas_crudas.items()
            }
            fechas_str = validacion["fecha"].dt.strftime("%Y-%m-%d %H:%M").tolist()
            demanda_real = [float(x) for x in validacion["demanda"].tolist()]
            demanda_predicha = [float(x) for x in predicciones_serie.tolist()]

            return {
                "exito": True,
                "mensaje": f"Modelo '{nombre_modelo}' entrenado y evaluado correctamente.",
                "modelo": nombre_modelo,
                "modelos_disponibles": list(self._modelos.keys()),
                "metricas": metricas_formateadas,
                "serie_comparativa": {
                    "fechas": fechas_str,
                    "real": demanda_real,
                    "predicha": demanda_predicha,
                },
            }
        except (ValueError, RuntimeError) as error:
            return {"exito": False, "mensaje": str(error)}

    def generar_pronostico(self, pasos: int) -> dict[str, Any]:
        """Genera un pronóstico multipaso fuera de muestra usando el modelo activo."""
        if not self._modelo_activo or self._modelo_activo not in self._modelos:
            return {"exito": False, "mensaje": "Debes entrenar y evaluar un modelo primero."}
        if self._entrenamiento is None or self._validacion is None:
            return {"exito": False, "mensaje": "No existen particiones temporales activas."}
        if pasos < 1:
            return {"exito": False, "mensaje": "El número de pasos debe ser al menos 1."}

        try:
            modelo = self._modelos[self._modelo_activo]
            historial_completo = pd.concat(
                [self._entrenamiento["demanda"], self._validacion["demanda"]],
                ignore_index=True,
            )
            valores_futuros = pronosticar(modelo, historial_completo, pasos)

            return {
                "exito": True,
                "mensaje": f"Pronóstico generado para {pasos} pasos.",
                "modelo": self._modelo_activo,
                "pronostico": [round(float(v), 2) for v in valores_futuros],
            }
        except (ValueError, RuntimeError) as error:
            return {"exito": False, "mensaje": str(error)}
