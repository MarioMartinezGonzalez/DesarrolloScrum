# DesarrolloScrum

Aplicación para la previsión y visualización de la demanda eléctrica.

## Preparación del entorno

Con `uv` instalado, ejecuta estos comandos desde la raíz del repositorio.

```bash
uv sync --locked
uv run desarrolloscrum
uv run desarrolloscrum --version
```

El proyecto usa Python 3.13 por defecto. `pandas` se usa para los datos, `scikit-learn` para los modelos, `matplotlib` para los gráficos y `Flask` para el visor web. `uv.lock` fija las versiones que instala el equipo.

## Interfaz de escritorio

`uv run desarrolloscrum --gui` abre una ventana de escritorio (customtkinter) para recorrer el flujo completo de predicción: elegir el CSV, tratar los nulos, definir las ventanas de entrenamiento y test, y comparar la demanda real con las predicciones de ambos modelos. La ventana muestra además el MAE, RMSE, MAPE y R² de cada modelo en entrenamiento y test. El visor web sigue disponible al ejecutar el comando sin `--gui`.

Al abrirse, la ventana precarga el CSV de demostración `data/demo/demanda_demo.csv` (demanda horaria de 18 meses con algunos huecos), así que basta con pulsar **Ejecutar previsión** para ver las métricas. Si el fichero no existe, la ventana arranca vacía y puedes elegir otro con **Examinar**.

## Cargar un CSV

`uv run desarrolloscrum` inicia el visor web en `http://127.0.0.1:8765`. Ábrelo en el navegador desde el mismo equipo y pulsa **Abrir CSV** para consultar las columnas, la gráfica y las primeras filas. El visor usa líneas para series temporales y barras para categorías. El selector **Gráfica** permite ver la distribución de la serie en un histograma o un diagrama de caja cuando hay suficientes observaciones.

Para prever la demanda desde el navegador, abre un CSV con fecha, demanda real y demanda programada, como los del campus con columnas `Hora`, `Real` y `Programada`. En **Previsión de demanda**, elige el modelo y el porcentaje de filas que formarán la ventana final del archivo. El modelo se entrena con la demanda real de las filas anteriores y genera una predicción para cada paso de la ventana.

El visor muestra la demanda real, la programada y la prevista en tres gráficas individuales y en una comparativa. Cada una tiene su propio selector de granularidad. Las vistas por hora, día y mes muestran la media de cada intervalo. El MAE y el RMSE se calculan sobre los valores reales observados en la ventana.

## Preparación de datos de demanda

`data.carga_csv.cargar_csv()` carga y limpia un CSV de demanda. Su resultado se puede pasar a `data.serie_temporal.preparar_serie_temporal()`, que genera los retardos de demanda y devuelve el entrenamiento y la validación en orden cronológico. Por defecto utiliza las tres observaciones anteriores y reserva el 20 % de las filas utilizables más recientes para validación.

## Entrenar y evaluar modelos desde la consola

```bash
uv run desarrolloscrum prevision data/DatasetsCampusVirtual/Dataset_Prevision_Demanda.csv
```

Los dos CSV del campus están en `data/DatasetsCampusVirtual/`. El comando usa `Hora` y `Real` como fecha y demanda. Muestra las primeras filas e indica cuántas celdas están vacías o contienen un valor inválido. Si las hay, elige entre eliminar filas, rellenar con la media o la mediana de una ventana previa en horas o días, o introducir una constante. La consola solicita confirmación y permite cambiar la opción si falla el preprocesado.

Para automatizar el flujo sin preguntas, pasa las ventanas y el tratamiento de nulos como opciones:

```bash
uv run desarrolloscrum prevision data/DatasetsCampusVirtual/Dataset_Prevision_Demanda.csv \
  --entrenamiento "12 meses" --test "1 mes" --nulos mediana --ventana "7 días"
```

`--nulos` admite `eliminar` (por defecto), `media`, `mediana` y `constante` (esta última con `--constante`). La consola imprime el resumen del CSV, el reparto de filas entre entrenamiento y test, y una tabla con MAE, RMSE, MAPE y R² de cada modelo.

Indica la duración de las ventanas de entrenamiento y test, por ejemplo, `12 meses` y `1 mes`. El test termina en la última fecha del CSV y el entrenamiento lo precede. Los algoritmos usan las tres observaciones anteriores como retardos. Dentro de la ventana de test usan sus propias predicciones para avanzar y calculan el MAE y el RMSE frente a la demanda real observada, en las unidades del CSV.

- **scikit-learn** ofrece una interfaz de entrenamiento y predicción común a Ridge y al bosque aleatorio. Ridge ajusta una relación lineal regularizada. El bosque agrega árboles para capturar relaciones no lineales. Para usar estos modelos con una serie temporal hay que construir los retardos y controlar el orden de las particiones. [Ridge](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.Ridge.html) · [RandomForestRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.RandomForestRegressor.html)
- **statsmodels** permite modelar directamente la dependencia temporal con ARIMA y sus variantes estacionales. Requiere elegir el orden autorregresivo, la diferenciación y el orden de medias móviles. Se consideró como alternativa estadística. Los dos modelos de esta prueba de concepto usan scikit-learn. [ARIMA](https://www.statsmodels.org/stable/generated/statsmodels.tsa.arima.model.ARIMA.html)

## Pruebas

```bash
uv run pytest
```

Los tests de la ventana de previsión sustituyen `customtkinter` por dobles mínimos, así que se ejecutan también sin pantalla.
