import pytest

from gui.views.graficas import _instante, _posiciones_temporales


@pytest.mark.unit
def test_instante_descarta_fechas_imposibles_y_normaliza_la_zona_horaria():
    assert _instante("ene/0000") is None
    assert _instante("31/02/2025") is None
    assert _instante("2025-13-01") is None
    assert _instante("2025-01-02T00:30:00+01:00") == _instante("2025-01-01T23:30:00")


@pytest.mark.unit
def test_posiciones_temporales_sin_pistas_devuelve_none():
    assert _posiciones_temporales([], "zona") is None
    assert _posiciones_temporales(["norte", "sur"], "zona") is None
