"""Entrenamiento y evaluación de un modelo desde el visor."""

from pathlib import Path
from typing import Any, TextIO
from uuid import uuid4

import pandas as pd
from sklearn.model_selection import ParameterGrid

from data.carga_csv import leer_demanda_csv
from data.preprocesado import preprocesar_demanda
from data.serie_temporal import iterar_ventanas_incrementales, preparar_serie_temporal
from gui.controllers.controlador_prediccion import metricas_ventana
from gui.views.ficha_y_grafica_modelo import (
    construir_especificacion_grafica,
    construir_ficha_modelo,
    preparar_datos_grafica,
)
from models.config_optimizacion import obtener_configuracion_optimizacion
from models.modelo_demanda import ModeloDemanda
from models.optimizador_hiperparametros import optimizar_modelo
from models.persistencia import cargar_modelo, guardar_modelo
from models.prevision import RANDOM_FOREST, REGRESION_LINEAL, crear_modelos_demanda

TIPOS_OPTIMIZACION = {
    REGRESION_LINEAL: "regresion_lineal",
    RANDOM_FOREST: "random_forest",
}
PROPORCION_VALIDACION = 0.25


def _optimizar(
    nombre_modelo: str,
    modelo: ModeloDemanda,
    entrenamiento: pd.DataFrame,
    test: pd.DataFrame,
    filas_validacion: int | None = None,
    historial_validacion: dict | None = None,
) -> tuple[ModeloDemanda, dict[str, Any]]:
    """Busca la mejor configuración con un tramo de validación del entrenamiento.

    El test reservado para la evaluación final no participa en la selección: solo
    se usa para medir el modelo ganador, igual que el resto del visor.
    """
    columnas = [f"demanda_lag_{retardo}" for retardo in modelo.retardos]
    corte = filas_validacion or round(len(entrenamiento) * PROPORCION_VALIDACION)
    if not 0 < corte < len(entrenamiento):
        raise ValueError(
            "El CSV no tiene historial suficiente para optimizar los hiperparámetros."
        )

    ajuste, validacion = entrenamiento.iloc[:-corte], entrenamiento.iloc[-corte:]
    resultado = optimizar_modelo(
        TIPOS_OPTIMIZACION[nombre_modelo],
        ajuste[columnas].to_numpy(),
        ajuste["demanda"].to_numpy(),
        validacion[columnas].to_numpy(),
        validacion["demanda"].to_numpy(),
        test[columnas].to_numpy(),
        test["demanda"].to_numpy(),
        historial_validacion=historial_validacion,
    )
    configuracion = obtener_configuracion_optimizacion()
    optimizado = ModeloDemanda(
        regresor=resultado.modelo_entrenado, retardos=modelo.retardos
    )
    optimizado.entrenar(entrenamiento)
    resumen = {
        "metodo": configuracion.metodo_elegido,
        "justificacion": configuracion.justificacion,
        "tipo_modelo": resultado.tipo_modelo,
        "combinaciones": len(
            ParameterGrid(configuracion.espacios_hiperparametros[resultado.tipo_modelo])
        ),
        "mejores_hiperparametros": dict(resultado.mejores_hiperparametros),
        "rmse_validacion": round(resultado.metrica_validacion_rmse, 4),
        "rmse_test": round(resultado.metrica_test_rmse, 4),
        "mae_test": round(resultado.metrica_test_mae, 4),
        "filas_validacion": len(validacion),
    }
    return optimizado, resumen


