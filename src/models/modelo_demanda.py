from collections.abc import Sequence

import pandas as pd
from sklearn.base import RegressorMixin
from sklearn.ensemble import RandomForestRegressor

from data.serie_temporal import crear_retardos
from utils.metricas import calcular_metricas

RETARDOS = (1, 2, 3)


class ModeloDemanda:
    """Modelo predictivo de demanda eléctrica que prepara sus propios retardos."""

    def __init__(
        self,
        n_estimators: int = 100,
        random_state: int = 42,
        *,
        retardos: Sequence[int] = RETARDOS,
        regresor: RegressorMixin | None = None,
    ) -> None:
        self.retardos = tuple(retardos)
        self.modelo = regresor
        if self.modelo is None:
            self.modelo = RandomForestRegressor(
                n_estimators=n_estimators, random_state=random_state
            )
        self.columnas_caracteristicas: list[str] = []
        self._entrenado = False

    def preparar(self, datos: pd.DataFrame) -> pd.DataFrame:
        """Convierte una serie de demanda en ejemplos con sus retardos.

        Si ``datos`` ya trae las columnas ``demanda_lag_n`` del modelo se usa tal
        cual; en otro caso se generan a partir de la columna ``demanda``.
        """
        if all(columna in datos for columna in self._columnas_retardo()):
            return datos
        return crear_retardos(datos, self.retardos)

    def entrenar(self, datos: pd.DataFrame) -> pd.DataFrame:
        """Prepara los retardos de la serie, entrena el regresor y devuelve los ejemplos.

        ``datos`` puede ser la serie limpia con ``fecha`` y ``demanda`` o un
        DataFrame que ya incluya las columnas de retardo del modelo.
        """
        ejemplos = self.preparar(datos)
        if "demanda" not in ejemplos or not all(
            columna in ejemplos for columna in self._columnas_retardo()
        ):
            raise ValueError(
                "El conjunto de entrenamiento debe incluir 'demanda' y columnas 'demanda_lag_*'."
            )
        if ejemplos.empty:
            raise ValueError("El conjunto de entrenamiento no puede estar vacío.")
        if ejemplos["demanda"].isna().any():
            raise ValueError(
                "La demanda no puede contener nulos: preprocesa la serie antes de entrenar."
            )

        self.columnas_caracteristicas = self._columnas_retardo()
        self.modelo.fit(ejemplos[self.columnas_caracteristicas], ejemplos["demanda"])
        self._entrenado = True
        return ejemplos

    def predecir(self, datos: pd.DataFrame) -> pd.Series:
        """Genera predicciones para la serie o para sus retardos."""
        if not self._entrenado:
            raise RuntimeError(
                "El modelo debe entrenarse antes de realizar predicciones."
            )
        ejemplos = self.preparar(datos)
        if not all(columna in ejemplos for columna in self.columnas_caracteristicas):
            raise ValueError(  # pragma: no cover - exige cambiar los retardos al entrenar
                "Faltan columnas de retardo requeridas para la predicción."
            )
        if ejemplos.empty:
            raise ValueError(
                "No hay observaciones suficientes para predecir con los retardos del modelo."
            )

        predicciones = self.modelo.predict(
            ejemplos[self.columnas_caracteristicas]
        )
        return pd.Series(predicciones, index=ejemplos.index, name="demanda_predicha")

    def predecir_siguiente(self, historial: Sequence[float]) -> float:
        """Predice la observación siguiente a partir del historial reciente."""
        maximo = max(self.retardos)
        if len(historial) < maximo:
            raise ValueError(
                f"El historial debe contener al menos {maximo} observaciones."
            )
        fila = pd.DataFrame(
            [
                {
                    f"demanda_lag_{retardo}": historial[-retardo]
                    for retardo in self.retardos
                }
            ]
        )
        return float(self.predecir(fila).iat[0])

    def evaluar(self, validacion: pd.DataFrame) -> dict[str, float]:
        """Predice sobre el conjunto de validación y devuelve las métricas de error."""
        if "demanda" not in validacion:
            raise ValueError(
                "El conjunto de validación debe incluir la columna 'demanda'."
            )
        ejemplos = self.preparar(validacion)
        return calcular_metricas(ejemplos["demanda"], self.predecir(ejemplos))

    def _columnas_retardo(self) -> list[str]:
        return [f"demanda_lag_{retardo}" for retardo in self.retardos]
