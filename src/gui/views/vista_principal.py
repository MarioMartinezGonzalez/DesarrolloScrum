"""Servidor HTTP ligero para servir la interfaz web y el endpoint de predicción."""

from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path

from gui.controllers.controlador_prediccion import ControladorPrediccion

DIRECTORIO_VIEWS = Path(__file__).resolve().parent
RUTA_HTML = DIRECTORIO_VIEWS / "templates" / "visor.html"
RUTA_JS = DIRECTORIO_VIEWS / "static" / "visor.js"
RUTA_CSS = DIRECTORIO_VIEWS / "static" / "visor.css"


class ManejadorVisorWeb(BaseHTTPRequestHandler):
    """Gestiona peticiones GET de activos estáticos y POST de predicción."""

    controlador = ControladorPrediccion()

    def do_GET(self) -> None:
        if self.path in ("/", "/index.html"):
            self._enviar_archivo(RUTA_HTML, "text/html; charset=utf-8")
        elif self.path == "/static/visor.js":
            self._enviar_archivo(RUTA_JS, "application/javascript; charset=utf-8")
        elif self.path == "/static/visor.css":
            self._enviar_archivo(RUTA_CSS, "text/css; charset=utf-8")
        else:
            self.send_error(HTTPStatus.NOT_FOUND, "Recurso no encontrado")

    def do_POST(self) -> None:
        if self.path != "/api/predecir":
            self.send_error(HTTPStatus.NOT_FOUND, "Endpoint no encontrado")
            return

        longitud = int(self.headers.get("Content-Length", "0"))
        cuerpo = self.rfile.read(longitud).decode("utf-8")

        try:
            datos_peticion = json.loads(cuerpo) if cuerpo else {}
            contenido_csv = datos_peticion.get("csv_contenido", "")
            metodo_nulos = datos_peticion.get("metodo_nulos", "eliminar")
            proporcion = float(datos_peticion.get("proporcion_validacion", 0.2))

            resultado = self.controlador.ejecutar_prediccion(
                contenido_csv,
                metodo_nulos=metodo_nulos,
                proporcion_validacion=proporcion,
            )
            self._enviar_json(HTTPStatus.OK, resultado)
        except (ValueError, RuntimeError, json.JSONDecodeError) as error:
            self._enviar_json(
                HTTPStatus.BAD_REQUEST,
                {"estado": "error", "mensaje": str(error)},
            )

    def _enviar_archivo(self, ruta: Path, tipo_contenido: str) -> None:
        if not ruta.exists():
            self.send_error(HTTPStatus.NOT_FOUND, f"No existe {ruta.name}")
            return
        contenido = ruta.read_bytes()
        self.send_response(HTTPStatus.OK)
        self.send_header("Content-Type", tipo_contenido)
        self.send_header("Content-Length", str(len(contenido)))
        self.end_headers()
        self.wfile.write(contenido)

    def _enviar_json(self, estado: HTTPStatus, payload: dict[str, object]) -> None:
        datos = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(estado)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def log_message(self, format: str, *args: object) -> None:
        """Silencia logs por consola durante ejecución y tests."""


def crear_servidor(host: str = "127.0.0.1", puerto: int = 8000) -> ThreadingHTTPServer:
    """Instancia el servidor web listo para arrancar."""
    return ThreadingHTTPServer((host, puerto), ManejadorVisorWeb)
