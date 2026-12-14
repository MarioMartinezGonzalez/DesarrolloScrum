import pandas as pd
import pytest

from models.prevision import entrenar_modelos, pronosticar


@pytest.mark.unit
def test_ventana_completa_reutiliza_las_predicciones_como_retardos():
    class ModeloDePrueba:
        retardos = (1, 2, 3)

        def predecir_siguiente(self, historial):
            return historial[-1] + 1

    assert pronosticar(ModeloDePrueba(), pd.Series([5, 6, 7]), 3) == [8, 9, 10]


@pytest.mark.unit
def test_rechaza_entrenamientos_cortos_y_pronosticos_sin_historial():
    with pytest.raises(ValueError, match="cinco filas"):
        entrenar_modelos(pd.DataFrame({"demanda": [1.0, 2.0, 3.0, 4.0]}))

    class SinHistorial:
        retardos = (1, 2, 3)

    with pytest.raises(ValueError, match="retardos del modelo"):
        pronosticar(SinHistorial(), pd.Series([1.0, 2.0]), 2)
