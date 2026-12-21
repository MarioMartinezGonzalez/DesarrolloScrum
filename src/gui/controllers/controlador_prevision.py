"""Flujo de carga, preprocesado, entrenamiento y evaluación de previsiones."""

import re
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from data.carga_csv import leer_demanda_csv
from data.preprocesado import preprocesar_demanda
from data.serie_temporal import separar_ventanas
from models.modelo_demanda import ModeloDemanda
from models.prevision import entrenar_modelos, pronosticar
from utils.metricas import calcular_metricas

UNIDADES = {
    "hora": "hours",
    "día": "days",
    "dia": "days",
    "mes": "months",
    "año": "years",
}
METODOS_PREPROCESADO = {
    "Eliminar filas": "eliminar",
    "Media móvil": "media",
    "Mediana móvil": "mediana",
    "Constante": "constante",
}


def interpretar_duracion(texto: str) -> pd.DateOffset:
    """Convierte «12 meses», «7 días» o «24 horas» en un desplazamiento."""
    coincidencia = re.fullmatch(
        r"([1-9][0-9]*)\s+(hora|día|dia|mes|año)(?:es|s)?",
        texto.strip().casefold(),
    )
    if coincidencia is None:
        raise ValueError(
            "Introduce una duración como «12 meses», «7 días» o «24 horas»."
        )
    cantidad, unidad = coincidencia.groups()
    return pd.DateOffset(**{UNIDADES[unidad]: int(cantidad)})


def interpretar_ventana(texto: str) -> pd.Timedelta:
    """Convierte una ventana de relleno expresada en horas o días."""
    desplazamiento = interpretar_duracion(texto)
    if not set(desplazamiento.kwds) <= {"hours", "days"}:
        raise ValueError("Expresa la ventana de relleno en horas o días.")
    return pd.Timedelta(**desplazamiento.kwds)


@dataclass(frozen=True)
class ResumenCsv:
    """Conteo y periodo de las observaciones cargadas."""

    filas: int
    nulos: int
    inicio: pd.Timestamp
    fin: pd.Timestamp


@dataclass(frozen=True)
class ResultadoPrevision:
    """Salida completa del flujo de predicciones."""

    entrenamiento: pd.DataFrame
    test: pd.DataFrame
    observadas: pd.Series
    predicciones: dict[str, pd.Series]
    metricas: dict[str, dict[str, dict[str, float]]]
    modelos: dict[str, ModeloDemanda] = field(default_factory=dict)


def formatear_metricas(resultado: ResultadoPrevision) -> str:
    """Devuelve una tabla de texto con las métricas por modelo y fase."""
    lineas = [
        f"{'Modelo':<20}{'Fase':<16}{'MAE':>10}{'RMSE':>10}{'MAPE':>10}{'R2':>10}"
    ]
    for nombre, fases in resultado.metricas.items():
        for fase, valores in fases.items():
            lineas.append(
                f"{nombre:<20}{fase:<16}{valores['MAE']:>10.2f}"
                f"{valores['RMSE']:>10.2f}{valores['MAPE']:>9.2f}%"
                f"{valores['R2']:>10.3f}"
            )
    return "\n".join(lineas)


class ControladorPrevision:
    """Orquesta el flujo de predicciones de demanda paso a paso."""

    def __init__(self) -> None:
        self._crudos: pd.DataFrame | None = None
        self._limpios: pd.DataFrame | None = None

    def cargar(self, ruta: str | Path) -> ResumenCsv:
        """Lee el CSV y valida sus fechas antes de continuar."""
        ruta = Path(ruta)
        if ruta.suffix.casefold() != ".csv":
            raise ValueError("Selecciona un fichero con extensión .csv.")
        datos = leer_demanda_csv(ruta)
        if datos.empty:
            raise ValueError("El CSV no contiene observaciones de demanda.")
        if datos["fecha"].isna().any() or datos["fecha"].duplicated().any():
            raise ValueError(
                "Hay fechas inválidas o duplicadas. Corrige el CSV y vuelve a cargarlo."
            )

        self._crudos = datos
        self._limpios = None
        fechas = datos["fecha"].dropna()
        return ResumenCsv(
            filas=len(datos),
            nulos=int(datos["demanda"].isna().sum()),
            inicio=fechas.min(),
            fin=fechas.max(),
        )

    def preprocesar(
        self,
        metodo: str,
        *,
        ventana: pd.Timedelta | None = None,
        constante: float | None = None,
    ) -> int:
        """Aplica el tratamiento de nulos y devuelve las filas resultantes."""
        if self._crudos is None:
            raise RuntimeError("Carga un CSV antes de preprocesar.")
        self._limpios = preprocesar_demanda(
            self._crudos, metodo, ventana=ventana, constante=constante
        )
        return len(self._limpios)

    def ejecutar(
        self,
        duracion_entrenamiento: pd.DateOffset,
        duracion_test: pd.DateOffset,
    ) -> ResultadoPrevision:
        """Separa ventanas, entrena ambos modelos y evalúa la previsión."""
        if self._crudos is None:
            raise RuntimeError("Carga un CSV antes de ejecutar la previsión.")
        if self._limpios is None:
            self._limpios = preprocesar_demanda(self._crudos, "eliminar")

        entrenamiento, test = separar_ventanas(
            self._limpios,
            duracion_entrenamiento,
            duracion_test,
            self._crudos["fecha"],
        )
        observadas = self._crudos.set_index("fecha")["demanda"].reindex(test["fecha"])
        evaluables = observadas.notna()
        if not evaluables.any():
            raise ValueError(
                "La ventana de test no contiene demanda observada para evaluar."
            )

        modelos, ejemplos = entrenar_modelos(entrenamiento)
        predicciones: dict[str, pd.Series] = {}
        metricas: dict[str, dict[str, dict[str, float]]] = {}
        for nombre, modelo in modelos.items():
            pronostico = pd.Series(
                pronosticar(modelo, entrenamiento["demanda"], len(test)),
                index=observadas.index,
                name=nombre,
            )
            predicciones[nombre] = pronostico
            metricas[nombre] = {
                "Entrenamiento": calcular_metricas(
                    ejemplos["demanda"], modelo.predecir(ejemplos)
                ),
                "Test": calcular_metricas(
                    observadas[evaluables], pronostico[evaluables]
                ),
            }

        return ResultadoPrevision(
            entrenamiento=entrenamiento,
            test=test,
            observadas=observadas,
            predicciones=predicciones,
            metricas=metricas,
            modelos=modelos,
        )
