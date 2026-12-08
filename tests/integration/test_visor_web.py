import json
import re
from io import BytesIO
from pathlib import Path

import pytest

from gui.views.vista_principal import crear_aplicacion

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
