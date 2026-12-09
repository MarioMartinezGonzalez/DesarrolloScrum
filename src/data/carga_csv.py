import csv
from collections.abc import Iterator
from math import isfinite
from os import PathLike
from pathlib import Path
from typing import TextIO

import pandas as pd

COLUMNAS_FECHA = {"fecha", "meses", "año"}
COLUMNAS_DEMANDA = {"demanda", "demanda (gwh)"}
COLUMNAS_PROGRAMADA = {"programada", "demanda programada", "demanda programada (gwh)"}
METADATOS_INICIALES = {
    "informe",
    "título",
    "sistema eléctrico",
    "magnitud",
    "magnitudes",
}
METADATOS_FINALES = {"estado", "fecha exportación", "fuente"}
MESES = {
    mes: f"{numero:02d}"
    for numero, mes in enumerate(
        (
            "ene",
            "feb",
            "mar",
            "abr",
            "may",
            "jun",
            "jul",
            "ago",
            "sep",
            "oct",
            "nov",
            "dic",
        ),
        start=1,
    )
}


def cargar_csv(
    ruta: str | PathLike[str] | TextIO, *, demanda_maxima: float | None = None
) -> pd.DataFrame:
    """Lee y limpia un CSV de demanda en UTF-8 separado por coma o punto y coma.

    La cabecera debe incluir ``fecha`` (o ``Meses``/``Año``) y ``demanda``
    (o ``Demanda (GWh)``). En los CSV del campus usa ``Hora`` y ``Real``.
    Admite fechas ISO, día/mes/año y meses como ``Ene/24``.
    ``ruta`` admite una ruta o un flujo de texto. ``demanda_maxima`` fija un límite
    inclusivo opcional en las mismas unidades que el fichero. Se descartan filas
    con fecha inválida o demanda nula, no numérica, infinita, negativa o superior
    al límite. Los picos válidos se conservan si no se proporciona un máximo.

    Devuelve un DataFrame con ``fecha`` (datetime sin zona, convertida a UTC si
    incluye zona) y ``demanda`` (float), en el orden de entrada. Los meses y
    años se representan por su primer día. Lanza ValueError si faltan columnas,
    el CSV está mal formado o no contiene ninguna fila válida.
    """
    if demanda_maxima is not None and (
        not isfinite(demanda_maxima) or demanda_maxima < 0
    ):
        raise ValueError("La demanda máxima debe ser finita y no negativa.")

    datos = leer_demanda_csv(ruta)
    validas = datos["fecha"].notna() & datos["demanda"].notna()
    if demanda_maxima is not None:
        validas &= datos["demanda"].le(demanda_maxima)

    limpios = datos.loc[validas].reset_index(drop=True)
    if limpios.empty:
        raise ValueError("El CSV no contiene filas válidas de fecha y demanda.")
    return limpios


def leer_demanda_csv(
    ruta: str | PathLike[str] | TextIO, *, incluir_programada: bool = False
) -> pd.DataFrame:
    """Convierte la demanda real y, si se solicita, la columna de demanda programada."""
    columnas = ["fecha", "demanda"]
    if incluir_programada:
        columnas.append("programada")
    try:
        if isinstance(ruta, (str, PathLike)):
            with Path(ruta).open(encoding="utf-8-sig", newline="") as archivo:
                datos = pd.DataFrame(
                    _leer_filas(archivo, incluir_programada),
                    columns=columnas,
                    dtype="string",
                )
        else:
            datos = pd.DataFrame(
                _leer_filas(ruta, incluir_programada), columns=columnas, dtype="string"
            )
    except (csv.Error, UnicodeDecodeError) as error:
        raise ValueError("El fichero no es un CSV válido en UTF-8.") from error

    datos["fecha"] = _convertir_fechas(datos["fecha"].str.strip())
    for columna in columnas[1:]:
        valores = datos[columna].str.strip().str.replace(",", ".", regex=False)
        demanda = pd.to_numeric(valores, errors="coerce").astype("float64")
        datos[columna] = demanda.where(demanda.ge(0) & demanda.lt(float("inf")))
    return datos


