import json
import re
from io import BytesIO
from pathlib import Path
from statistics import mean

import pytest

from gui.controllers.controlador_prediccion import ControladorPrediccion
from gui.views.vista_principal import crear_aplicacion

RAIZ = Path(__file__).resolve().parents[2]
DEMANDA_MENSUAL = (
    RAIZ / "data/Demanda/evolucion_demanda" / "Evolucion mensual de la demanda bc.csv"
)

CSV_COMPARATIVA = (
    "fecha;demanda\n"
    "2026-01-01;20000\n"
    "2026-01-02;20500\n"
    "2026-01-03;21000\n"
    "2026-01-04;21200\n"
    "2026-01-05;21800\n"
    "2026-01-06;22000\n"
    "2026-01-07;22300\n"
    "2026-01-08;22100\n"
    "2026-01-09;22600\n"
    "2026-01-10;22900\n"
    "2026-01-11;23100\n"
    "2026-01-12;23400\n"
)


@pytest.fixture
def cliente():
    return crear_aplicacion().test_client()


@pytest.mark.integration
def test_inicio_sin_archivo_precargado(cliente):
    respuesta = cliente.get("/")
    assert respuesta.status_code == 200
    assert b'id="carga"' in respuesta.data
    assert b'id="vista-previa"' in respuesta.data
    assert b'id="btn-predecir"' in respuesta.data


@pytest.mark.integration
def test_abre_la_serie_mensual_de_ree(cliente):
    with DEMANDA_MENSUAL.open("rb") as archivo:
        respuesta = cliente.post("/", data={"archivo": (archivo, DEMANDA_MENSUAL.name)})
    assert respuesta.status_code == 200
    pagina = respuesta.get_data(as_text=True)
    coincidencia = re.search(r'id="datos-grafica"[^>]*>(.*?)</script>', pagina)
    assert coincidencia is not None
    grafica = json.loads(coincidencia.group(1))
    assert grafica["series"]
    assert "Vista previa de los datos" in pagina
    assert 'id="grafica"' in pagina


@pytest.mark.integration
def test_indica_error_en_un_csv_mal_formado(cliente):
    archivo = BytesIO(b"fecha;demanda\n2025-01-01;50;60\n")
    respuesta = cliente.post("/", data={"archivo": (archivo, "demanda.csv")})
    assert respuesta.status_code == 400
    assert "línea 2" in respuesta.get_data(as_text=True).casefold()


@pytest.mark.integration
def test_abre_todos_los_csv_del_repositorio(cliente):
    rutas = sorted((RAIZ / "data").rglob("*.csv"))
    assert rutas
    for ruta in rutas:
        with ruta.open("rb") as archivo:
            respuesta = cliente.post("/", data={"archivo": (archivo, ruta.name)})
        assert respuesta.status_code == 200, ruta.name
        assert b'id="observaciones"' in respuesta.data, ruta.name


@pytest.mark.integration
def test_controlador_devuelve_grafica_comparativa():
    controlador = ControladorPrediccion()
    resultado = controlador.ejecutar_prediccion(CSV_COMPARATIVA)

    assert resultado["exito"] is True
    assert "grafica_comparativa" in resultado
    grafica = resultado["grafica_comparativa"]
    assert len(grafica["series"]) == 4
    assert grafica["modelos_comparados"] == [
        "Bosque aleatorio",
        "Regresión Ridge",
    ]


@pytest.mark.integration
def test_endpoint_predecir_devuelve_json_con_grafica(cliente):
    respuesta = cliente.post("/api/predecir", json={"csv_contenido": CSV_COMPARATIVA})
    assert respuesta.status_code == 200
    datos = respuesta.get_json()
    assert datos["exito"] is True
    assert "grafica_comparativa" in datos
    assert len(datos["grafica_comparativa"]["series"]) == 4
    assert datos["total_entrenamiento"] + datos["total_validacion"] == 9
    reales = datos["serie_comparativa"]["real"]
    for modelo, pronostico in datos["predicciones"].items():
        mae = mean(abs(real - predicho) for real, predicho in zip(reales, pronostico))
        assert datos["metricas"][modelo]["MAE"] == pytest.approx(round(mae, 4))


@pytest.mark.integration
def test_endpoint_rellena_nulos_y_devuelve_errores_controlados(cliente):
    csv = CSV_COMPARATIVA.replace("2026-01-02;20500", "2026-01-02;")
    peticion = {"csv_contenido": csv, "metodo_nulos": "constante"}
    respuesta = cliente.post("/api/predecir", json=peticion)
    assert respuesta.status_code == 200
    datos = respuesta.get_json()
    assert datos["total_entrenamiento"] + datos["total_validacion"] == 9

    peticion["proporcion_validacion"] = "inválida"
    respuesta = cliente.post("/api/predecir", json=peticion)
    assert respuesta.status_code == 400
    assert respuesta.get_json()["exito"] is False


@pytest.mark.integration
@pytest.mark.parametrize("modelo", ["Bosque aleatorio", "Regresión Ridge"])
def test_compara_real_programada_y_prevision_en_toda_la_ventana(cliente, modelo):
    lineas = [
        f"2026-01-{dia:02d} 01:05,{'' if dia == 11 else 19000 + 100 * dia},"
        f"99999,{21000 + 50 * dia}"
        for dia in range(1, 13)
    ]
    csv = "\n".join(["Hora,Real,Prevista,Programada", *lineas])
    vista = cliente.post("/", data={"archivo": (BytesIO(csv.encode()), "campus.csv")})
    assert vista.status_code == 200
    assert vista.data.count(b"data-serie-demanda=") == 4
    assert b"data-pronosticable" in vista.data

    peticion = {
        "csv_contenido": csv,
        "nombre_modelo": modelo,
        "proporcion_validacion": 0.25,
    }
    respuesta = cliente.post("/api/predecir", json=peticion)
    assert respuesta.status_code == 200
    datos = respuesta.get_json()
    assert datos["modelo"] == modelo
    assert (datos["total_entrenamiento"], datos["total_validacion"]) == (9, 3)
    series = datos["series_demanda"]
    assert series["fechas"] == [f"2026-01-{dia}T01:05:00" for dia in range(10, 13)]
    assert series["real"] == [20000, None, 20200]
    assert series["programada"] == [21500, 21550, 21600]
    assert len(series["prevista"]) == 3
    assert datos["metricas"]["MAE"] == pytest.approx(
        mean(
            abs(real - prevista)
            for real, prevista in zip(series["real"], series["prevista"])
            if real is not None
        )
    )

    respuesta = cliente.post(
        "/api/predecir",
        json={**peticion, "csv_contenido": csv.replace(",20000,", ",40000,")},
    )
    assert respuesta.status_code == 200
    assert respuesta.get_json()["series_demanda"]["prevista"] == series["prevista"]


@pytest.mark.integration
def test_comparacion_requiere_modelo_valido_y_demanda_programada(cliente):
    respuesta = cliente.post(
        "/api/predecir",
        json={"csv_contenido": CSV_COMPARATIVA, "nombre_modelo": "Otro"},
    )
    assert respuesta.status_code == 400
    assert "modelo" in respuesta.get_json()["mensaje"]

    respuesta = cliente.post(
        "/api/predecir",
        json={"csv_contenido": CSV_COMPARATIVA, "nombre_modelo": "Regresión Ridge"},
    )
    assert respuesta.status_code == 400
    assert "programada" in respuesta.get_json()["mensaje"]
