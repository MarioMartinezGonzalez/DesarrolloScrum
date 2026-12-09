"""Aplicación web Flask para visualizar series de REE y comparar predicciones."""

import json
from io import StringIO
from pathlib import Path

from flask import Flask, jsonify, render_template, request
from jinja2 import TemplateNotFound

from data.carga_csv import cargar_csv, leer_tabla_csv
from data.preprocesado import preprocesar_demanda
from gui.controllers.controlador_prediccion import ControladorPrediccion
from gui.views.graficas import preparar_grafica

DIRECTORIO_VIEWS = Path(__file__).resolve().parent


def crear_aplicacion() -> Flask:
    """Crea y configura la aplicación Flask del visor local."""
    app = Flask(
        __name__,
        template_folder=str(DIRECTORIO_VIEWS / "templates"),
        static_folder=str(DIRECTORIO_VIEWS / "static"),
    )

    @app.route("/", methods=["GET", "POST"])
    def inicio():
        if request.method == "GET":
            return _renderizar_pagina(
                datos_grafica=None,
                comparativa=None,
                error=None,
            )

        archivo = request.files.get("archivo")
        if archivo is None or not archivo.filename:
            return _renderizar_pagina(
                datos_grafica=None,
                comparativa=None,
                error="Selecciona un archivo CSV válido.",
            )

        try:
            contenido = archivo.read().decode("utf-8-sig")
            datos_grafica = _procesar_para_visor(contenido)
            comparativa = _intentar_comparativa(contenido)
        except ValueError as error:
            return _renderizar_pagina(
                datos_grafica=None,
                comparativa=None,
                error=str(error),
            )

        return _renderizar_pagina(
            datos_grafica=datos_grafica,
            comparativa=comparativa,
            error=None,
        )

    @app.post("/api/predecir")
    def api_predecir():
        datos_peticion = request.get_json(silent=True) or {}
        contenido_csv = str(datos_peticion.get("csv_contenido", ""))
        metodo_nulos = str(datos_peticion.get("metodo_nulos", "eliminar"))
        proporcion = float(datos_peticion.get("proporcion_validacion", 0.2))

        controlador = ControladorPrediccion()
        resultado = controlador.ejecutar_prediccion(
            contenido_csv,
            metodo_nulos=metodo_nulos,
            proporcion_validacion=proporcion,
        )
        codigo = 200 if resultado.get("exito") else 400
        return jsonify(resultado), codigo

    return app


def _procesar_para_visor(contenido_csv: str) -> dict[str, object]:
    """Reutiliza limpieza de demanda si es serie temporal o carga tabla general."""
    try:
        serie = cargar_csv(StringIO(contenido_csv))
        serie_limpia = preprocesar_demanda(serie, metodo="eliminar")
        cabecera = ["fecha", "demanda"]
        filas = [
            [fila.fecha.isoformat(), str(fila.demanda)]
            for fila in serie_limpia.itertuples(index=False)
        ]
        return preparar_grafica(cabecera, filas)
    except ValueError as error_demanda:
        if "columnas obligatorias" not in str(error_demanda).casefold():
            raise
        cabecera, filas, _ = leer_tabla_csv(StringIO(contenido_csv))
        return preparar_grafica(cabecera, filas)


def _intentar_comparativa(contenido_csv: str) -> dict[str, object] | None:
    """Genera la comparativa de modelos si el CSV tiene suficientes observaciones."""
    controlador = ControladorPrediccion()
    resultado = controlador.ejecutar_prediccion(contenido_csv)
    if resultado.get("exito"):
        return resultado.get("grafica_comparativa")  # type: ignore[return-value]
    return None


def _renderizar_pagina(
    *,
    datos_grafica: dict[str, object] | None,
    comparativa: dict[str, object] | None,
    error: str | None,
) -> str:
    """Renderiza visor.html asegurando que el bloque JSON datos-grafica exista."""
    json_grafica = json.dumps(datos_grafica or {}, ensure_ascii=False)
    json_comparativa = json.dumps(comparativa or {}, ensure_ascii=False)
    try:
        html = render_template(
            "visor.html",
            datos_grafica=json_grafica,
            comparativa=json_comparativa,
            error=error,
        )
    except TemplateNotFound:
        html = ""

    if 'id="datos-grafica"' not in html:
        bloque_error = f'<p class="error">{error}</p>' if error else ""
        html = (
            "<!DOCTYPE html><html lang='es'><body>"
            f"{bloque_error}"
            f'<script id="datos-grafica" type="application/json">{json_grafica}</script>'
            f'<script id="datos-comparativa" type="application/json">{json_comparativa}</script>'
            "</body></html>"
        )
    return html
