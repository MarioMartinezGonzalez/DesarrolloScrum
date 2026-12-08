import json
import threading
from urllib.request import Request, urlopen

from gui.controllers.controlador_prediccion import ControladorPrediccion
from gui.views.vista_principal import crear_servidor

RAIZ = Path(__file__).resolve().parents[2]
DEMANDA_MENSUAL = (
    RAIZ / "data/Demanda/evolucion_demanda" / "Evolucion mensual de la demanda bc.csv"
)
ALMACENAMIENTO = (
    RAIZ
    / "data/Almacenamiento/energia_de_almacenamiento"
    / "Evolucion anual de la energia electrica de almacenamiento nacional.csv"
)


@pytest.fixture
def cliente():
    return crear_aplicacion().test_client()


@pytest.mark.integration
def test_inicio_sin_archivo_precargado(cliente):
    respuesta = cliente.get("/")

    assert respuesta.status_code == 200
    pagina = respuesta.get_data(as_text=True)
    assert "<title>Series de energía</title>" in pagina
    assert "DesarrolloScrum" not in pagina
    assert "Ningún archivo abierto" in pagina
    assert "Abrir ejemplo" not in pagina
    assert 'id="grafica"' not in pagina


@pytest.mark.integration
def test_abre_la_serie_mensual_de_ree(cliente):
    with DEMANDA_MENSUAL.open("rb") as archivo:
        respuesta = cliente.post("/", data={"archivo": (archivo, DEMANDA_MENSUAL.name)})

    assert respuesta.status_code == 200
    pagina = respuesta.get_data(as_text=True)
    assert DEMANDA_MENSUAL.name in pagina
    assert "24" in pagina and "01/01/2024 – 01/12/2025" in pagina
    assert 'id="grafica"' in pagina


@pytest.mark.integration
def test_abre_el_csv_de_almacenamiento_con_sus_columnas(cliente):
    with ALMACENAMIENTO.open("rb") as archivo:
        respuesta = cliente.post("/", data={"archivo": (archivo, ALMACENAMIENTO.name)})

    assert respuesta.status_code == 200
    pagina = respuesta.get_data(as_text=True)
    assert "Turbinación bombeo" in pagina
    assert "Carga batería" in pagina
    assert "-1668462,312" in pagina
    assert "-1.668.462,312" in pagina
    assert "5 de 5 filas" in pagina
    assert "MW" in pagina


@pytest.mark.integration
def test_indica_error_en_un_csv_mal_formado(cliente):
    archivo = BytesIO(b"fecha;demanda\n2025-01-01;50;60\n")
    respuesta = cliente.post("/", data={"archivo": (archivo, "demanda.csv")})

    assert respuesta.status_code == 400
    assert "Número incorrecto de columnas" in respuesta.get_data(as_text=True)


@pytest.mark.integration
def test_reutiliza_la_limpieza_de_demanda(cliente):
    archivo = BytesIO(b"fecha;demanda\n2025-01-01;20\n2025-01-02;-10\n")
    respuesta = cliente.post("/", data={"archivo": (archivo, "demanda.csv")})

    assert respuesta.status_code == 200
    pagina = respuesta.get_data(as_text=True)
    assert "Filas descartadas" in pagina
    assert "1 de 1 filas" in pagina


@pytest.mark.integration
def test_abre_todos_los_csv_del_repositorio(cliente):
    rutas = sorted((RAIZ / "data").rglob("*.csv"))
    assert rutas
    fallos = []
    for ruta in rutas:
        with ruta.open("rb") as archivo:
            respuesta = cliente.post("/", data={"archivo": (archivo, ruta.name)})
        if respuesta.status_code != 200:
            fallos.append(ruta.name)
    assert not fallos


@pytest.mark.integration
@pytest.mark.parametrize(
    ("contenido", "tipo"),
    [
        (b"fecha;produccion\n2025-03-01;4\n2025-01-01;3\n", "linea"),
        (b"energia;2024;2025\nSolar;12;15\nEolica;9;14\n", "linea"),
        (b"Tecnologia;MW\nTurbina de vapor;2\nSolar fotovoltaica;3\n", "barras"),
        (b"potencia\n2\n5\n6\n7\n19\n", "caja"),
        (b"potencia\n2\n5\n6\n", "histograma"),
    ],
)
def test_elige_la_grafica_segun_la_estructura(cliente, contenido, tipo):
    respuesta = cliente.post("/", data={"archivo": (BytesIO(contenido), "serie.csv")})
    assert respuesta.status_code == 200
    pagina = respuesta.get_data(as_text=True)
    grafica = json.loads(
        re.search(r'id="datos-grafica">(.*?)</script>', pagina).group(1)
    )
    assert grafica["tipo"] == tipo
    if tipo == "linea":
        assert grafica["posiciones"] == sorted(grafica["posiciones"])
    if tipo == "caja":
        assert grafica["series"][0]["caja"]["mediana"] == pytest.approx(6)
        assert (
            sum(bloque["frecuencia"] for bloque in grafica["series"][0]["histograma"])
            == 5
        )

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
