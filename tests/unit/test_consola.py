import pandas as pd
import pytest

from desarrolloscrum.consola import (
    _duracion,
    _preprocesar,
    _validar_opciones,
    ejecutar_prevision,
)


def _datos(con_nulos: bool = False) -> pd.DataFrame:
    demanda = [100.0, None, 120.0] if con_nulos else [100.0, 110.0, 120.0]
    return pd.DataFrame(
        {
            "fecha": pd.date_range("2025-01-01", periods=3, freq="D"),
            "demanda": demanda,
        }
    )


@pytest.mark.unit
def test_duracion_convierte_unidades_y_rechaza_textos():
    assert _duracion("2 meses") == {"months": 2}

    with pytest.raises(ValueError, match="duración"):
        _duracion("doce meses")


@pytest.mark.unit
def test_preprocesar_sin_nulos_no_pregunta(monkeypatch, capsys):
    def _prohibido(_):
        raise AssertionError("no debe preguntar")

    monkeypatch.setattr("builtins.input", _prohibido)

    limpios = _preprocesar(_datos())

    assert len(limpios) == 3
    assert "inexistentes o inválidos: 0" in capsys.readouterr().out


@pytest.mark.unit
def test_preprocesar_reintenta_hasta_una_opcion_valida(monkeypatch, capsys):
    respuestas = iter(["9", "2", "1 mes", "4", "abc", "1", "s"])
    monkeypatch.setattr("builtins.input", lambda _: next(respuestas))

    limpios = _preprocesar(_datos(con_nulos=True))

    salida = capsys.readouterr().out
    assert len(limpios) == 2
    assert "Elige una opción del 1 al 4" in salida
    assert "horas o días" in salida
    assert "Introduce un valor numérico" in salida


@pytest.mark.unit
def test_valida_las_opciones_del_preprocesado_no_interactivo():
    with pytest.raises(ValueError, match="Elige eliminar"):
        _validar_opciones("otro", None, None)
    with pytest.raises(ValueError, match="Indica --ventana"):
        _validar_opciones("media", None, None)
    with pytest.raises(ValueError, match="solo se usa con el método constante"):
        _validar_opciones("media", pd.Timedelta(days=7), 1.0)
    with pytest.raises(ValueError, match="Indica --constante"):
        _validar_opciones("constante", None, None)
    with pytest.raises(ValueError, match="solo se usa con media o mediana"):
        _validar_opciones("constante", pd.Timedelta(days=7), 1.0)
    with pytest.raises(ValueError, match="requieren media, mediana"):
        _validar_opciones("eliminar", pd.Timedelta(days=7), None)

    assert _validar_opciones("eliminar", None, None) is None


@pytest.mark.unit
def test_ejecutar_prevision_rechaza_extensiones_que_no_son_csv(tmp_path):
    ruta = tmp_path / "demanda.txt"
    ruta.write_text("fecha;demanda\n2025-01-01;10\n", encoding="utf-8")

    with pytest.raises(ValueError, match="extensión .csv"):
        ejecutar_prevision(ruta)


@pytest.mark.unit
def test_ejecutar_prevision_rechaza_csv_vacio_o_con_fechas_repetidas(tmp_path):
    vacio = tmp_path / "vacio.csv"
    vacio.write_text("fecha;demanda\n", encoding="utf-8")
    repetido = tmp_path / "repetido.csv"
    repetido.write_text(
        "fecha;demanda\n2025-01-01;10\n2025-01-01;20\n", encoding="utf-8"
    )

    with pytest.raises(ValueError, match="observaciones"):
        ejecutar_prevision(vacio)
    with pytest.raises(ValueError, match="duplicadas"):
        ejecutar_prevision(repetido)


@pytest.mark.unit
def test_ejecutar_prevision_exige_demanda_observada_en_el_test(tmp_path, monkeypatch):
    fechas = pd.date_range("2024-01-01", periods=300, freq="D")
    lineas = ["fecha;demanda"]
    for indice, fecha in enumerate(fechas):
        demanda = "" if indice >= 290 else f"{100 + indice:.1f}"
        lineas.append(f"{fecha:%Y-%m-%d};{demanda}")
    ruta = tmp_path / "demanda.csv"
    ruta.write_text("\n".join(lineas) + "\n", encoding="utf-8")
    respuestas = iter(["4", "0", "s", "5 meses", "10 días"])
    monkeypatch.setattr("builtins.input", lambda _: next(respuestas))

    with pytest.raises(ValueError, match="demanda observada"):
        ejecutar_prevision(ruta)
