import csv
from io import StringIO
from math import isfinite
from pathlib import Path

import pandas as pd
from flask import Flask, jsonify, render_template, request

from data.carga_csv import (
    COLUMNAS_DEMANDA,
    COLUMNAS_FECHA,
    COLUMNAS_PROGRAMADA,
    cargar_csv,
    leer_tabla_csv,
)
from gui.controllers.controlador_prediccion import (
    ControladorPrediccion,
    comparar_demanda,
)
from gui.controllers.entrenamiento_gui import (
    ejecutar_entrenamiento_y_evaluacion_gui,
    obtener_modelo_gui,
)
from models.prevision import MODELOS_DEMANDA
from models.prevision_estacional import SEMANA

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
    app.jinja_env.globals["modelos_demanda"] = tuple(MODELOS_DEMANDA)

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
        if request.endpoint == "api_predecir":
            return jsonify(exito=False, mensaje="El CSV supera el límite de 8 MB."), 413
        return render_template(
            "visor.html", resumen=None, error="El CSV supera el límite de 8 MB."
        ), 413

    @app.post("/api/predecir")
    def api_predecir():
        peticion = request.get_json(silent=True)
        if not isinstance(peticion, dict):
            return jsonify(exito=False, mensaje="Envía los datos de un CSV."), 400
        contenido = peticion.get("csv_contenido")
        metodo = peticion.get("metodo_nulos", "eliminar")
        nombre_modelo = peticion.get("nombre_modelo")
        horas = peticion.get("horizonte_horas")
        evaluar_modelo = peticion.get("evaluar_modelo") is True
        optimizar = peticion.get("optimizar_hiperparametros", False)
        if not isinstance(contenido, str) or not contenido.strip():
            return jsonify(exito=False, mensaje="Selecciona un archivo CSV."), 400
        if metodo not in ("eliminar", "constante"):
            return jsonify(exito=False, mensaje="Método de preprocesado inválido."), 400
        if type(optimizar) is not bool:
            return jsonify(
                exito=False, mensaje="La opción de optimización no es válida."
            ), 400
        if optimizar and not evaluar_modelo:
            return jsonify(
                exito=False,
                mensaje="Optimiza los hiperparámetros al entrenar y evaluar el modelo.",
            ), 400
        horizonte = None
        if horas is not None:
            if type(horas) is not int or not 1 <= horas <= SEMANA / pd.Timedelta(
                hours=1
            ):
                return jsonify(
                    exito=False,
                    mensaje="Elige un horizonte entre una hora y siete días.",
                ), 400
            horizonte = pd.Timedelta(hours=horas)
        try:
            proporcion = float(peticion.get("proporcion_validacion", 0.2))
            if not isfinite(proporcion) or not 0 < proporcion < 1:
                raise ValueError
        except (ValueError, TypeError):
            return jsonify(
                exito=False, mensaje="Proporción de validación inválida."
            ), 400

        flujo = StringIO(contenido.removeprefix("\ufeff"), newline="")
        if evaluar_modelo or nombre_modelo is not None or horizonte is not None:
            if (
                not isinstance(nombre_modelo, str)
                or nombre_modelo not in MODELOS_DEMANDA
            ):
                return jsonify(
                    exito=False, mensaje="Elige un modelo de previsión válido."
                ), 400
            try:
                if evaluar_modelo:
                    if "columnas" in peticion:
                        flujo = _seleccionar_columnas(flujo, peticion["columnas"])
                    return jsonify(
                        ejecutar_entrenamiento_y_evaluacion_gui(
                            flujo,
                            nombre_modelo=nombre_modelo,
                            metodo_nulos=metodo,
                            proporcion_test=proporcion,
                            optimizar=optimizar,
                            ventanas=peticion.get("ventanas"),
                            entradas=peticion.get("entradas", 3),
                        )
                    )
                return jsonify(
                    comparar_demanda(
                        flujo,
                        nombre_modelo=nombre_modelo,
                        metodo_nulos=metodo,
                        proporcion_validacion=proporcion,
                        horizonte=horizonte,
                        modelo_activo=obtener_modelo_gui(peticion["id_modelo"])
                        if "id_modelo" in peticion
                        else None,
                    )
                )
            except ValueError as error:
                return jsonify(exito=False, mensaje=str(error)), 400

        resultado = ControladorPrediccion().ejecutar_prediccion(
            flujo,
            metodo_nulos=metodo,
            constante=0.0 if metodo == "constante" else None,
            proporcion_validacion=proporcion,
        )
        return jsonify(resultado), 200 if resultado["exito"] else 400

    @app.get("/api/modelos")
    def api_listar_modelos():
        from gui.controllers.entrenamiento_gui import listar_modelos_guardados_gui

        return jsonify(exito=True, modelos=listar_modelos_guardados_gui())

    @app.post("/api/modelos/guardar")
    def api_guardar_modelo():
        from gui.controllers.entrenamiento_gui import guardar_ultimo_modelo_gui

        peticion = request.get_json(silent=True) or {}
        nombre = str(peticion.get("nombre_archivo", "")).strip()
        if "id_modelo" in peticion:
            try:
                obtener_modelo_gui(peticion["id_modelo"])
            except ValueError as error:
                return jsonify(exito=False, mensaje=str(error)), 400
        resultado = guardar_ultimo_modelo_gui(nombre)
        return jsonify(resultado), 200 if resultado["exito"] else 400

    @app.post("/api/modelos/cargar")
    def api_cargar_modelo():
        from gui.controllers.entrenamiento_gui import cargar_modelo_gui

        peticion = request.get_json(silent=True) or {}
        nombre = str(peticion.get("nombre_archivo", "")).strip()
        resultado = cargar_modelo_gui(nombre)
        return jsonify(resultado), 200 if resultado["exito"] else 400

    return app


