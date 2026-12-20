# DesarrolloScrum

Aplicación para la previsión y visualización de la demanda eléctrica.

## Preparación del entorno

Con `uv` instalado, ejecuta estos comandos desde la raíz del repositorio:

```bash
uv sync --locked
uv run desarrolloscrum
uv run desarrolloscrum --version
```

El proyecto usa Python 3.13 por defecto. `pandas` se usa para los datos, `scikit-learn` para los modelos y `Flask` para el visor web. `uv.lock` fija las versiones que instala el equipo.

## Cargar un CSV

`uv run desarrolloscrum` inicia el visor web en `http://127.0.0.1:8765`. Ábrelo en el navegador desde el mismo equipo y pulsa **Abrir CSV** para consultar las columnas, la gráfica y las primeras filas. El visor usa líneas para series temporales y barras para categorías. El selector **Gráfica** permite ver la distribución de la serie en un histograma o un diagrama de caja cuando hay suficientes observaciones.

Para prever la demanda desde el navegador, abre un CSV con fecha, demanda real y demanda programada, como los del campus con columnas `Hora`, `Real` y `Programada`. En **Previsión de demanda**, elige el modelo y un horizonte de hasta siete días. El visor reserva esa duración al final del archivo y usa la demanda real anterior para pronosticar cada paso de la ventana.

El visor permite elegir entre **Regresión lineal** y **Random Forest**. Con historial suficiente, ambos corrigen el perfil semanal usando las diferencias recientes de demanda con la semana anterior, la hora y si es fin de semana. Si faltan esas observaciones, usan tres retardos recientes. La referencia semanal repite la demanda observada siete días antes de cada paso. Cuando está disponible para toda la ventana, el visor muestra su curva y sus métricas junto a las del modelo seleccionado.

El visor muestra la demanda real, la programada y la prevista en tres gráficas individuales y en una comparativa. Cada una tiene su propio selector de granularidad. Las vistas por hora, día y mes muestran la media de cada intervalo. El MAE, el RMSE y el MAPE se calculan sobre los valores observados en la ventana. El MAPE excluye los valores reales iguales a cero.

La opción **Entrenar y evaluar** usa el tramo anterior para ajustar el modelo y el porcentaje final para evaluarlo a un paso. Los retardos de cada predicción usan observaciones anteriores. La ficha muestra el paso temporal, el método y los hiperparámetros. La gráfica alinea los puntos observados con la curva predicha.

## Preparación de datos de demanda

`data.carga_csv.cargar_csv()` carga y limpia un CSV de demanda. Su resultado se pasa directamente a `models.modelo_demanda.ModeloDemanda`, que prepara los retardos `demanda_lag_n` al entrenar y al predecir a partir de la serie limpia (`fecha` y `demanda`). El modelo guarda sus retardos y admite otros distintos de los tres por defecto.

`data.serie_temporal.preparar_serie_temporal()` sigue disponible para separar entrenamiento y validación en orden cronológico con esas mismas columnas: por defecto utiliza las tres observaciones anteriores y reserva el 20 % de las filas utilizables más recientes para validación.

## Entrenar y evaluar modelos desde la consola

```bash
uv run desarrolloscrum prevision data/DatasetsCampusVirtual/Dataset_Prevision_Demanda.csv
```

Los dos CSV del campus están en `data/DatasetsCampusVirtual/`. El comando usa `Hora` y `Real` como fecha y demanda. Muestra las primeras filas e indica cuántas celdas están vacías o contienen un valor inválido. Si las hay, elige entre eliminar filas, rellenar con la media o la mediana de una ventana previa en horas o días, o introducir una constante. La consola solicita confirmación y permite cambiar la opción si falla el preprocesado.

En la misma carpeta, `Muestra_Prevision_Demanda.csv` contiene dos días de observaciones del CSV de previsión y conserva sus columnas. Se puede usar en el visor para comprobar la carga y generar una previsión de un día.

Para automatizar el flujo sin preguntas, pasa las ventanas y el tratamiento de nulos como opciones:

