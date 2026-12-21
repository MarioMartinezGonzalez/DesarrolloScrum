"""Guardado y carga de modelos entrenados junto a su ficha técnica."""

import pickle
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd

from models.modelo_demanda import ModeloDemanda

VERSION = 1
EXTENSIONES = (".pkl", ".pickle")


@dataclass(frozen=True)
class FichaModelo:
    """Resumen del modelo entrenado que se guarda junto a él."""

    nombre: str
    algoritmo: str
    parametros: dict[str, object]
    retardos: tuple[int, ...]
    caracteristicas: tuple[str, ...]
    entrenado_en: str
    origen: str
    filas_entrenamiento: int
    inicio: pd.Timestamp | None
    fin: pd.Timestamp | None
    metricas: dict[str, dict[str, float]]
    paso: str = "Desconocido"


@dataclass(frozen=True)
class ArtefactoModelo:
    """Modelos guardados en un mismo fichero con sus fichas."""

    fichas: dict[str, FichaModelo]
    modelos: dict[str, ModeloDemanda]

    @property
    def nombres(self) -> list[str]:
        """Devuelve los nombres de los modelos guardados."""
        return list(self.modelos)

    @property
    def ficha(self) -> str:
        """Devuelve la ficha de todos los modelos como texto."""
        return "\n\n".join(formatear_ficha(ficha) for ficha in self.fichas.values())


def formatear_ficha(ficha: FichaModelo) -> str:
    """Devuelve la ficha del modelo con el formato de la consola."""
    periodo = "sin fechas"
    if ficha.inicio is not None and ficha.fin is not None:
        periodo = f"{ficha.inicio:%d/%m/%Y} – {ficha.fin:%d/%m/%Y}"
    retardos = ", ".join(f"lag {retardo}" for retardo in ficha.retardos) or "—"
    lineas = [
        f"Ficha del modelo: {ficha.nombre}",
        "Variable observada: Demanda real",
        f"Paso temporal: {ficha.paso}",
        f"Algoritmo: {ficha.algoritmo}",
        (f"Parámetros: {_formatear_parametros(ficha.parametros)}").replace(
            "\n", "\n" + " " * len("Parámetros: ")
        ),
        f"Retardos: {retardos}",
        f"Características: {', '.join(ficha.caracteristicas) or '—'}",
        f"Entrenado el: {ficha.entrenado_en}",
        f"Origen: {ficha.origen}",
        f"Filas de entrenamiento: {ficha.filas_entrenamiento}",
        f"Periodo de entrenamiento: {periodo}",
    ]
    for fase, valores in ficha.metricas.items():
        lineas.append(
            f"{fase}: MAE {valores['MAE']:.2f} · RMSE {valores['RMSE']:.2f} · "
            f"MAPE {valores['MAPE']:.2f} % · R2 {valores['R2']:.3f}"
        )
    return "\n".join(lineas)


def construir_ficha(
    nombre: str,
    modelo: ModeloDemanda,
    *,
    origen: str | Path,
    entrenamiento: pd.DataFrame,
    metricas: dict[str, dict[str, float]],
) -> FichaModelo:
    """Resume un modelo entrenado para guardarlo junto a sus métricas."""
    retardos = tuple(sorted(modelo.retardos))
    fechas = entrenamiento.get("fecha")
    tiene_fechas = fechas is not None and len(fechas) > 0
    return FichaModelo(
        nombre=nombre,
        algoritmo=type(modelo.modelo).__name__,
        parametros=_parametros_escalares(modelo.modelo),
        retardos=retardos,
        caracteristicas=tuple(modelo.columnas_caracteristicas),
        entrenado_en=datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC"),
        origen=str(origen),
        filas_entrenamiento=len(entrenamiento),
        paso=str(fechas.sort_values().diff().median())
        if tiene_fechas and len(fechas) > 1
        else "Desconocido",
        inicio=fechas.min() if tiene_fechas else None,
        fin=fechas.max() if tiene_fechas else None,
        metricas=metricas,
    )


def guardar_modelos(ruta: str | Path, artefacto: ArtefactoModelo) -> Path:
    """Escribe los modelos y sus fichas en ``ruta`` y la devuelve."""
    if not artefacto.modelos:
        raise ValueError("No hay modelos entrenados que guardar.")
    if set(artefacto.fichas) != set(artefacto.modelos):
        raise ValueError("Cada modelo guardado necesita su ficha.")
    destino = Path(ruta)
    destino.parent.mkdir(parents=True, exist_ok=True)
    contenido = {
        "version": VERSION,
        "fichas": artefacto.fichas,
        "modelos": artefacto.modelos,
    }
    with destino.open("wb") as archivo:
        pickle.dump(contenido, archivo)
    return destino


def cargar_modelos(ruta: str | Path) -> ArtefactoModelo:
    """Lee un fichero creado por ``guardar_modelos`` y valida su contenido.

    El fichero usa ``pickle``, así que solo debe abrirse si se confía en su
    origen.
    """
    origen = Path(ruta)
    if not origen.is_file():
        raise ValueError(f"No existe el modelo indicado: {origen}.")
    try:
        with origen.open("rb") as archivo:
            contenido = pickle.load(archivo)
    except (
        pickle.UnpicklingError,
        EOFError,
        AttributeError,
        ImportError,
        IndexError,
        TypeError,
        ValueError,
    ) as error:
        raise ValueError("El fichero no contiene un modelo guardado válido.") from error

    if not isinstance(contenido, dict) or contenido.get("version") != VERSION:
        raise ValueError(
            "El fichero no usa la versión de modelo que admite esta consola."
        )
    fichas = contenido.get("fichas")
    modelos = contenido.get("modelos")
    if not isinstance(fichas, dict) or not isinstance(modelos, dict) or not modelos:
        raise ValueError("El fichero no contiene modelos guardados.")
    if set(fichas) != set(modelos):
        raise ValueError("El modelo guardado está incompleto: falta alguna ficha.")
    if not all(isinstance(modelo, ModeloDemanda) for modelo in modelos.values()):
        raise ValueError("El fichero no contiene modelos de demanda válidos.")
    if not all(isinstance(ficha, FichaModelo) for ficha in fichas.values()):
        raise ValueError("El fichero no contiene fichas de modelo válidas.")
    return ArtefactoModelo(fichas=fichas, modelos=modelos)


def _parametros_escalares(estimador: object) -> dict[str, object]:
    """Conserva los hiperparámetros simples del regresor para la ficha."""
    obtener = getattr(estimador, "get_params", None)
    if obtener is None:
        return {}
    return {
        clave: valor
        for clave, valor in obtener().items()
        if valor is None or isinstance(valor, (bool, int, float, str))
    }


def _formatear_parametros(parametros: dict[str, object]) -> str:
    if not parametros:
        return "—"
    elementos = [f"{clave}={valor}" for clave, valor in parametros.items()]
    lineas: list[str] = []
    actual = ""
    for elemento in elementos:
        candidato = f"{actual}, {elemento}" if actual else elemento
        if actual and len(candidato) > 72:
            lineas.append(f"{actual},")
            actual = elemento
        else:
            actual = candidato
    lineas.append(actual)
    return "\n".join(lineas)