def ejecutar_entrenamiento_y_evaluacion_gui(
    fuente_csv: TextIO,
    *,
    nombre_modelo: str,
    metodo_nulos: str,
    proporcion_test: float,
    optimizar: bool = False,
    ventanas: dict | None = None,
    entradas: int = 3,
) -> dict:
    """Ajusta con el primer tramo y evalúa a un paso sobre el tramo final."""
    datos = leer_demanda_csv(fuente_csv)
    if datos["fecha"].isna().any():
        raise ValueError("Corrige las fechas inválidas del CSV antes de entrenar.")
    datos = datos.sort_values("fecha", ignore_index=True)
    paso = datos["fecha"].diff().dropna().min()
    limpios = preprocesar_demanda(datos, metodo_nulos, constante=0.0)
    if type(entradas) is not int or entradas not in (1, 2, 3):
        raise ValueError("Selecciona entre uno y tres retardos.")
    retardos = tuple(range(1, entradas + 1))
    entrenamiento, test = preparar_serie_temporal(
        limpios, retardos=retardos, proporcion_validacion=proporcion_test
    )
    modelo = crear_modelos_demanda(nombre_modelo)[nombre_modelo]
    modelo.retardos = retardos
    optimizacion: dict[str, Any] | None = None
    if optimizar:
        if ventanas is None:
            modelo, optimizacion = _optimizar(
                nombre_modelo, modelo, entrenamiento, test
            )
        else:
            if not isinstance(ventanas, dict):
                raise ValueError("Revisa las ventanas de optimización.")
            serie = pd.concat([entrenamiento, test], ignore_index=True)
            bloque = max(1, len(serie) // 5)
            incrementos = iterar_ventanas_incrementales(
                serie,
                tamano_entrenamiento_inicial=ventanas.get(
                    "inicial", len(serie) - 3 * bloque
                ),
                tamano_validacion=ventanas.get("validacion", bloque),
                tamano_test=ventanas.get("test", bloque),
                paso_incremento=ventanas.get("paso"),
            )
            historial_validacion = {}
            resultados = []
            for ventana in incrementos:
                ajuste = ventana["entrenamiento"]
                validacion = ventana["validacion"]
                entrenamiento = pd.concat([ajuste, validacion], ignore_index=True)
                test = ventana["test"]
                modelo, optimizacion = _optimizar(
                    nombre_modelo,
                    modelo,
                    entrenamiento,
                    test,
                    len(validacion),
                    historial_validacion,
                )
                resultados.append(
                    {
                        "entrenamiento": len(ajuste),
                        "validacion": len(validacion),
                        "test": len(test),
                        "rmse": optimizacion["rmse_test"],
                        "rmse_validacion_medio": optimizacion["rmse_validacion"],
                        "parametros": optimizacion["mejores_hiperparametros"],
                    }
                )
            optimizacion["incrementos"] = resultados
            optimizacion["rmse_medio"] = sum(r["rmse"] for r in resultados) / len(
                resultados
            )
        referencia = crear_modelos_demanda(nombre_modelo)[nombre_modelo]
        referencia.retardos = retardos
        referencia.entrenar(entrenamiento)
        rmse_referencia = metricas_ventana(test["demanda"], referencia.predecir(test))[
            "RMSE"
        ]
        optimizacion["rmse_test_sin_optimizar"] = round(float(rmse_referencia), 4)
        optimizacion["mejora_rmse"] = round(
            float(rmse_referencia) - optimizacion["rmse_test"], 4
        )
    else:
        modelo.entrenar(entrenamiento)
    predicciones = modelo.predecir(test)
    metricas = metricas_ventana(test["demanda"], predicciones)
    minutos = paso.total_seconds() / 60
    paso_temporal = (
        f"{minutos:g} min" if minutos >= 1 else f"{paso.total_seconds():g} s"
    )
    ficha = construir_ficha_modelo(
        variable="Demanda real",
        metodo=nombre_modelo,
        hiperparametros=(
            optimizacion["mejores_hiperparametros"]
            if optimizacion is not None
            else modelo.modelo.get_params()
        ),
        metricas={
            clave: valor for clave, valor in metricas.items() if valor is not None
        },
        paso_temporal=paso_temporal,
    )
    grafica = preparar_datos_grafica(
        test["fecha"].map(lambda fecha: fecha.isoformat()).tolist(),
        test["demanda"].to_numpy(),
        predicciones.to_numpy(),
        variable=ficha.variable,
        paso_temporal=paso_temporal,
    )
    salida: dict[str, Any] = {
        "exito": True,
        "mensaje": "Modelo entrenado y evaluado.",
        "modelo": nombre_modelo,
        "total_entrenamiento": len(entrenamiento),
        "total_validacion": len(test),
        "metricas": metricas,
        "grafica_modelo": construir_especificacion_grafica(grafica, ficha),
    }
    if optimizacion is not None:
        salida["optimizacion"] = optimizacion
        salida["mensaje"] = "Modelo optimizado, entrenado y evaluado."
    _ULTIMO_MODELO_GUI.update(
        {
            "id": uuid4().hex,
            "modelo": modelo,
            "descripcion": (
                f"Modelo {nombre_modelo} optimizado desde GUI"
                if optimizacion is not None
                else f"Modelo {nombre_modelo} entrenado desde GUI"
            ),
            "paso_temporal": paso_temporal,
            "metricas": {
                clave: valor for clave, valor in metricas.items() if valor is not None
            },
        }
    )
    salida["id_modelo"] = _ULTIMO_MODELO_GUI["id"]
    return salida


DIRECTORIO_MODELOS_GUI = Path("data/modelos")
_ULTIMO_MODELO_GUI: dict[str, Any] = {}


def obtener_modelo_gui(identificador: str) -> ModeloDemanda:
    if not identificador or identificador != _ULTIMO_MODELO_GUI.get("id"):
        raise ValueError(
            "El modelo activo ha cambiado. Vuelve a cargarlo o entrenarlo."
        )
    return _ULTIMO_MODELO_GUI["modelo"]


def guardar_ultimo_modelo_gui(nombre_archivo: str) -> dict[str, Any]:
    """Guarda en disco el último modelo entrenado u optimizado desde la GUI."""
    if not _ULTIMO_MODELO_GUI:
        return {
            "exito": False,
            "mensaje": "Entrena o evalúa un modelo antes de guardarlo.",
        }

    nombre_limpio = Path(nombre_archivo.strip()).name
    if not nombre_limpio:
        return {
            "exito": False,
            "mensaje": "Introduce un nombre de archivo válido.",
        }
    if not nombre_limpio.lower().endswith(".joblib"):
        nombre_limpio = f"{nombre_limpio}.joblib"

    destino = DIRECTORIO_MODELOS_GUI / nombre_limpio
    try:
        ruta_guardada = guardar_modelo(
            _ULTIMO_MODELO_GUI["modelo"],
            destino,
            descripcion=_ULTIMO_MODELO_GUI["descripcion"],
            paso_temporal=_ULTIMO_MODELO_GUI["paso_temporal"],
            variable_observada="Demanda real",
            metricas=_ULTIMO_MODELO_GUI["metricas"],
        )
    except (OSError, TypeError, ValueError) as error:
        return {"exito": False, "mensaje": str(error)}

    return {
        "exito": True,
        "mensaje": f"Modelo guardado correctamente en {ruta_guardada.name}.",
        "archivo": ruta_guardada.name,
        "ruta": str(ruta_guardada),
    }


def cargar_modelo_gui(nombre_archivo: str) -> dict[str, Any]:
    """Carga un modelo .joblib de confianza y devuelve su ficha y estado."""
    nombre_limpio = Path(nombre_archivo.strip()).name
    if not nombre_limpio:
        return {"exito": False, "mensaje": "Selecciona un archivo de modelo válido."}

    origen = DIRECTORIO_MODELOS_GUI / nombre_limpio
    try:
        recuperado = cargar_modelo(
            origen,
            directorio_confianza=DIRECTORIO_MODELOS_GUI,
        )
    except (FileNotFoundError, ValueError) as error:
        return {"exito": False, "mensaje": str(error)}

    modelo = recuperado["modelo"]
    metadatos = recuperado["metadatos"]
    _ULTIMO_MODELO_GUI.update(
        {
            "id": uuid4().hex,
            "modelo": modelo,
            "descripcion": metadatos.get("descripcion", "Modelo cargado"),
            "paso_temporal": metadatos.get("paso_temporal", "1 paso"),
            "metricas": metadatos.get("metricas", {}),
        }
    )

    return {
        "exito": True,
        "mensaje": f"Modelo '{nombre_limpio}' cargado correctamente.",
        "nombre_modelo": RANDOM_FOREST
        if metadatos["metodo_predictivo"] == "RandomForestRegressor"
        else REGRESION_LINEAL,
        "entradas": len(modelo.retardos),
        "id_modelo": _ULTIMO_MODELO_GUI["id"],
        "archivo": nombre_limpio,
        "metadatos": metadatos,
    }


def listar_modelos_guardados_gui() -> list[str]:
    """Devuelve los nombres de los modelos .joblib disponibles en el directorio de confianza."""
    if not DIRECTORIO_MODELOS_GUI.is_dir():
        return []
    return sorted(p.name for p in DIRECTORIO_MODELOS_GUI.glob("*.joblib"))
