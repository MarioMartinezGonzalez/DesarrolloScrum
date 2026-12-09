"""Controlador de predicción que desacopla la interfaz web de datos y modelos."""

from collections.abc import Sequence
from io import StringIO
from math import isfinite
from pathlib import Path
from typing import TextIO

import pandas as pd
from sklearn.linear_model import Ridge

from data.carga_csv import leer_demanda_csv
from data.preprocesado import preprocesar_demanda
from data.serie_temporal import preparar_serie_temporal
from gui.views.grafica_comparativa import construir_grafica_comparativa
from models.modelo_demanda import ModeloDemanda
from models.prevision import RETARDOS, pronosticar
from utils.metricas import calcular_metricas


class ControladorPrediccion:
    """Orquesta la carga, preprocesado, entrenamiento y formateo para la UI."""

    def __init__(self) -> None:
        self._datos_crudos: pd.DataFrame | None = None
        self._datos_preprocesados: pd.DataFrame | None = None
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
                        "exito": False,
                        "ok": False,
                        "mensaje": f"No existe el fichero: {ruta}",
                    }
                datos = leer_demanda_csv(ruta)
            else:
                datos = leer_demanda_csv(fuente_csv)
            if demanda_maxima is not None:
                if not isfinite(demanda_maxima) or demanda_maxima < 0:
                    raise ValueError("La demanda máxima debe ser finita y no negativa.")
                datos["demanda"] = datos["demanda"].where(
                    datos["demanda"].le(demanda_maxima)
                )
            if datos.empty:
                raise ValueError("El CSV no contiene observaciones de demanda.")
        except (OSError, ValueError) as error:
            return {
                "exito": False,
                "ok": False,
                "mensaje": str(error),
            }

        self._datos_crudos = datos
        self._datos_preprocesados = None
        self._entrenamiento = None
        self._validacion = None
        self._modelos = {}

        return {
            "exito": True,
            "ok": True,
            "mensaje": "Datos cargados correctamente.",
            "num_filas": len(datos),
            "columnas": list(datos.columns),
        }

    def preprocesar(
        self,
        *,
        metodo: str = "eliminar",
        ventana: pd.Timedelta | None = None,
        constante: float | None = None,
    ) -> dict[str, object]:
        """Resuelve valores nulos sobre los datos cargados."""
        if self._datos_crudos is None or self._datos_crudos.empty:
            return {
                "exito": False,
                "ok": False,
                "mensaje": "No hay datos cargados para preprocesar.",
            }

        try:
            datos_limpios = preprocesar_demanda(
                self._datos_crudos,
                metodo=metodo,
                ventana=ventana,
                constante=constante,
            )
        except ValueError as error:
            return {
                "exito": False,
                "ok": False,
                "mensaje": str(error),
            }

        self._datos_preprocesados = datos_limpios
        return {
            "exito": True,
            "ok": True,
            "mensaje": "Preprocesado completado correctamente.",
            "num_filas": len(datos_limpios),
        }

    def entrenar_y_evaluar(
        self,
        *,
        metodo_nulos: str = "eliminar",
        ventana: pd.Timedelta | None = None,
        constante: float | None = None,
        retardos: Sequence[int] = RETARDOS,
        proporcion_validacion: float = 0.2,
        nombre_modelo: str | None = None,
    ) -> dict[str, object]:
        """Entrena uno o varios modelos, calcula métricas y genera comparativas."""
        if self._datos_crudos is None or self._datos_crudos.empty:
            return {
                "exito": False,
                "ok": False,
                "mensaje": "No hay datos cargados. Carga un CSV antes de entrenar.",
            }

        if self._datos_preprocesados is None:
            res_prep = self.preprocesar(
                metodo=metodo_nulos,
                ventana=ventana,
                constante=constante,
            )
            if not res_prep.get("exito"):
                return res_prep

        assert self._datos_preprocesados is not None

        try:
            entrenamiento, validacion = preparar_serie_temporal(
                self._datos_preprocesados,
                retardos=retardos,
                proporcion_validacion=proporcion_validacion,
            )
            modelos_disponibles: dict[str, ModeloDemanda] = {
                "Bosque aleatorio": ModeloDemanda(),
                "Regresión Ridge": ModeloDemanda(regresor=Ridge()),
            }
            if nombre_modelo is not None:
                if nombre_modelo not in modelos_disponibles:
                    return {
                        "exito": False,
                        "ok": False,
                        "mensaje": f"Modelo no soportado: {nombre_modelo}",
                    }
                modelos_objetivo = {nombre_modelo: modelos_disponibles[nombre_modelo]}
            else:
                modelos_objetivo = modelos_disponibles

            for modelo in modelos_objetivo.values():
                modelo.entrenar(entrenamiento)
        except ValueError as error:
            return {
                "exito": False,
                "ok": False,
                "mensaje": str(error),
            }

        fechas_val = [fecha.isoformat() for fecha in validacion["fecha"]]
        demanda_real = [float(v) for v in validacion["demanda"]]

        observadas = self._datos_crudos.set_index("fecha")["demanda"].reindex(
            validacion["fecha"]
        )
        evaluables = observadas.notna().to_numpy()
        metricas_por_modelo: dict[str, dict[str, float | None]] = {}
        predicciones_por_modelo: dict[str, list[float]] = {}

        try:
            for nombre, modelo in modelos_objetivo.items():
                predicciones = pronosticar(
                    modelo, entrenamiento["demanda"], pasos=len(validacion)
                )
                predicciones_por_modelo[nombre] = predicciones
                metricas = calcular_metricas(
                    observadas.to_numpy()[evaluables],
                    pd.Series(predicciones).to_numpy()[evaluables],
                )
                metricas_por_modelo[nombre] = {
                    clave: valor if isfinite(valor) else None
                    for clave, valor in metricas.items()
                }

            grafica_comparativa = construir_grafica_comparativa(
                historico=entrenamiento[["fecha", "demanda"]],
                validacion=validacion[["fecha", "demanda"]],
                predicciones_modelos=predicciones_por_modelo,
            )
        except ValueError as error:
            return {"exito": False, "ok": False, "mensaje": str(error)}

        self._entrenamiento = entrenamiento
        self._validacion = validacion
        self._modelos = modelos_objetivo
        modelo_principal = nombre_modelo or next(iter(modelos_objetivo))
        serie_comparativa = {
            "fechas": fechas_val,
            "real": demanda_real,
            "predicha": predicciones_por_modelo[modelo_principal],
        }

        metricas_salida: dict[str, object] = (
            dict(metricas_por_modelo[modelo_principal])
            if nombre_modelo is not None
            else dict(metricas_por_modelo)
        )

        return {
            "exito": True,
            "ok": True,
            "mensaje": "Entrenamiento y evaluación completados.",
            "modelo": modelo_principal,
            "total_entrenamiento": len(entrenamiento),
            "total_validacion": len(validacion),
            "metricas": metricas_salida,
            "serie_comparativa": serie_comparativa,
            "predicciones": predicciones_por_modelo,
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
                "exito": False,
                "ok": False,
                "mensaje": "No hay ningún modelo entrenado para generar pronósticos.",
            }

        if pasos < 1:
            return {
                "exito": False,
                "ok": False,
                "mensaje": "El número de pasos debe ser al menos 1.",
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
            "exito": True,
            "ok": True,
            "mensaje": "Pronóstico generado correctamente.",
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
        """Atajo de alto nivel que carga, preprocesa, entrena y devuelve comparativa."""
        fuente: str | Path | TextIO = fuente_csv
        if isinstance(fuente_csv, str):
            es_contenido_inline = (
                "\n" in fuente_csv or "\r" in fuente_csv or len(fuente_csv) > 255
            )
            if es_contenido_inline or not Path(fuente_csv).exists():
                fuente = StringIO(fuente_csv)

        res_carga = self.cargar_datos(fuente)
        if not res_carga.get("exito"):
            return res_carga

        return self.entrenar_y_evaluar(
            metodo_nulos=metodo_nulos,
            ventana=ventana,
            constante=constante,
            retardos=retardos,
            proporcion_validacion=proporcion_validacion,
        )
