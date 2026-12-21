from collections.abc import Iterator, Sequence
from math import ceil

import pandas as pd
from pandas.api.types import is_datetime64_any_dtype, is_numeric_dtype


def crear_retardos(
    datos: pd.DataFrame, retardos: Sequence[int] = (1, 2, 3)
) -> pd.DataFrame:
    """Añade una columna ``demanda_lag_n`` por retardo y descarta las filas incompletas.

    ``datos`` debe incluir la columna ``demanda``. Cada retardo copia el valor de
    ``n`` observaciones anteriores y las filas sin historial suficiente se
    descartan. El resultado conserva el orden recibido y las demás columnas.
    """
    retardos = _validar_retardos(retardos)
    if "demanda" not in datos:
        raise ValueError("Se requiere la columna demanda.")
    if not is_numeric_dtype(datos["demanda"]):
        raise ValueError("Se requiere demanda numérica.")

    serie = datos.copy()
    columnas = [f"demanda_lag_{retardo}" for retardo in retardos]
    for retardo in retardos:
        serie[f"demanda_lag_{retardo}"] = serie["demanda"].shift(retardo)
    return serie.dropna(subset=columnas).reset_index(drop=True)


def preparar_serie_temporal(
    datos: pd.DataFrame,
    *,
    retardos: Sequence[int] = (1, 2, 3),
    proporcion_validacion: float = 0.2,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Devuelve las particiones de entrenamiento y validación, en ese orden.

    ``datos`` es la salida de ``cargar_csv``. ``retardos`` indica cuántas
    observaciones anteriores usar y debe contener enteros positivos distintos.
    ``proporcion_validacion`` reserva la última fracción de las filas utilizables,
    redondeando hacia arriba. Ambas particiones deben contener al menos una fila.

    Cada partición contiene ``fecha``, ``demanda`` y una columna ``demanda_lag_n``
    por retardo. Las fechas deben ser únicas. Los retardos cuentan observaciones,
    aunque haya huecos en el calendario. En validación paso a paso, cada fila
    puede usar las demandas observadas antes de su fecha.
    """
    retardos = _validar_retardos(retardos)
    if not 0 < proporcion_validacion < 1:
        raise ValueError("La proporción de validación debe estar entre 0 y 1.")

    columnas = ["fecha", "demanda"]
    if not all(columna in datos for columna in columnas):
        raise ValueError("Se requieren las columnas fecha y demanda.")
    if not is_datetime64_any_dtype(datos["fecha"]) or not is_numeric_dtype(
        datos["demanda"]
    ):
        raise ValueError("Se requieren fechas convertidas y demanda numérica.")

    serie = datos.loc[:, columnas].sort_values("fecha", ignore_index=True)
    if serie.isna().any().any():
        raise ValueError("La serie debe estar limpia y sin valores nulos.")
    if serie["fecha"].duplicated().any():
        raise ValueError("La serie contiene fechas duplicadas.")

    utilizables = crear_retardos(serie, retardos)
    total_util = len(utilizables)
    if total_util < 2:
        raise ValueError(
            "No hay suficientes observaciones para los retardos y la división."
        )
    corte = total_util - ceil(total_util * proporcion_validacion)
    if corte == 0:
        raise ValueError("La proporción de validación deja el entrenamiento vacío.")

    entrenamiento = utilizables.iloc[:corte].reset_index(drop=True)
    validacion = utilizables.iloc[corte:].reset_index(drop=True)
    return entrenamiento, validacion


def separar_ventanas(
    datos: pd.DataFrame,
    duracion_entrenamiento: pd.DateOffset,
    duracion_test: pd.DateOffset,
    fechas_csv: pd.Series,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Divide la serie limpia en dos ventanas consecutivas ancladas al final del CSV."""
    fechas = pd.DatetimeIndex(fechas_csv.sort_values())
    if len(fechas) < 2:
        raise ValueError("Se necesitan al menos dos fechas para separar la serie.")

    with pd.option_context("future.infer_freq_returns_offset", True):
        frecuencia = pd.infer_freq(fechas) if len(fechas) >= 3 else None
    paso = frecuencia if frecuencia else (fechas[1:] - fechas[:-1]).min()
    fin = fechas[-1]
    corte = fin - duracion_test
    inicio = corte - duracion_entrenamiento
    if not inicio < corte < fin:
        raise ValueError("Las ventanas deben tener una duración positiva.")
    entrenamiento = datos.loc[datos["fecha"].gt(inicio) & datos["fecha"].le(corte)]
    test = datos.loc[datos["fecha"].gt(corte) & datos["fecha"].le(fin)]
    if fechas[0] > inicio + paso or entrenamiento.empty or test.empty:
        raise ValueError(
            "El CSV no cubre ambas ventanas o una quedó sin datos. "
            "Reduce las duraciones o carga un CSV con más historial."
        )
    return entrenamiento, test


def _validar_retardos(retardos: Sequence[int]) -> tuple[int, ...]:
    retardos = tuple(retardos)
    if not retardos or any(
        type(retardo) is not int or retardo < 1 for retardo in retardos
    ):
        raise ValueError("Los retardos deben ser enteros positivos.")
    if len(set(retardos)) != len(retardos):
        raise ValueError("Los retardos deben ser distintos.")
    return retardos


def generar_ventanas_incrementales(
    datos: pd.DataFrame,
    *,
    tamano_entrenamiento_inicial: int,
    tamano_validacion: int,
    tamano_test: int,
    paso_incremento: int | None = None,
) -> list[dict[str, pd.DataFrame]]:
    """Devuelve todas las ventanas para los consumidores que necesitan una lista."""
    return list(
        iterar_ventanas_incrementales(
            datos,
            tamano_entrenamiento_inicial=tamano_entrenamiento_inicial,
            tamano_validacion=tamano_validacion,
            tamano_test=tamano_test,
            paso_incremento=paso_incremento,
        )
    )


def iterar_ventanas_incrementales(
    datos: pd.DataFrame,
    *,
    tamano_entrenamiento_inicial: int,
    tamano_validacion: int,
    tamano_test: int,
    paso_incremento: int | None = None,
) -> Iterator[dict[str, pd.DataFrame]]:
    """Divide la serie en incrementos temporales disjuntos de train, val y test.

    Cada incremento amplía cronológicamente el conjunto de entrenamiento (ventana
    incremental) y reserva inmediatamente después dos ventanas fijas y disjuntas:
    una de validación y otra de test. Nunca realiza particiones aleatorias.

    Lanza ValueError si los tamaños no son enteros positivos, faltan columnas
    requeridas o el dataset no tiene suficientes filas para al menos un incremento.
    """
    columnas = ["fecha", "demanda"]
    if not all(columna in datos for columna in columnas):
        raise ValueError("Se requieren las columnas fecha y demanda.")
    if not is_datetime64_any_dtype(datos["fecha"]) or not is_numeric_dtype(
        datos["demanda"]
    ):
        raise ValueError("Se requieren fechas convertidas y demanda numérica.")

    for nombre, valor in (
        ("entrenamiento inicial", tamano_entrenamiento_inicial),
        ("validación", tamano_validacion),
        ("test", tamano_test),
    ):
        if type(valor) is not int or valor < 1:
            raise ValueError(
                f"El tamaño de la ventana de {nombre} debe ser un entero positivo."
            )

    paso = tamano_test if paso_incremento is None else paso_incremento
    if type(paso) is not int or paso < 1:
        raise ValueError("El paso de incremento debe ser un entero positivo.")

    serie = datos.sort_values("fecha", ignore_index=True)
    if serie["fecha"].isna().any() or serie["fecha"].duplicated().any():
        raise ValueError("La serie contiene fechas nulas o duplicadas.")

    minimo_filas = tamano_entrenamiento_inicial + tamano_validacion + tamano_test
    total_filas = len(serie)
    if total_filas < minimo_filas:
        raise ValueError(
            f"Datos insuficientes: se necesitan al menos {minimo_filas} filas "
            f"para formar un incremento ({tamano_entrenamiento_inicial} train + "
            f"{tamano_validacion} validación + {tamano_test} test), "
            f"pero el dataset solo tiene {total_filas}."
        )

    fin_train = tamano_entrenamiento_inicial
    while fin_train + tamano_validacion + tamano_test <= total_filas:
        fin_val = fin_train + tamano_validacion
        fin_test = fin_val + tamano_test
        yield (
            {
                "entrenamiento": serie.iloc[:fin_train].reset_index(drop=True),
                "validacion": serie.iloc[fin_train:fin_val].reset_index(drop=True),
                "test": serie.iloc[fin_val:fin_test].reset_index(drop=True),
            }
        )
        fin_train += paso