```bash
uv run desarrolloscrum prevision data/DatasetsCampusVirtual/Dataset_Prevision_Demanda.csv \
  --entrenamiento "12 meses" --test "1 mes" --nulos mediana --ventana "7 días"
```

`--nulos` admite `eliminar` (por defecto), `media`, `mediana` y `constante` (esta última con `--constante`). La consola imprime el resumen del CSV, el reparto de filas entre entrenamiento y test, y una tabla con MAE, RMSE, MAPE y R² de cada modelo.

Añade `--guardar-modelo RUTA` para conservar los modelos entrenados y poder cargarlos después:

```bash
uv run desarrolloscrum prevision data/DatasetsCampusVirtual/Dataset_Prevision_Demanda.csv \
  --entrenamiento "12 meses" --test "1 mes" --guardar-modelo modelos/demanda.pkl
```

Indica la duración de las ventanas de entrenamiento y test, por ejemplo, `12 meses` y `1 mes`. El test termina en la última fecha del CSV y el entrenamiento lo precede. Los algoritmos usan las tres observaciones anteriores como retardos. Dentro de la ventana de test usan sus propias predicciones para avanzar y calculan el MAE y el RMSE frente a la demanda real observada, en las unidades del CSV.

- **`scikit-learn`** (`LinearRegression` · `RandomForestRegressor`): ofrece una interfaz de entrenamiento y predicción común a la regresión lineal y Random Forest. La regresión ajusta una relación lineal por mínimos cuadrados. Random Forest combina árboles para capturar relaciones no lineales. Para usar estos modelos con una serie temporal hay que construir los retardos y controlar el orden de las particiones.
- **`statsmodels`** (`ARIMA`): permite modelar directamente la dependencia temporal con ARIMA y sus variantes estacionales. Requiere elegir el orden autorregresivo, la diferenciación y el orden de medias móviles. Se consideró como alternativa estadística. Los dos modelos de esta prueba de concepto usan `scikit-learn`.

## Cargar un modelo y ver su ficha

```bash
uv run desarrolloscrum modelo cargar modelos/demanda.pkl
uv run desarrolloscrum modelo ficha modelos/demanda.pkl
```

`modelo cargar` valida el fichero y confirma qué modelos contiene. `modelo ficha` imprime en la consola la ficha técnica de cada modelo: algoritmo, hiperparámetros, retardos, características, fecha de entrenamiento, CSV de origen, periodo y filas de entrenamiento, y las métricas de entrenamiento y test. El fichero se escribe con `pickle`, así que solo conviene cargarlo si procede de una ejecución propia.

## Manual de usuario (flujos web y consola)

Esta sección resume el recorrido completo para operar con la aplicación, tanto desde la interfaz web como desde la línea de comandos (CLI).

### Flujo en la interfaz web (`http://127.0.0.1:8765`)

1. **Iniciar el visor y cargar datos:**
   - Ejecuta `uv run desarrolloscrum` y abre `http://127.0.0.1:8765` en el navegador.
   - Pulsa **Abrir CSV** y selecciona un fichero de demanda (por ejemplo, `data/DatasetsCampusVirtual/Muestra_Prevision_Demanda.csv` o `Dataset_Prevision_Demanda.csv`).
   - Revisa la tabla de previsualización y las gráficas iniciales. Con el selector **Gráfica** puedes cambiar entre serie temporal, histograma o diagrama de caja.
2. **Preprocesado y previsión de demanda:**
   - En el panel **Previsión de demanda**, selecciona el modelo (**Regresión lineal** o **Random Forest**) y el horizonte de predicción (hasta 7 días).
   - El visor gestiona los datos ausentes respetando el orden cronológico y muestra las curvas de demanda real, programada y prevista, junto con sus métricas (`MAE`, `RMSE` y `MAPE`).
3. **Entrenamiento, evaluación y optimización:**
   - Utiliza la opción **Entrenar y evaluar** para ajustar el modelo con el tramo inicial y evaluarlo en el porcentaje final.
   - Si deseas ajustar hiperparámetros, activa la opción de **optimización (Grid Search)**: el sistema separa de forma cronológica y disjunta entrenamiento, validación y test, elige la mejor configuración y actualiza la ficha técnica con el paso temporal, el método, los hiperparámetros optimizados y las métricas.
