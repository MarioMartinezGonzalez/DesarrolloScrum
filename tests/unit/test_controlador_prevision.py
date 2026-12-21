import pandas as pd
import pytest

from gui.controllers.controlador_prevision import (
    ControladorPrevision,
    ResultadoPrevision,
    formatear_metricas,
    interpretar_duracion,
    interpretar_ventana,
)


def _escribir_csv(ruta, dias: int = 400, nulo_en: int | None = None) -> None:
    fechas = pd.date_range("2025-01-01", periods=dias, freq="D")
    lineas = ["fecha;demanda"]
    for indice, fecha in enumerate(fechas):
        if indice == nulo_en:
            lineas.append(f"{fecha:%Y-%m-%d};")
        else:
            demanda = 100 + (indice % 7) * 5 + indice * 0.1
            lineas.append(f"{fecha:%Y-%m-%d};{demanda:.1f}")
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")


@pytest.mark.unit
def test_flujo_completo_devuelve_predicciones_y_metricas(tmp_path):
    ruta = tmp_path / "demanda.csv"
    _escribir_csv(ruta)

    controlador = ControladorPrevision()
    resumen = controlador.cargar(ruta)
    assert resumen.filas == 400
    assert resumen.nulos == 0
    assert controlador.preprocesar("eliminar") == 400

    resultado = controlador.ejecutar(
        interpretar_duracion("5 meses"), interpretar_duracion("1 mes")
    )

    assert set(resultado.predicciones) == {
        "Random Forest",
        "Regresión lineal",
    }
    assert len(resultado.test) == len(resultado.observadas)
    for serie in resultado.predicciones.values():
        assert serie.index.equals(resultado.observadas.index)
        assert serie.notna().all()
    for fases in resultado.metricas.values():
        assert set(fases) == {"Entrenamiento", "Test"}
        assert set(fases["Test"]) == {"MAE", "RMSE", "MAPE", "R2"}
        assert fases["Test"]["MAE"] >= 0


@pytest.mark.unit
def test_preprocesa_los_nulos_antes_de_ejecutar(tmp_path):
    ruta = tmp_path / "demanda.csv"
    _escribir_csv(ruta, dias=60, nulo_en=5)

    controlador = ControladorPrevision()
    assert controlador.cargar(ruta).nulos == 1

    filas = controlador.preprocesar("media", ventana=interpretar_ventana("7 días"))

    assert filas == 60


@pytest.mark.unit
def test_exige_cargar_el_csv_antes_de_cada_paso():
    controlador = ControladorPrevision()

    with pytest.raises(RuntimeError):
        controlador.preprocesar("eliminar")
    with pytest.raises(RuntimeError):
        controlador.ejecutar(
            interpretar_duracion("1 mes"), interpretar_duracion("1 mes")
        )


@pytest.mark.unit
def test_rechaza_extensiones_y_duraciones_invalidas(tmp_path):
    ruta = tmp_path / "demanda.txt"
    ruta.write_text("fecha;demanda\n2025-01-01;10\n", encoding="utf-8")

    with pytest.raises(ValueError):
        ControladorPrevision().cargar(ruta)
    with pytest.raises(ValueError):
        interpretar_duracion("doce meses")
    with pytest.raises(ValueError):
        interpretar_ventana("1 mes")


@pytest.mark.unit
def test_rechaza_csv_vacios_o_con_fechas_repetidas(tmp_path):
    vacio = tmp_path / "vacio.csv"
    vacio.write_text("fecha;demanda\n", encoding="utf-8")
    with pytest.raises(ValueError, match="observaciones"):
        ControladorPrevision().cargar(vacio)

    repetido = tmp_path / "repetido.csv"
    repetido.write_text(
        "fecha;demanda\n2025-01-01;10\n2025-01-01;20\n", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="duplicadas"):
        ControladorPrevision().cargar(repetido)


@pytest.mark.unit
def test_ejecutar_preprocesa_por_defecto_si_falta(tmp_path):
    ruta = tmp_path / "demanda.csv"
    _escribir_csv(ruta, dias=400, nulo_en=5)

    controlador = ControladorPrevision()
    controlador.cargar(ruta)
    resultado = controlador.ejecutar(
        interpretar_duracion("5 meses"), interpretar_duracion("1 mes")
    )

    assert resultado.entrenamiento["demanda"].notna().all()
    assert len(resultado.test) > 0


@pytest.mark.unit
def test_rechaza_una_ventana_de_test_sin_demanda_observada(tmp_path):
    fechas = pd.date_range("2025-01-01", periods=200, freq="D")
    lineas = ["fecha;demanda"]
    for indice, fecha in enumerate(fechas):
        demanda = "" if indice >= 190 else f"{100 + indice * 0.1:.1f}"
        lineas.append(f"{fecha:%Y-%m-%d};{demanda}")
    ruta = tmp_path / "demanda.csv"
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")

    controlador = ControladorPrevision()
    controlador.cargar(ruta)
    controlador.preprocesar("constante", constante=0.0)

    with pytest.raises(ValueError, match="demanda observada"):
        controlador.ejecutar(
            interpretar_duracion("5 meses"), interpretar_duracion("10 días")
        )


@pytest.mark.unit
def test_interpreta_duraciones_y_ventanas():
    assert interpretar_duracion("12 meses") == pd.DateOffset(months=12)
    assert interpretar_duracion("24 horas") == pd.DateOffset(hours=24)
    assert interpretar_ventana("7 días") == pd.Timedelta(days=7)


@pytest.mark.unit
def test_formatear_metricas_incluye_cabecera_y_ambas_fases():
    resultado = ResultadoPrevision(
        entrenamiento=pd.DataFrame(),
        test=pd.DataFrame(),
        observadas=pd.Series(dtype="float64"),
        predicciones={},
        metricas={
            "Regresión lineal": {
                "Entrenamiento": {"MAE": 1.0, "RMSE": 2.0, "MAPE": 3.0, "R2": 0.9},
                "Test": {"MAE": 4.0, "RMSE": 5.0, "MAPE": 6.0, "R2": 0.8},
            }
        },
    )

    lineas = formatear_metricas(resultado).splitlines()

    assert lineas[0].startswith("Modelo")
    assert "Regresión lineal" in lineas[1] and "Entrenamiento" in lineas[1]
    assert "Test" in lineas[2]
    assert len(lineas) == 3
