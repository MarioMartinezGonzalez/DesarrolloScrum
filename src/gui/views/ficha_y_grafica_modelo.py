"""Módulo de visualización de gráfica temporal y ficha técnica del modelo (Tarea 2).

Construye los datos alineados sobre el mismo eje temporal (puntos observados y
curva predicha con paso por defecto), genera la especificación de gráfica lista
para renderizar en la interfaz y estructura la ficha técnica del modelo.
"""

from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass(frozen=True)
class FichaModelo:
    """Metadatos y resultados evaluados del modelo para mostrar en la GUI."""

    variable: str
    paso_temporal: str
    metodo: str
    hiperparametros: dict[str, Any]
    metricas: dict[str, float]


@dataclass
class DatosGraficaModelo:
    """Estructura desacoplada con las series alineadas en el mismo eje temporal."""

    eje_temporal: list[Any]
    valores_observados: np.ndarray
    curva_predicha: np.ndarray
    paso_temporal: str
    variable: str


def construir_ficha_modelo(
    variable: str,
    metodo: str,
    hiperparametros: dict[str, Any],
    metricas: dict[str, float],
    paso_temporal: str = "1 paso (por defecto)",
) -> FichaModelo:
    """Valida y empaqueta la información de la ficha técnica del modelo."""
    if not variable or not variable.strip():
        raise ValueError("La variable objetivo no puede estar vacía.")
    if not metodo or not metodo.strip():
        raise ValueError("El método del modelo no puede estar vacío.")
    if not paso_temporal or not paso_temporal.strip():
        raise ValueError("El paso temporal no puede estar vacío.")
    if not metricas:
        raise ValueError("Debe proporcionarse al menos una métrica de evaluación.")

    return FichaModelo(
        variable=variable.strip(),
        paso_temporal=paso_temporal.strip(),
        metodo=metodo.strip(),
        hiperparametros=dict(hiperparametros),
        metricas={k: round(float(v), 4) for k, v in metricas.items()},
    )


def formatear_ficha_texto(ficha: FichaModelo) -> str:
    """Genera una representación textual limpia de la ficha para paneles de la GUI."""
    params_txt = (
        ", ".join(f"{k}={v}" for k, v in ficha.hiperparametros.items())
        if ficha.hiperparametros
        else "Por defecto"
    )
    metricas_txt = " | ".join(f"{k}: {v}" for k, v in ficha.metricas.items())

    return (
        f"Variable: {ficha.variable}\n"
        f"Paso temporal: {ficha.paso_temporal}\n"
        f"Método: {ficha.metodo}\n"
        f"Hiperparámetros: {params_txt}\n"
        f"Métricas: {metricas_txt}"
    )


def preparar_datos_grafica(
    eje_temporal: list[Any] | np.ndarray,
    valores_observados: list[float] | np.ndarray,
    curva_predicha: list[float] | np.ndarray,
    variable: str,
    paso_temporal: str = "1 paso (por defecto)",
) -> DatosGraficaModelo:
    """Valida dimensiones y alinea observados y predicciones en el mismo eje."""
    obs = np.asarray(valores_observados, dtype=float)
    pred = np.asarray(curva_predicha, dtype=float)
    eje = list(eje_temporal)

    if len(eje) == 0:
        raise ValueError("El eje temporal no puede estar vacío.")
    if len(eje) != len(obs) or len(eje) != len(pred):
        raise ValueError(
            "El eje temporal, los valores observados y la curva predicha "
            "deben tener exactamente la misma longitud."
        )
    if np.isnan(obs).any() or np.isnan(pred).any():
        raise ValueError("Las series a representar no pueden contener valores NaN.")

    return DatosGraficaModelo(
        eje_temporal=eje,
        valores_observados=obs,
        curva_predicha=pred,
        paso_temporal=paso_temporal,
        variable=variable,
    )


def construir_especificacion_grafica(
    datos: DatosGraficaModelo,
    ficha: FichaModelo,
) -> dict[str, Any]:
    """Construye la estructura completa de la gráfica sobre el mismo eje temporal."""
    return {
        "titulo": f"Predicción de {ficha.variable} — Paso: {ficha.paso_temporal}",
        "eje_x": {
            "etiqueta": "Eje temporal",
            "valores": list(datos.eje_temporal),
        },
        "eje_y": {
            "etiqueta": ficha.variable,
        },
        "series": [
            {
                "nombre": "Puntos observados",
                "tipo": "puntos",
                "valores": datos.valores_observados.tolist(),
            },
            {
                "nombre": f"Curva predicha ({ficha.metodo})",
                "tipo": "linea",
                "valores": datos.curva_predicha.tolist(),
            },
        ],
        "ficha": {
            "variable": ficha.variable,
            "paso_temporal": ficha.paso_temporal,
            "metodo": ficha.metodo,
            "hiperparametros": dict(ficha.hiperparametros),
            "metricas": dict(ficha.metricas),
        },
    }
