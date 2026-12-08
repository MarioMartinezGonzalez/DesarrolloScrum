import pandas as pd
import pytest

from data.carga_csv import _convertir_fechas


@pytest.mark.unit
def test_normaliza_la_zona_horaria_y_descarta_fechas_imposibles():
    fechas = pd.Series(["2025-01-02T00:30:00+01:00", "2025-02-29"], dtype="string")

    resultado = _convertir_fechas(fechas)

    assert resultado.dt.tz is None
    assert resultado.iloc[0] == pd.Timestamp("2025-01-01 23:30:00")
    assert pd.isna(resultado.iloc[1])
