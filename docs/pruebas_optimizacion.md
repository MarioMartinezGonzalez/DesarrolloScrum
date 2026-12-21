# Comprobación del visor y la optimización

El 21 de diciembre de 2026 probamos la regresión lineal con tres retardos y los CSV de `data/DatasetsCampusVirtual`. Los errores corresponden a predicciones a un paso de cinco minutos.

1. Abrimos `Muestra_Prevision_Demanda.csv` y comprobamos las 576 observaciones. Con un 20 % de test quedaron 458 filas de entrenamiento y 115 de test tras generar los retardos. El visor mostró los puntos reales, la curva prevista y un MAPE del 0,33 %. La opción de optimizar apareció tras entrenar.
2. Cargamos `Dataset_Optimizacion_Demanda.csv` con 201.312 filas. Al pedir 220.000 filas iniciales, el visor avisó de que solo había 201.309 utilizables y permitió corregir la entrada.
3. Vaciamos los campos de tamaño y repetimos la búsqueda. El visor mostró los siguientes resultados.

| Incremento | Entrenamiento | Validación | Test | RMSE en test |
| --- | ---: | ---: | ---: | ---: |
| 1 | 80.526 | 40.261 | 40.261 | 188,03 |
| 2 | 120.787 | 40.261 | 40.261 | 181,64 |

El RMSE medio fue 184,84. En el último incremento el modelo de referencia y el optimizado dieron el mismo RMSE redondeado a dos decimales.

4. Al probar el guardado, el diálogo del navegador impidió completar la operación. Lo sustituimos por un campo de archivo. Repetimos el entrenamiento y la optimización con la muestra, guardamos el modelo y lo recuperamos desde el visor y la consola. La ficha conservó el paso de cinco minutos y el RMSE de 140,43. El visor permitió volver a optimizar.
5. Desde un clon limpio ejecutamos `uv sync --locked`, comprobamos el arranque y repetimos el entrenamiento con la muestra. Con Python 3.13.15, `uv run pytest -q` completó las 154 pruebas con un 93 % de cobertura.

## Verificación de las correcciones

Repetimos la búsqueda con el CSV de optimización. El RMSE medio de validación de la combinación ganadora pasó de 180,5653 a 184,2993 al incorporar la segunda ventana. El RMSE de test fue 188,0333 y 181,6374 respectivamente. Las ventanas se procesan una a una.

En Chromium guardamos el modelo de la muestra, lo recuperamos y pedimos una previsión de una hora. El visor indicó doce pasos con el modelo activo. La prueba de integración sustituye la salida del modelo recuperado por un valor conocido y comprueba los doce resultados. Esta comprobación de funcionamiento reutiliza la muestra y no mide la precisión sobre datos nuevos.