4. **Guardar y cargar modelos optimizados:**
   - Tras entrenar u optimizar un modelo, pulsa **Guardar modelo** para almacenarlo en disco en el directorio de confianza del proyecto (junto con su fichero de integridad `.sha256`).
   - Para recuperar un modelo guardado en una sesión posterior, pulsa **Cargar modelo**: el visor validará su integridad y mostrará de nuevo su ficha técnica, hiperparámetros y métricas.

### Flujo en consola (CLI)

1. **Entrenamiento y evaluación interactiva:**
   ```bash
   uv run desarrolloscrum prevision data/DatasetsCampusVirtual/Dataset_Prevision_Demanda.csv
   ```
   Permite revisar las filas iniciales, elegir el tratamiento de valores nulos (`eliminar`, `media`, `mediana` o `constante`) y confirmar antes de evaluar ambos modelos.

2. **Entrenamiento automatizado y guardado:**
   ```bash
   uv run desarrolloscrum prevision data/DatasetsCampusVirtual/Dataset_Prevision_Demanda.csv \
     --entrenamiento "12 meses" --test "1 mes" --nulos mediana --ventana "7 días" \
     --guardar-modelo modelos/demanda.pkl
   ```

3. **Carga y consulta de ficha técnica:**
   ```bash
   uv run desarrolloscrum modelo cargar modelos/demanda.pkl
   uv run desarrolloscrum modelo ficha modelos/demanda.pkl
   ```

## Pruebas

Para ejecutar la suite completa de pruebas con `pytest`:

```bash
uv run pytest
```

Comandos específicos para ejecutar por tipo de prueba o verificar cobertura y estilo antes de abrir un Pull Request:

```bash
# Ejecutar solo pruebas unitarias con informe de cobertura
uv run pytest -m "not integration" --cov=src --cov-report=term-missing

# Ejecutar solo pruebas de integración (CSV, CLI y visor web Flask)
uv run pytest -m integration -v

# Verificar reglas de estilo y formateo con Ruff
uv run ruff check .
uv run ruff format --check .
```

## Guía de mantenimiento

### Estructura del proyecto

El proyecto separa la preparación de datos, los modelos, la interfaz y las pruebas. `uv sync --locked` instala los paquetes de `src/` en el entorno del proyecto:

```text
DesarrolloScrum/
├── .github/workflows/ci.yml              # Workflow de Integración Continua (Lint + Pytest)
├── pyproject.toml                        # Dependencias, configuración de Ruff y Pytest
├── uv.lock                               # Versiones bloqueadas del entorno Python 3.13
├── data/                                 # Series temporales CSV de demanda, generación y potencia
├── docs/                                 # Documentación técnica y comparativa de optimización
├── src/
│   ├── data/
│   │   ├── carga_csv.py                  # Lectura, normalización horaria y limpieza de CSV
│   │   ├── preprocesado.py               # Tratamiento de nulos sin fuga temporal y cortes mensuales
│   │   └── serie_temporal.py             # Generación de retardos (lags) y particiones cronológicas
│   ├── desarrolloscrum/
│   │   └── consola.py                    # Interfaz de línea de comandos (CLI)
│   ├── gui/
│   │   ├── controllers/
│   │   │   ├── controlador_prediccion.py # Controlador principal del visor web
│   │   │   ├── controlador_prevision.py  # Controlador de previsión y formateo de métricas
│   │   │   └── entrenamiento_gui.py      # Orquestación de entrenamiento/evaluación y control de errores
│   │   └── views/
│   │       ├── componente_metricas.py    # Tarjetas y renderizado HTML de MAE, RMSE y MAPE
│   │       ├── ficha_y_grafica_modelo.py # Especificación de gráfica temporal y ficha técnica del modelo
│   │       ├── grafica_comparativa.py    # Comparación visual de varios modelos sobre el mismo eje
│   │       ├── graficas.py               # Generación de gráficas individuales y distribuciones
│   │       ├── vista_principal.py        # Servidor Flask y rutas del visor web (puerto 8765)
│   │       ├── static/                   # Hojas de estilo (visor.css) y lógica cliente (visor.js)
│   │       └── templates/                # Plantilla HTML del visor (visor.html)
│   ├── models/
│   │   ├── config_optimizacion.py        # Método elegido (Grid Search) y espacios de hiperparámetros
│   │   ├── modelo_demanda.py             # Entrenamiento, predicción y evaluación base
│   │   ├── optimizador_hiperparametros.py # Búsqueda en Train/Val y evaluación aislada en Test
│   │   ├── persistencia.py               # Guardado y carga segura de modelos entrenados y metadatos
│   │   ├── prevision.py               # Pronóstico multipaso reutilizando predicciones como retardos
│   │   └── prevision_estacional.py       # Corrección con perfil semanal y diferencia respecto a la semana previa
│   └── utils/
│       └── metricas.py                   # Cálculo de métricas de error (MAE, RMSE, MAPE)
└── tests/
    ├── unit/                             # Pruebas unitarias rápidas y aisladas
    └── integration/                      # Pruebas de integración (CSV reales, CLI y visor web Flask)
```

