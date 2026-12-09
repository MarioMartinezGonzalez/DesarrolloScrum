import pandas as pd
import pytest

from models.prevision import pronosticar


@pytest.mark.unit
def test_ventana_completa_reutiliza_las_predicciones_como_retardos():
    class ModeloDePrueba:
        def predecir(self, fila):
            return fila["demanda_lag_1"] + 1

    assert pronosticar(ModeloDePrueba(), pd.Series([5, 6, 7]), 3) == [8, 9, 10]
