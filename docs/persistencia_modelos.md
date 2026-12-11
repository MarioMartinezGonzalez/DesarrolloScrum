# Comparativa de formatos de persistencia de modelos predictivos

## 1. Objetivo
Evaluar las alternativas disponibles en Python para serializar y recuperar modelos entrenados de `scikit-learn` (`ModeloDemanda`) junto con sus metadatos asociados (descripción, paso temporal, variable observada, hiperparámetros y métricas de evaluación).

## 2. Análisis de alternativas

| Criterio | `pickle` (biblioteca estándar) | `joblib` (incluido con `scikit-learn`) | `skops.io` (alternativa segura) |
| :--- | :--- | :--- | :--- |
| **Disponibilidad** | Nativo en Python (`stdlib`). | Ya incluido como dependencia transitiva de `scikit-learn`. | Requiere instalar una dependencia externa adicional (`skops`). |
| **Rendimiento con arrays NumPy** | Estándar; más lento y ocupa más disco con árboles grandes (`RandomForestRegressor`). | Optimizado específicamente para objetos Python con grandes arrays NumPy (compresión opcional). | Bueno, orientado a modelos de `scikit-learn`. |
| **Seguridad al cargar** | Ejecuta código arbitrario al deserializar (`pickle.loads`); inseguro con archivos externos. | Basado internamente en el protocolo pickle; requiere confiar en el origen del archivo. | Alta: evita ejecución arbitraria inspeccionando tipos permitidos (`get_untrusted_types`). |
| **Soporte de metadatos** | Permite guardar diccionarios con el modelo y sus metadatos en un único artefacto. | Permite guardar diccionarios compuestos (`modelo` + metadatos) de forma directa y eficiente. | Diseñado para estimadores `scikit-learn`, requiere envoltorios extra para clases propias complejas. |

## 3. Decisión y justificación
Se selecciona **`joblib`** (extensión `.joblib`) como formato oficial de persistencia del proyecto por los siguientes motivos:
1. **Cero dependencias nuevas:** `joblib` forma parte del ecosistema estándar de `scikit-learn` ya configurado en `pyproject.toml`.
2. **Eficiencia con modelos de series temporales:** Maneja de forma óptima la estructura interna de estimadores como `RandomForestRegressor` y permite empaquetar en un único archivo el objeto `ModeloDemanda` junto con su diccionario de metadatos (descripción, paso temporal, variable, hiperparámetros y métricas).
3. **Compatibilidad total:** Permite recuperar el objeto `ModeloDemanda` listo para ejecutar `.predecir()` sin reconstruir manualmente su estado interno.

## 4. Medidas de seguridad (artefactos de confianza)
Dado que `joblib` utiliza deserialización binaria basada en pickle:
- **Validación de directorio de confianza y extensión:** La carga solo acepta archivos con extensión `.joblib` y comprueba que el fichero existe y no está vacío.
- **Verificación de estructura y firma de integridad:** Cada artefacto guardado incluye una estructura controlada (`{"formato": "mlsoft-modelo-v1", "modelo": ..., "metadatos": ...}`) y un archivo adjunto `.sha256` (o validación de esquema) para detectar archivos corruptos o manipulados antes de usarlos en la aplicación.