### Mantenimiento de los modelos y optimización

- **Separación temporal.** Para evaluar los modelos, reserva el tramo final como test. Los retardos de cada fila solo usan observaciones anteriores. La búsqueda de hiperparámetros usa entrenamiento y validación. El optimizador evalúa la configuración elegida sobre test.
- **Importaciones internas.** `uv` instala los paquetes declarados en `pyproject.toml`. Importa desde `models`, `data` o `gui` directamente.
- **Cómo añadir o modificar hiperparámetros o modelos:**
  1. Actualizar la rejilla en `ESPACIOS_HIPERPARAMETROS` dentro de `src/models/config_optimizacion.py`.
  2. Registrar la instanciación del estimador en `_crear_instancia_modelo()` dentro de `src/models/optimizador_hiperparametros.py`.
  3. Añadir pruebas unitarias en `tests/unit/test_optimizador_hiperparametros.py` verificando que alterar `y_test` no modifica los hiperparámetros elegidos.

### Mantenimiento de la persistencia de modelos

- La serialización y deserialización de modelos reside en `src/models/persistencia.py` y se valida en `tests/unit/test_persistencia_modelo.py`.
- **Metadatos y validación.** Guarda el modelo entrenado con sus métricas de evaluación, variable, paso temporal e hiperparámetros. Al cargar, indica un directorio controlado que solo contenga artefactos generados por el equipo. El fichero `.sha256` acompaña al modelo para comprobar su integridad.
- **Compatibilidad de entorno:** Si se actualiza la versión de `scikit-learn`, `pandas` o `numpy` en `pyproject.toml`, ejecuta `uv lock` y regenera los modelos guardados para evitar incompatibilidades de deserialización entre versiones.

### Mantenimiento del workflow de CI (GitHub Actions)

- El flujo de integración continua está definido en `.github/workflows/ci.yml` y se ejecuta automáticamente en cada `push` y `pull_request` hacia `main` y `develop`.
- **Jobs ejecutados en paralelo (`ubuntu-latest` y `windows-latest`):**
  1. **Lint:** Ejecuta `uv run ruff check .` y `uv run ruff format --check .` (límite de 88 caracteres por línea).
  2. **Tests unitarios:** Ejecuta `uv run pytest -m "not integration" --cov-report=xml:coverage.xml`.
  3. **Tests de integración.** Ejecuta `uv run pytest -m integration` en las pull requests hacia `main` y `develop` y en los `push` a `main`. Cubre el visor Flask, la consola y la carga de CSV.
- **Reglas para mantener el CI en verde:**
  - Si se añade una nueva librería en `src/` o `tests/`, es obligatorio declararla en `pyproject.toml` y actualizar `uv.lock`; de lo contrario, los runners fallarán con `ModuleNotFoundError`.
  - Las pruebas que requieran E/S de ficheros reales, CLI o peticiones al servidor Flask deben decorarse con `@pytest.mark.integration` para mantener aislados los tests unitarios rápidos.