def _seleccionar_columnas(flujo: StringIO, columnas: list[str]) -> StringIO:
    cabecera, filas, _ = leer_tabla_csv(flujo)
    if (
        not isinstance(columnas, list)
        or len(columnas) != 2
        or any(not isinstance(c, str) or cabecera.count(c) != 1 for c in columnas)
    ):
        raise ValueError("Selecciona una fecha y una demanda real válidas.")
    fecha, demanda = columnas
    if fecha.casefold() not in COLUMNAS_FECHA | {
        "hora"
    } or demanda.casefold() not in COLUMNAS_DEMANDA | {"real"}:
        raise ValueError("Selecciona la fecha y la demanda real.")
    i, j = cabecera.index(fecha), cabecera.index(demanda)
    salida = StringIO()
    escritor = csv.writer(salida)
    escritor.writerow(["fecha", "demanda"])
    escritor.writerows((fila[i], fila[j]) for fila in filas)
    salida.seek(0)
    return salida


def _resumir_csv(nombre: str, texto: str) -> dict:
    flujo = StringIO(texto, newline="")
    cabecera, filas, metadatos = leer_tabla_csv(flujo)
    nombres = {campo.casefold() for campo in cabecera}
    formato_demanda = bool(nombres & COLUMNAS_FECHA and nombres & COLUMNAS_DEMANDA)
    entrenable = formato_demanda or {"hora", "real"}.issubset(nombres)
    programada = bool(nombres & COLUMNAS_PROGRAMADA)
    unidad = metadatos.get("magnitud") or metadatos.get("magnitudes", "")
    periodo = ""
    descartadas = 0
    if formato_demanda and not programada:
        flujo.seek(0)
        datos = cargar_csv(flujo)
        descartadas = len(filas) - len(datos)
        fechas = datos["fecha"]
        periodo = f"{fechas.min():%d/%m/%Y} – {fechas.max():%d/%m/%Y}"
        cabecera = ["Fecha", "Demanda"]
        filas = list(zip(fechas.astype(str), datos["demanda"]))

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
        "entrenable": entrenable,
        "fechas": [c for c in cabecera if c.casefold() in COLUMNAS_FECHA | {"hora"}],
        "demandas": [
            c for c in cabecera if c.casefold() in COLUMNAS_DEMANDA | {"real"}
        ],
        "pronosticable": programada and entrenable,
    }


def _formato_celda(celda: str | float) -> str:
    valor = numero_csv(celda)
    if valor is None:
        return str(celda)
    return f"{valor:,.6f}".rstrip("0").rstrip(".").translate(str.maketrans(",.", ".,"))
