# Comparativa y Selección del Método de Optimización de Hiperparámetros

## 1. Comparativa de Métodos

| Criterio | Grid Search | Random Search | Optimización Bayesiana |
| :--- | :--- | :--- | :--- |
| **Exploración** | Exhaustiva sobre rejilla discreta definida. | Muestreo aleatorio de $N$ combinaciones. | Secuencial guiada por modelo probabilístico (ej. Procesos Gaussianos / TPE). |
| **Determinismo** | **Total** (mismo resultado siempre). | Depende de `random_state` y número de iteraciones. | Depende de inicialización aleatoria y función de adquisición. |
| **Coste computacional** | Alto si hay muchos parámetros; bajo/medio en espacios acotados. | Controlable fijando `n_iter`. | Alto coste por iteración (ajuste del modelo subrogado). |
| **Dependencias** | Nativo en `scikit-learn` (`ParameterGrid` / `GridSearchCV`). | Nativo en `scikit-learn` (`RandomizedSearchCV`). | Requiere dependencias externas (`optuna`, `scikit-optimize`, `hyperopt`). |

## 2. Justificación del Método Elegido: Grid Search
Se elige **Grid Search** combinado con validación respetando el orden cronológico:
1. **Reproducibilidad y determinismo:** Al evaluar todas las combinaciones de la rejilla, dos entrenamientos con los mismos datos producen exactamente el mismo modelo óptimo.
2. **Tamaño acotado del espacio:** Tanto la regresión lineal regularizada como Random Forest requieren ajustar pocos hiperparámetros clave para evitar sobreajuste sobre series temporales de demanda eléctrica.
3. **Simplicidad y compatibilidad con CI:** No introduce dependencias externas adicionales en `pyproject.toml`, agilizando la instalación y ejecución automática en GitHub Actions.

## 3. Hiperparámetros Definidos por Modelo
* **Regresión Lineal (Ridge):**
  * `alpha`: `[0.01, 0.1, 1.0, 10.0, 100.0]` (penalización L2 para mitigar colinealidad entre características de paso temporal y retardos).
  * `fit_intercept`: `[True, False]` (ajuste del término independiente $b$).
* **Random Forest Regressor:**
  * `n_estimators`: `[50, 100, 200]` (número de árboles del ensamble).
  * `max_depth`: `[None, 5, 10, 20]` (profundidad máxima para limitar sobreajuste).
  * `min_samples_split`: `[2, 5, 10]` (mínimo de muestras para dividir un nodo).
  * `min_samples_leaf`: `[1, 2, 4]` (mínimo de muestras en hoja terminal para suavizar ruido).
