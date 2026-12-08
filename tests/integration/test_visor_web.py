import json
import threading
from urllib.request import Request, urlopen

import pytest

from gui.controllers.controlador_prediccion import ControladorPrediccion
from gui.views.vista_principal import crear_servidor

CSV_VALIDO = (
    "fecha;demanda\n"
    "2026-01-01;20000\n"
    "2026-01-02;20500\n"
    "2026-01-03;21000\n"
    "2026-01-04;21200\n"
    "2026-01-05;21800\n"
    "2026-01-06;22000\n"
    "2026-01-07;22300\n"
)


@pytest.mark.integration
class TestIntegracionGraficaComparativa:
    """Verifica el flujo completo controlador -> servidor web -> payload de gráfica."""

    def test_controlador_devuelve_grafica_comparativa(self):
        controlador = ControladorPrediccion()
        resultado = controlador.ejecutar_prediccion(CSV_VALIDO)

        assert resultado["estado"] == "ok"
        assert "grafica_comparativa" in resultado
        grafica = resultado["grafica_comparativa"]
        assert len(grafica["series"]) == 4
        assert grafica["modelos_comparados"] == [
            "Bosque aleatorio",
            "Regresión Ridge",
        ]

    def test_endpoint_predecir_devuelve_json_con_grafica(self):
        servidor = crear_servidor(host="127.0.0.1", puerto=0)
        puerto = servidor.server_address[1]
        hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
        hilo.start()

        try:
            cuerpo = json.dumps({"csv_contenido": CSV_VALIDO}).encode("utf-8")
            peticion = Request(
                f"http://127.0.0.1:{puerto}/api/predecir",
                data=cuerpo,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(peticion, timeout=5) as respuesta:
                assert respuesta.status == 200
                datos = json.loads(respuesta.read().decode("utf-8"))

            assert datos["estado"] == "ok"
            assert "grafica_comparativa" in datos
            assert len(datos["grafica_comparativa"]["series"]) == 4
        finally:
            servidor.shutdown()
            servidor.server_close()