def _leer_filas(archivo: TextIO, incluir_programada: bool) -> Iterator[tuple[str, ...]]:
    exportacion_ree = False
    for numero, linea in enumerate(archivo, start=1):
        if not linea.strip():
            continue
        if _es_metadato_inicial(linea):
            exportacion_ree = True
            continue

        for separador in (";", ",", "\t"):
            try:
                cabecera = next(csv.reader([linea], delimiter=separador, strict=True))
            except csv.Error:
                continue

            nombres = [campo.strip().casefold() for campo in cabecera]
            campos_fecha = COLUMNAS_FECHA
            campos_demanda = COLUMNAS_DEMANDA
            if {"hora", "real"}.issubset(nombres):
                campos_fecha = {"hora"}
                campos_demanda = {"real"}
            fechas = [i for i, nombre in enumerate(nombres) if nombre in campos_fecha]
            demandas = [
                i for i, nombre in enumerate(nombres) if nombre in campos_demanda
            ]
            if fechas and demandas:
                if len(fechas) != 1 or len(demandas) != 1:
                    raise ValueError(
                        "Las columnas de fecha y demanda deben ser únicas."
                    )
                indices = fechas + demandas
                if incluir_programada:
                    programadas = [
                        i
                        for i, nombre in enumerate(nombres)
                        if nombre in COLUMNAS_PROGRAMADA
                    ]
                    if len(programadas) != 1:
                        raise ValueError(
                            "El CSV debe incluir una única columna de demanda programada."
                        )
                    indices += programadas
                filas = _leer_tabla(
                    archivo,
                    separador,
                    numero,
                    len(cabecera),
                    exportacion_ree=exportacion_ree,
                )
                for fila in filas:
                    yield tuple(fila[i] for i in indices)
                return
        break

    raise ValueError("Faltan las columnas obligatorias de fecha y demanda.")


def _leer_tabla(
    archivo: TextIO,
    separador: str,
    numero_cabecera: int,
    numero_columnas: int,
    *,
    exportacion_ree: bool,
    saldo_opcional: bool = False,
) -> Iterator[list[str]]:
    lector = csv.reader(archivo, delimiter=separador, strict=True)
    for fila in lector:
        if not any(campo.strip(" ,\t") for campo in fila):
            continue
        if exportacion_ree and _nombre_metadato(fila[0]) in METADATOS_FINALES:
            break
        if saldo_opcional and len(fila) == numero_columnas - 1:
            fila.append("")
        if len(fila) != numero_columnas:
            linea = numero_cabecera + lector.line_num
            raise ValueError(f"Número incorrecto de columnas en la línea {linea}.")
        yield fila


def leer_tabla_csv(
    archivo: TextIO,
) -> tuple[list[str], list[list[str]], dict[str, str]]:
    """Devuelve la cabecera, filas y metadatos de un flujo CSV tabular UTF-8."""
    metadatos = {}
    for numero, linea in enumerate(archivo, start=1):
        if not linea.strip():
            continue
        clave = _nombre_metadato(linea)
        if _es_metadato_inicial(linea):
            separador = ";" if ";" in linea.split(",", 1)[0] else ","
            metadatos[clave] = linea.partition(separador)[2].strip()
            continue
        try:
            separador = _detectar_separador(linea)
            cabecera = next(csv.reader([linea], delimiter=separador, strict=True))
            saldo_opcional = (
                metadatos.get("título", "").casefold()
                == "evolución anual de la cobertura de la demanda de energía eléctrica"
                and cabecera[-1] == "Saldo I. internacionales"
            )
            filas = list(
                _leer_tabla(
                    archivo,
                    separador,
                    numero,
                    len(cabecera),
                    exportacion_ree=bool(metadatos),
                    saldo_opcional=saldo_opcional,
                )
            )
        except csv.Error as error:
            raise ValueError("El archivo no contiene una tabla CSV válida.") from error
        if not filas:
            raise ValueError(
                "El CSV debe contener una cabecera y al menos una fila de datos."
            )
        nombres = [
            campo.strip() or f"Columna {i}" for i, campo in enumerate(cabecera, start=1)
        ]
        if not cabecera[0].strip() and metadatos.get("categoría"):
            nombres[0] = metadatos["categoría"]
        return nombres, filas, metadatos
    raise ValueError("El CSV está vacío.")


def _nombre_metadato(texto: str) -> str:
    return texto.split(",", 1)[0].split(";", 1)[0].strip(' \t\r\n":').casefold()


def _es_metadato_inicial(texto: str) -> bool:
    campo = texto.split(",", 1)[0].split(";", 1)[0].strip().strip('"').casefold()
    return _nombre_metadato(texto) in METADATOS_INICIALES or campo == "categoría:"


def _detectar_separador(cabecera: str) -> str:
    try:
        return csv.Sniffer().sniff(cabecera, delimiters=";,").delimiter
    except csv.Error:
        return ";"


def _convertir_fechas(textos: pd.Series) -> pd.Series:
    meses = textos.str.casefold().str.extract(r"^([a-z]{3})/(\d{2}|\d{4})$")
    anios = meses[1].where(meses[1].str.len().eq(4), "20" + meses[1])
    periodos = anios + "-" + meses[0].map(MESES).astype("string") + "-01"
    locales = textos.str.extract(r"^(\d{1,2})/(\d{1,2})/(\d{4})($|[ T].*)$")
    fechas_iso = (
        locales[2]
        + "-"
        + locales[1].str.zfill(2)
        + "-"
        + locales[0].str.zfill(2)
        + locales[3]
    )
    fechas = pd.to_datetime(
        periodos.fillna(fechas_iso).fillna(textos),
        format="ISO8601",
        errors="coerce",
        utc=True,
    )
    return fechas.dt.tz_localize(None)
