"""Controlador de predicción que desacopla la interfaz web de datos y modelos."""

from collections.abc import Sequence
from io import StringIO
from math import ceil, isfinite
from pathlib import Path
from typing import TextIO

import pandas as pd
from sklearn.metrics import (
    mean_absolute_error,
    mean_absolute_percentage_error,
    root_mean_squared_error,
)

from data.carga_csv import leer_demanda_csv
from data.preprocesado import preprocesar_demanda
from data.serie_temporal import preparar_serie_temporal
from gui.views.grafica_comparativa import construir_grafica_comparativa
from models.modelo_demanda import ModeloDemanda
from models.prevision import (
    RETARDOS,
    crear_modelos_demanda,
    entrenar_modelos,
    pronosticar,
)
from models.prevision_estacional import (
    SEMANA,
    perfil_semanal,
    pronosticar_con_perfil,
    pronosticar_estacional,
)
from utils.metricas import calcular_metricas


def metricas_ventana(
    reales: pd.Series, previstas: pd.Series
) -> dict[str, float | None]:
    """Compara observaciones disponibles y calcula el MAPE sobre valores no nulos."""
    observadas = reales.notna() & previstas.notna()
    no_cero = observadas & reales.ne(0)
    return {
        "MAE": float(mean_absolute_error(reales[observadas], previstas[observadas])),
        "RMSE": float(
            root_mean_squared_error(reales[observadas], previstas[observadas])
        ),
        "MAPE": (
            float(
                mean_absolute_percentage_error(reales[no_cero], previstas[no_cero])
                * 100
            )
            if no_cero.any()
            else None
        ),
    }


def comparar_demanda(
    fuente_csv: TextIO,
    *,
    nombre_modelo: str,
    metodo_nulos: str,
    proporcion_validacion: float,
    horizonte: pd.Timedelta | None = None,
    modelo_activo: ModeloDemanda | None = None,
) -> dict[str, object]:
    """Compara la demanda real y programada con el pronóstico en la ventana final."""
    datos = leer_demanda_csv(fuente_csv, incluir_programada=True)
    if datos["fecha"].isna().any() or datos["fecha"].duplicated().any():
        raise ValueError("Corrige las fechas inválidas o duplicadas del CSV.")
    if datos.empty:
        raise ValueError("El CSV no contiene observaciones de demanda.")

    datos = datos.sort_values("fecha", ignore_index=True)
    if horizonte is None:
        if not 0 < proporcion_validacion < 1:
            raise ValueError("Proporción de validación inválida.")
        corte = len(datos) - ceil(len(datos) * proporcion_validacion)
    else:
        if not pd.Timedelta(0) < horizonte <= SEMANA:
            raise ValueError("Elige un horizonte entre una hora y siete días.")
        limite = datos["fecha"].iat[-1] - horizonte
        corte = int(datos["fecha"].searchsorted(limite, side="right"))
    if corte == 0:
        raise ValueError("El CSV no tiene historial anterior al horizonte solicitado.")
    validacion = datos.iloc[corte:].set_index("fecha")
    if not validacion["demanda"].notna().any():
        raise ValueError("La ventana seleccionada no contiene demanda real válida.")
    if not validacion["programada"].notna().any():
        raise ValueError(
            "La ventana seleccionada no contiene demanda programada válida."
        )

    entrenamiento = preprocesar_demanda(
        datos.iloc[:corte][["fecha", "demanda"]], metodo_nulos, constante=0.0
    )
    historial = entrenamiento.set_index("fecha")["demanda"]
    referencia = perfil_semanal(historial, validacion.index)
    prevista = (
        pronosticar_estacional(
            historial, validacion.index, horizonte, nombre_modelo=nombre_modelo
        )
        if horizonte is not None and modelo_activo is None
        else None
    )
    con_perfil = False
    if modelo_activo is not None:
        prevista, con_perfil = pronosticar_con_perfil(
            modelo_activo, historial, validacion.index
        )
    elif prevista is None:
        modelos, _ = entrenar_modelos(entrenamiento, nombre_modelo=nombre_modelo)
        prevista = pd.Series(
            pronosticar(modelos[nombre_modelo], historial, pasos=len(validacion)),
            index=validacion.index,
        )
    series = {
        "fechas": validacion.index.map(pd.Timestamp.isoformat).tolist(),
        "real": [v if isfinite(v) else None for v in validacion["demanda"]],
        "programada": [v if isfinite(v) else None for v in validacion["programada"]],
        "prevista": prevista.tolist(),
    }
    resultado = {
        "exito": True,
        "modelo": nombre_modelo,
        "total_entrenamiento": len(entrenamiento),
        "total_validacion": len(validacion),
        "metricas": metricas_ventana(validacion["demanda"], prevista),
        "series_demanda": series,
    }
    resultado["perfil_ajustado"] = con_perfil
    if referencia.notna().all():
        series["referencia_semanal"] = referencia.tolist()
        resultado["metricas_referencia"] = metricas_ventana(
            validacion["demanda"], referencia
        )
    return resultado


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
            modelos_objetivo = crear_modelos_demanda(nombre_modelo)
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
