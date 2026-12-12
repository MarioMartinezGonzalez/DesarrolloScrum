"""Entrenamiento y evaluación de un modelo desde el visor."""

from typing import TextIO

from data.carga_csv import leer_demanda_csv
from data.preprocesado import preprocesar_demanda
from data.serie_temporal import preparar_serie_temporal
from gui.controllers.controlador_prediccion import metricas_ventana
from gui.views.ficha_y_grafica_modelo import (
    construir_especificacion_grafica,
    construir_ficha_modelo,
    preparar_datos_grafica,
)
from models.prevision import crear_modelos_demanda


def ejecutar_entrenamiento_y_evaluacion_gui(
    fuente_csv: TextIO,
    *,
    nombre_modelo: str,
    metodo_nulos: str,
    proporcion_test: float,
) -> dict:
    """Ajusta con el primer tramo y evalúa a un paso sobre el tramo final."""
    datos = leer_demanda_csv(fuente_csv)
    if datos["fecha"].isna().any():
        raise ValueError("Corrige las fechas inválidas del CSV antes de entrenar.")
    datos = datos.sort_values("fecha", ignore_index=True)
    paso = datos["fecha"].diff().dropna().min()
    limpios = preprocesar_demanda(datos, metodo_nulos, constante=0.0)
    entrenamiento, test = preparar_serie_temporal(
        limpios, proporcion_validacion=proporcion_test
    )
    modelo = crear_modelos_demanda(nombre_modelo)[nombre_modelo]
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
        hiperparametros=modelo.modelo.get_params(),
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
    return {
        "exito": True,
        "mensaje": "Modelo entrenado y evaluado.",
        "modelo": nombre_modelo,
        "total_entrenamiento": len(entrenamiento),
        "total_validacion": len(test),
        "metricas": metricas,
        "grafica_modelo": construir_especificacion_grafica(grafica, ficha),
    }
