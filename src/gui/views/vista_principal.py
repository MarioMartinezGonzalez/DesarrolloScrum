from io import StringIO
from pathlib import Path

from flask import Flask, render_template, request

from data.carga_csv import COLUMNAS_DEMANDA, COLUMNAS_FECHA, cargar_csv, leer_tabla_csv

from .graficas import numero_csv, preparar_grafica

LIMITE_CSV = 8 * 1024 * 1024
FILAS_VISTA_PREVIA = 50


def crear_aplicacion() -> Flask:
    """Devuelve la aplicación web local para abrir y explorar CSV."""
    app = Flask(__name__)
    app.config.update(
        MAX_CONTENT_LENGTH=LIMITE_CSV, TRUSTED_HOSTS=["127.0.0.1", "localhost"]
    )
    app.add_template_filter(_formato_celda, "formato_celda")

    @app.get("/")
    def inicio():
        return render_template("visor.html", resumen=None)

    @app.post("/")
    def abrir_csv():
        archivo = request.files.get("archivo")
        nombre = (
            (archivo.filename or "").replace("\\", "/").rsplit("/", 1)[-1]
            if archivo
            else ""
        )
        if not nombre or Path(nombre).suffix.lower() != ".csv":
            return render_template(
                "visor.html", resumen=None, error="Selecciona un archivo CSV."
            ), 400
        try:
            resumen = _resumir_csv(nombre, archivo.read().decode("utf-8-sig"))
        except UnicodeDecodeError:
            return render_template(
                "visor.html",
                resumen=None,
                error="Guarda el CSV en UTF-8 e inténtalo de nuevo.",
            ), 400
        except ValueError as error:
            return render_template("visor.html", resumen=None, error=str(error)), 400
        return render_template("visor.html", resumen=resumen)

    @app.errorhandler(413)
    def archivo_grande(_):
        return render_template(
            "visor.html", resumen=None, error="El CSV supera el límite de 8 MB."
        ), 413

    return app


def _resumir_csv(nombre: str, texto: str) -> dict:
    flujo = StringIO(texto, newline="")
    cabecera, filas, metadatos = leer_tabla_csv(flujo)
    nombres = {campo.casefold() for campo in cabecera}
    unidad = metadatos.get("magnitud") or metadatos.get("magnitudes", "")
    periodo = ""
    descartadas = 0
    if nombres & COLUMNAS_FECHA and nombres & COLUMNAS_DEMANDA:
        flujo.seek(0)
        datos = cargar_csv(flujo)
        descartadas = len(filas) - len(datos)
        fechas = datos["fecha"]
        periodo = f"{fechas.min():%d/%m/%Y} – {fechas.max():%d/%m/%Y}"
        cabecera = ["Fecha", "Demanda"]
        filas = list(zip(fechas.dt.strftime("%Y-%m-%d"), datos["demanda"]))

    grafica, columnas_numericas = preparar_grafica(cabecera, filas)

    return {
        "titulo": metadatos.get("título") or Path(nombre).stem,
        "archivo": nombre,
        "periodo": periodo
        or (str(filas[0][0]) if len(filas) == 1 else f"{filas[0][0]} – {filas[-1][0]}"),
        "es_periodo": bool(periodo)
        or all(len(str(fila[0])) == 4 and str(fila[0]).isdecimal() for fila in filas),
        "unidad": unidad,
        "registros": len(filas),
        "descartadas": descartadas,
        "faltantes": sum(not str(celda).strip() for fila in filas for celda in fila),
        "cabecera": cabecera,
        "columnas_numericas": columnas_numericas,
        "filas": filas[:FILAS_VISTA_PREVIA],
        "grafica": grafica,
    }


def _formato_celda(celda: str | float) -> str:
    valor = numero_csv(celda)
    if valor is None:
        return str(celda)
    return f"{valor:,.6f}".rstrip("0").rstrip(".").translate(str.maketrans(",.", ".,"))
