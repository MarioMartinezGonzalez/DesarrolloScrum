"""Componente de gráfica comparativa para series reales y predicciones de modelos."""

from collections.abc import Mapping, Sequence
from math import isfinite

import pandas as pd

PALETA_MODELOS: tuple[str, ...] = (
    "#d62728",  # Rojo
    "#2ca02c",  # Verde
    "#ff7f0e",  # Naranja
    "#9467bd",  # Morado
    "#8c564b",  # Marrón
)


def construir_grafica_comparativa(
    historico: pd.DataFrame,
    validacion: pd.DataFrame,
    predicciones_modelos: Mapping[str, Sequence[float]],
    *,
    titulo: str = "Comparativa de Demanda Eléctrica: Real vs. Modelos",
    unidad: str = "MW",
) -> dict[str, object]:
    """Construye la estructura de datos serializable para la gráfica comparativa.

    Recibe los DataFrames de entrenamiento y validación (con columnas 'fecha' y 'demanda')
    junto con las predicciones de uno o varios modelos, validando dimensiones y tipos
    para que la vista web (visor.js / visor.html) o cualquier renderizador los dibuje.
    """
    _validar_datos_comparativa(historico, validacion, predicciones_modelos)

    fechas_hist = _formatear_fechas(historico["fecha"]) if not historico.empty else []
    valores_hist = (
        [round(float(v), 4) for v in historico["demanda"]]
        if not historico.empty
        else []
    )

    fechas_val = _formatear_fechas(validacion["fecha"])
    valores_val = [round(float(v), 4) for v in validacion["demanda"]]

    series: list[dict[str, object]] = []

    if fechas_hist:
        series.append(
            {
                "id": "historico",
                "nombre": "Histórico (Entrenamiento)",
                "tipo": "linea",
                "estilo": "solida",
                "color": "#7f8c8d",
                "fechas": fechas_hist,
                "valores": valores_hist,
            }
        )

    series.append(
        {
            "id": "real",
            "nombre": "Demanda Real (Validación)",
            "tipo": "linea",
            "estilo": "solida",
            "color": "#1f77b4",
            "fechas": fechas_val,
            "valores": valores_val,
        }
    )

    for idx, (nombre_modelo, preds) in enumerate(predicciones_modelos.items()):
        color = PALETA_MODELOS[idx % len(PALETA_MODELOS)]
        series.append(
            {
                "id": f"modelo_{idx + 1}",
                "nombre": f"Predicción: {nombre_modelo}",
                "tipo": "linea",
                "estilo": "discontinua",
                "color": color,
                "fechas": fechas_val,
                "valores": [round(float(v), 4) for v in preds],
            }
        )

    eje_x = fechas_hist + fechas_val
    todos_valores = (
        valores_hist
        + valores_val
        + [float(v) for preds in predicciones_modelos.values() for v in preds]
    )

    return {
        "titulo": titulo,
        "unidad": unidad,
        "eje_x": eje_x,
        "rango_y": {
            "min": round(min(todos_valores), 4),
            "max": round(max(todos_valores), 4),
        },
        "total_puntos_validacion": len(fechas_val),
        "modelos_comparados": list(predicciones_modelos.keys()),
        "series": series,
    }


def _validar_datos_comparativa(
    historico: pd.DataFrame,
    validacion: pd.DataFrame,
    predicciones_modelos: Mapping[str, Sequence[float]],
) -> None:
    """Valida que los DataFrames y las predicciones sean consistentes."""
    columnas_req = {"fecha", "demanda"}
    if not columnas_req.issubset(historico.columns) or not columnas_req.issubset(
        validacion.columns
    ):
        raise ValueError(
            "Los DataFrames deben incluir las columnas 'fecha' y 'demanda'."
        )

    if validacion.empty:
        raise ValueError("El DataFrame de validación no puede estar vacío.")

    if not predicciones_modelos:
        raise ValueError(
            "Debe proporcionarse al menos un modelo con predicciones para comparar."
        )

    n_validacion = len(validacion)
    for nombre_modelo, serie_pred in predicciones_modelos.items():
        if not nombre_modelo or not str(nombre_modelo).strip():
            raise ValueError("El nombre del modelo no puede estar vacío.")
        lista_pred = list(serie_pred)
        if len(lista_pred) != n_validacion:
            raise ValueError(
                f"El modelo '{nombre_modelo}' tiene {len(lista_pred)} puntos, "
                f"pero validación tiene {n_validacion}."
            )
        if any(not isfinite(float(val)) for val in lista_pred):
            raise ValueError(
                f"Las predicciones de '{nombre_modelo}' contienen valores no finitos."
            )


def _formatear_fechas(fechas: pd.Series) -> list[str]:
    """Convierte una Serie de fechas a cadenas ISO-8601 estandarizadas."""
    convertidas = pd.to_datetime(fechas, errors="raise")
    return [fecha.isoformat() for fecha in convertidas]
