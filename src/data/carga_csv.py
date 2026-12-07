import csv
from math import isfinite
from pathlib import Path
from typing import TextIO

import pandas as pd

COLUMNAS_FECHA = {"fecha", "meses", "año"}
COLUMNAS_DEMANDA = {"demanda", "demanda (gwh)"}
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
    ruta: str | Path, *, demanda_maxima: float | None = None
) -> pd.DataFrame:
    """Lee y limpia un CSV de demanda en UTF-8 separado por coma o punto y coma.

    La cabecera debe incluir ``fecha`` (o ``Meses``/``Año``) y ``demanda``
    (o ``Demanda (GWh)``). Admite fechas ISO, día/mes/año y meses como ``Ene/24``.
    ``ruta`` indica el fichero de entrada. ``demanda_maxima`` fija un límite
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

    try:
        with Path(ruta).open(encoding="utf-8-sig", newline="") as archivo:
            filas = _leer_filas(archivo)
    except (csv.Error, UnicodeDecodeError) as error:
        raise ValueError(f"El fichero no es un CSV válido en UTF-8: {ruta}") from error

    datos = pd.DataFrame(filas, columns=["fecha", "demanda"], dtype="string")
    datos["fecha"] = _convertir_fechas(datos["fecha"].str.strip())
    valores = datos["demanda"].str.strip().str.replace(",", ".", regex=False)
    datos["demanda"] = pd.to_numeric(valores, errors="coerce").astype("float64")

    validas = datos["fecha"].notna() & datos["demanda"].ge(0)
    if demanda_maxima is None:
        validas &= datos["demanda"].lt(float("inf"))
    else:
        validas &= datos["demanda"].le(demanda_maxima)

    limpios = datos.loc[validas].reset_index(drop=True)
    if limpios.empty:
        raise ValueError("El CSV no contiene filas válidas de fecha y demanda.")
    return limpios


def _leer_filas(archivo: TextIO) -> list[tuple[str, str]]:
    exportacion_ree = False
    for numero, linea in enumerate(archivo, start=1):
        if not linea.strip():
            continue
        if _nombre_metadato(linea) in METADATOS_INICIALES:
            exportacion_ree = True
            continue

        for separador in (";", ","):
            try:
                cabecera = next(csv.reader([linea], delimiter=separador, strict=True))
            except csv.Error:
                continue

            nombres = [campo.strip().casefold() for campo in cabecera]
            fechas = [i for i, nombre in enumerate(nombres) if nombre in COLUMNAS_FECHA]
            demandas = [
                i for i, nombre in enumerate(nombres) if nombre in COLUMNAS_DEMANDA
            ]
            if fechas and demandas:
                if len(fechas) != 1 or len(demandas) != 1:
                    raise ValueError(
                        "Las columnas de fecha y demanda deben ser únicas."
                    )
                return _leer_tabla(
                    archivo,
                    separador,
                    numero,
                    len(cabecera),
                    (fechas[0], demandas[0]),
                    exportacion_ree=exportacion_ree,
                )
        break

    raise ValueError("Faltan las columnas obligatorias de fecha y demanda.")


def _leer_tabla(
    archivo: TextIO,
    separador: str,
    numero_cabecera: int,
    numero_columnas: int,
    columnas: tuple[int, int],
    *,
    exportacion_ree: bool,
) -> list[tuple[str, str]]:
    lector = csv.reader(archivo, delimiter=separador, strict=True)
    fecha, demanda = columnas
    filas = []
    for fila in lector:
        if not any(campo.strip(" ,\t") for campo in fila):
            continue
        if exportacion_ree and _nombre_metadato(fila[0]) in METADATOS_FINALES:
            break
        if len(fila) != numero_columnas:
            linea = numero_cabecera + lector.line_num
            raise ValueError(f"Número incorrecto de columnas en la línea {linea}.")
        filas.append((fila[fecha], fila[demanda]))
    return filas


def _nombre_metadato(texto: str) -> str:
    return texto.split(",", 1)[0].split(";", 1)[0].strip(' \t\r\n":').casefold()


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
