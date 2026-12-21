import json
import re
from datetime import datetime, timedelta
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
    html = respuesta.get_data(as_text=True)
    selector = re.search(r'<select id="select-modelo">(.*?)</select>', html, re.DOTALL)
    assert selector is not None
    assert re.findall(r"<option>(.*?)</option>", selector.group(1)) == [
        "Regresión lineal",
        "Random Forest",
    ]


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
def test_exige_un_archivo_con_extension_csv(cliente):
    respuesta = cliente.post("/", data={})
    otra = cliente.post("/", data={"archivo": (BytesIO(b"a;b\n1;2\n"), "serie.txt")})

    assert respuesta.status_code == 400
    assert "Selecciona un archivo CSV" in respuesta.get_data(as_text=True)
    assert otra.status_code == 400


@pytest.mark.integration
def test_exige_que_el_archivo_este_en_utf8(cliente):
    archivo = BytesIO(b"fecha;demanda\n2025-01-01;\xff\n")
    respuesta = cliente.post("/", data={"archivo": (archivo, "demanda.csv")})

    assert respuesta.status_code == 400
    assert "UTF-8" in respuesta.get_data(as_text=True)


@pytest.mark.integration
def test_avisa_cuando_el_archivo_supera_el_limite():
    aplicacion = crear_aplicacion()
    aplicacion.config["MAX_CONTENT_LENGTH"] = 16
    cliente = aplicacion.test_client()

    respuesta = cliente.post(
        "/", data={"archivo": (BytesIO(b"x" * 128), "demanda.csv")}
    )

    assert respuesta.status_code == 413
    assert "8 MB" in respuesta.get_data(as_text=True)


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
        "Regresión lineal",
        "Random Forest",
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
@pytest.mark.parametrize("modelo", ["Random Forest", "Regresión lineal"])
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
    assert datos["metricas"]["MAPE"] == pytest.approx(
        100
        * mean(
            abs(real - prevista) / real
            for real, prevista in zip(series["real"], series["prevista"])
            if real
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
        json={"csv_contenido": CSV_COMPARATIVA, "nombre_modelo": "Regresión lineal"},
    )
    assert respuesta.status_code == 400
    assert "programada" in respuesta.get_json()["mensaje"]


@pytest.mark.integration
@pytest.mark.parametrize("nombre_modelo", ["Regresión lineal", "Random Forest"])
@pytest.mark.parametrize("horizonte", [1, 24, 96])
def test_horizonte_temporal_y_referencia_semanal_sin_datos_de_test(
    cliente, horizonte, nombre_modelo
):
    inicio = datetime(2026, 1, 1)
    pasos = 28 * 24
    filas = [
        f"{inicio + timedelta(hours=i):%Y-%m-%d %H:%M},{1000 + i},{1200 + i}"
        for i in range(pasos)
    ]
    csv = "\n".join(["Hora,Real,Programada", *filas])
    peticion = {"csv_contenido": csv, "horizonte_horas": horizonte}

    esperado = list(range(1000 + pasos - horizonte - 7 * 24, 1000 + pasos - 7 * 24))

    cuerpo = {**peticion, "nombre_modelo": nombre_modelo}
    estacional = cliente.post("/api/predecir", json=cuerpo)
    assert estacional.status_code == 200
    datos = estacional.get_json()
    assert datos["modelo"] == nombre_modelo
    assert datos["total_entrenamiento"] == pasos - horizonte
    assert datos["total_validacion"] == horizonte
    assert datos["series_demanda"]["referencia_semanal"] == esperado
    assert datos["metricas_referencia"]["MAE"] == 7 * 24
    assert len(datos["series_demanda"]["prevista"]) == horizonte
    assert datos["metricas"]["MAE"] < datos["metricas_referencia"]["MAE"]

    alteradas = [
        fila if i < pasos - horizonte else fila.replace(f",{1000 + i},", ",99999,")
        for i, fila in enumerate(filas)
    ]
    cambiado = cliente.post(
        "/api/predecir",
        json={
            **cuerpo,
            "csv_contenido": "\n".join(["Hora,Real,Programada", *alteradas]),
        },
    )
    assert cambiado.status_code == 200
    assert (
        cambiado.get_json()["series_demanda"]["prevista"]
        == (datos["series_demanda"]["prevista"])
    )


@pytest.mark.integration
def test_rechaza_horizonte_fuera_de_rango(cliente):
    respuesta = cliente.post(
        "/api/predecir",
        json={
            "csv_contenido": CSV_COMPARATIVA,
            "nombre_modelo": "Regresión lineal",
            "horizonte_horas": 169,
        },
    )
    assert respuesta.status_code == 400
    assert "siete días" in respuesta.get_json()["mensaje"]


@pytest.mark.integration
def test_evaluacion_navegable_con_ficha_y_mape(cliente):
    inicio = datetime(2026, 1, 1)
    filas = [
        f"{inicio + timedelta(hours=i):%Y-%m-%d %H:%M},{1000 + i}" for i in range(40)
    ]
    csv = "\n".join(["Hora,Real", *filas])
    vista = cliente.post("/", data={"archivo": (BytesIO(csv.encode()), "demanda.csv")})
    assert vista.status_code == 200
    assert b"data-entrenable" in vista.data
    assert b'id="btn-entrenar"' in vista.data
    assert b'id="ficha-modelo"' in vista.data
    assert b"MAPE</th>" in vista.data

    respuesta = cliente.post(
        "/api/predecir",
        json={
            "csv_contenido": csv,
            "nombre_modelo": "Regresión lineal",
            "evaluar_modelo": True,
        },
    )
    assert respuesta.status_code == 200
    resultado = respuesta.get_json()
    grafica = resultado["grafica_modelo"]
    assert grafica["series"][0]["tipo"] == "puntos"
    assert grafica["series"][1]["tipo"] == "linea"
    assert grafica["ficha"]["variable"] == "Demanda real"
    assert resultado["metricas"]["MAPE"] == pytest.approx(0)


@pytest.mark.integration
def test_optimizacion_de_hiperparametros_desde_el_visor(cliente):
    inicio = datetime(2026, 1, 1)
    filas = [
        f"{inicio + timedelta(hours=i):%Y-%m-%d %H:%M},{1000 + i}" for i in range(40)
    ]
    csv = "\n".join(["Hora,Real", *filas])
    vista = cliente.post("/", data={"archivo": (BytesIO(csv.encode()), "demanda.csv")})
    assert vista.status_code == 200
    assert b'id="campo-optimizar"' in vista.data
    assert b'id="panel-optimizacion"' in vista.data

    peticion = {
        "csv_contenido": csv,
        "nombre_modelo": "Regresión lineal",
        "evaluar_modelo": True,
        "optimizar_hiperparametros": True,
    }
    respuesta = cliente.post("/api/predecir", json=peticion)
    assert respuesta.status_code == 200
    resultado = respuesta.get_json()
    optimizacion = resultado["optimizacion"]
    assert optimizacion["metodo"] == "grid_search"
    assert optimizacion["tipo_modelo"] == "regresion_lineal"
    assert optimizacion["combinaciones"] == 10
    assert optimizacion["mejores_hiperparametros"]
    assert optimizacion["rmse_test"] == pytest.approx(
        resultado["metricas"]["RMSE"], abs=0.001
    )
    assert (
        resultado["grafica_modelo"]["ficha"]["hiperparametros"]
        == optimizacion["mejores_hiperparametros"]
    )

    sin_optimizar = cliente.post(
        "/api/predecir", json={**peticion, "optimizar_hiperparametros": False}
    ).get_json()
    assert "optimizacion" not in sin_optimizar

    desactivada = cliente.post(
        "/api/predecir",
        json={**peticion, "evaluar_modelo": False, "horizonte_horas": 24},
    )
    assert desactivada.status_code == 400
    assert "Optimiza" in desactivada.get_json()["mensaje"]

    invalida = cliente.post(
        "/api/predecir", json={**peticion, "optimizar_hiperparametros": "sí"}
    )
    assert invalida.status_code == 400
    assert "optimización" in invalida.get_json()["mensaje"]


@pytest.mark.integration
def test_evaluacion_devuelve_error_sin_historial(cliente):
    respuesta = cliente.post(
        "/api/predecir",
        json={
            "csv_contenido": "Hora,Real\n2026-01-01,10\n",
            "nombre_modelo": "Regresión lineal",
            "evaluar_modelo": True,
        },
    )
    assert respuesta.status_code == 400
    assert "suficientes" in respuesta.get_json()["mensaje"]


@pytest.mark.integration
def test_incrementos_configurables_del_visor(cliente):
    inicio = datetime(2026, 1, 1)
    filas = [f"{inicio + timedelta(hours=i)},{100 + i}" for i in range(32)]
    peticion = {
        "csv_contenido": "\n".join(["Hora,Real", *filas]),
        "nombre_modelo": "Regresión lineal",
        "evaluar_modelo": True,
        "columnas": ["Hora", "Real"],
        "entradas": 2,
        "optimizar_hiperparametros": True,
        "ventanas": {"inicial": 15, "validacion": 5, "test": 5},
    }
    datos = cliente.post("/api/predecir", json=peticion).get_json()
    pasos = datos["optimizacion"]["incrementos"]
    assert [paso["entrenamiento"] for paso in pasos] == [15, 20]
    assert all(paso["test"] == paso["validacion"] == 5 for paso in pasos)
    peticion["ventanas"]["inicial"] = 25
    assert cliente.post("/api/predecir", json=peticion).status_code == 400


@pytest.mark.integration
def test_prevision_con_modelo_recuperado(cliente, tmp_path, monkeypatch):
    from gui.controllers import entrenamiento_gui

    monkeypatch.setattr(entrenamiento_gui, "DIRECTORIO_MODELOS_GUI", tmp_path)
    monkeypatch.setattr(entrenamiento_gui, "_ULTIMO_MODELO_GUI", {})
    muestra = RAIZ / "data/DatasetsCampusVirtual/Muestra_Prevision_Demanda.csv"
    datos = {"csv_contenido": muestra.read_text(), "nombre_modelo": "Regresión lineal"}
    inicial = cliente.post(
        "/api/predecir", json={**datos, "evaluar_modelo": True}
    ).get_json()
    archivo = {"nombre_archivo": "prueba.joblib"}
    assert cliente.post("/api/modelos/guardar", json=archivo).status_code == 200
    cargado = cliente.post("/api/modelos/cargar", json=archivo).get_json()
    modelo = entrenamiento_gui.obtener_modelo_gui(cargado["id_modelo"])
    monkeypatch.setattr(modelo, "predecir_siguiente", lambda historial: 12345.0)
    datos["horizonte_horas"] = 1
    datos["id_modelo"] = cargado["id_modelo"]
    resultado = cliente.post("/api/predecir", json=datos).get_json()
    assert resultado["series_demanda"]["prevista"] == [12345.0] * 12
    datos["id_modelo"] = inicial["id_modelo"]
    assert cliente.post("/api/predecir", json=datos).status_code == 400


@pytest.mark.integration
def test_modelo_activo_sigue_el_ciclo_diario_sin_leer_el_futuro(cliente, monkeypatch):
    from gui.controllers import entrenamiento_gui

    monkeypatch.setattr(entrenamiento_gui, "_ULTIMO_MODELO_GUI", {})
    inicio = datetime(2026, 1, 1)
    filas = ["Hora,Real,Programada"]
    for i in range(24 * 35):
        valor = 200 if 8 <= i % 24 < 20 else 100
        filas.append(f"{inicio + timedelta(hours=i)},{valor},120")
    datos = {"csv_contenido": "\n".join(filas), "nombre_modelo": "Regresión lineal"}
    inicial = cliente.post(
        "/api/predecir", json={**datos, "evaluar_modelo": True}
    ).get_json()
    modelo = entrenamiento_gui.obtener_modelo_gui(inicial["id_modelo"])
    monkeypatch.setattr(modelo, "predecir_siguiente", lambda historial: historial[-1])
    datos.update(id_modelo=inicial["id_modelo"], horizonte_horas=24)
    resultado = cliente.post("/api/predecir", json=datos).get_json()
    assert resultado["perfil_ajustado"]
    curva = resultado["series_demanda"]["prevista"]
    assert curva[14] > 190 and curva[-1] < 110
    for i in range(-24, 0):
        filas[i] = filas[i].split(",")[0] + ",9999,8888"
    datos["csv_contenido"] = "\n".join(filas)
    segunda = cliente.post("/api/predecir", json=datos).get_json()
    assert segunda["series_demanda"]["prevista"] == curva
