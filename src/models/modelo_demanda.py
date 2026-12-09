import pandas as pd
from sklearn.base import RegressorMixin
from sklearn.ensemble import RandomForestRegressor

from utils.metricas import calcular_metricas


class ModeloDemanda:
    """Modelo predictivo de demanda eléctrica basado en retardos temporales."""

    def __init__(
        self,
        n_estimators: int = 100,
        random_state: int = 42,
        *,
        regresor: RegressorMixin | None = None,
    ) -> None:
        self.modelo = regresor
        if self.modelo is None:
            self.modelo = RandomForestRegressor(
                n_estimators=n_estimators, random_state=random_state
            )
        self.columnas_caracteristicas: list[str] = []
        self._entrenado = False

    def entrenar(self, entrenamiento: pd.DataFrame) -> None:
        """Entrena el modelo usando el DataFrame devuelto por preparar_serie_temporal."""
        columnas_lag = [
            col for col in entrenamiento.columns if col.startswith("demanda_lag_")
        ]
        if "demanda" not in entrenamiento or not columnas_lag:
            raise ValueError(
                "El conjunto de entrenamiento debe incluir 'demanda' y columnas 'demanda_lag_*'."
            )
        if entrenamiento.empty:
            raise ValueError("El conjunto de entrenamiento no puede estar vacío.")

        self.columnas_caracteristicas = columnas_lag
        x_train = entrenamiento[self.columnas_caracteristicas]
        y_train = entrenamiento["demanda"]

        self.modelo.fit(x_train, y_train)
        self._entrenado = True

    def predecir(self, datos: pd.DataFrame) -> pd.Series:
        """Genera predicciones de demanda para un DataFrame con las mismas columnas lag."""
        if not self._entrenado:
            raise RuntimeError(
                "El modelo debe entrenarse antes de realizar predicciones."
            )
        if not all(col in datos for col in self.columnas_caracteristicas):
            raise ValueError(
                "Faltan columnas de retardo requeridas para la predicción."
            )

        predicciones = self.modelo.predict(datos[self.columnas_caracteristicas])
        return pd.Series(predicciones, index=datos.index, name="demanda_predicha")

    def evaluar(self, validacion: pd.DataFrame) -> dict[str, float]:
        """Predice sobre el conjunto de validación y devuelve las métricas de error."""
        if "demanda" not in validacion:
            raise ValueError(
                "El conjunto de validación debe incluir la columna 'demanda'."
            )
        predicciones = self.predecir(validacion)
        return calcular_metricas(validacion["demanda"], predicciones)
