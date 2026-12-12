"""Módulo de visualización de gráfica temporal y ficha técnica del modelo (Tarea 2).

Construye los datos alineados sobre el mismo eje temporal (puntos observados y
curva predicha con paso por defecto), genera la figura Matplotlib y estructura la
ficha técnica con variable, paso temporal, método, hiperparámetros y métricas.
"""

from dataclasses import dataclass
from typing import Any

import matplotlib
import numpy as np
from matplotlib.figure import Figure

matplotlib.use("Agg")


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


def generar_figura_prediccion(
    datos: DatosGraficaModelo,
    ficha: FichaModelo,
) -> Figure:
    """Dibuja la curva predicha y los puntos observados sobre el mismo eje temporal."""
    fig = Figure(figsize=(8, 4.5), dpi=100)
    ax = fig.add_subplot(111)

    # Puntos observados (dispersión) y curva predicha (línea continua)
    ax.scatter(
        datos.eje_temporal,
        datos.valores_observados,
        label="Puntos observados",
        color="#1f77b4",
        alpha=0.8,
        zorder=3,
    )
    ax.plot(
        datos.eje_temporal,
        datos.curva_predicha,
        label=f"Curva predicha ({ficha.metodo})",
        color="#d62728",
        linewidth=2.0,
        zorder=4,
    )

    ax.set_title(
        f"Predicción de {ficha.variable} — Paso: {ficha.paso_temporal}",
        fontsize=11,
        fontweight="bold",
    )
    ax.set_xlabel("Eje temporal")
    ax.set_ylabel(ficha.variable)
    ax.grid(True, linestyle="--", alpha=0.4)
    ax.legend(loc="best")
    fig.tight_layout()

    return fig
