# Registro de Pruebas — Carga y Preprocesado de CSV (Tarea #53)

**Historia:** #37 Plan de Pruebas Funcionales y Pruebas Automatizadas  
**Responsable:** Carla Pardo Martínez  
**Fecha:** 20/12/2026

## Casos de prueba verificados

| ID | Funcionalidad | Acción / Entrada | Resultado esperado | Estado | Evidencia |
| --- | --- | --- | --- | --- | --- |
| CP-01 | Carga de CSV válidos (Campus Virtual) | Cargar `Dataset_Prevision_Demanda.csv` y `Dataset_Optimizacion_Demanda.csv` | Se cargan 114.048 y 201.312 filas respetando fechas y orden | OK | `tests/integration/test_carga_csv.py` |
| CP-02 | Carga y división de serie REE | Cargar `Evolucion mensual de la demanda bc.csv` | 24 filas limpias; `preparar_serie_temporal` genera 16 train y 5 validación | OK | `tests/integration/test_carga_csv.py` |
| CP-03 | Descarte de filas inválidas | CSV con vacíos, `inf`, negativos, texto y fechas inválidas | Conserva solo filas válidas en orden y con formato UTF-8-SIG | OK | `tests/integration/test_carga_csv.py` |
| CP-04 | Rechazo de archivos inválidos | CSV vacío, sin columnas obligatorias, duplicadas, no UTF-8 o comillas sin cerrar | Lanza `ValueError` explicativo y rechaza la carga | OK | `tests/integration/test_carga_csv.py` |
| CP-05 | Preprocesado de datos ausentes | Aplicar `eliminar`, `media`, `mediana` y `constante` (`0.0`) sobre nulos | Trata los nulos sin usar observaciones posteriores y no muta el DataFrame original | OK | `tests/unit/test_preprocesado.py` |
| CP-06 | Errores de preprocesado | Fechas nulas/duplicadas, constante negativa, ventana inválida o método desconocido | Lanza `ValueError` descriptivo | OK | `tests/unit/test_preprocesado.py` |
| CP-07 | Previsualización en la GUI | Subir un CSV válido e inválido por `POST /` en el visor web | 200 OK con tabla y gráfica para CSV válido; 400 con aviso claro para inválido | OK | `tests/integration/test_visor_web.py` |

## Incidencias detectadas
- Ninguna incidencia bloqueante en la carga ni en el preprocesado.