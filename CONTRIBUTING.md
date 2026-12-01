# Guía de Contribución y Normas de Desarrollo

Este documento recoge los estándares de trabajo acordados por el equipo para mantener la calidad, legibilidad y trazabilidad del código durante el desarrollo del proyecto.

## 1. Estrategia de Ramas (Git Flow simplificado)

* **`main`**: Rama de producción. Contiene únicamente versiones estables y validadas al final de cada Sprint. Está protegida: no se permiten *commits* directos; todo cambio debe entrar mediante **Pull Request** aprobado por al menos **1 miembro del equipo**.
* **`develop`**: Rama de integración donde se unifican las funcionalidades completadas antes de pasar a `main`.
* **Ramas de trabajo (`feature/...`, `fix/...`, `docs/...`, `test/...`)**: Cada tarea asignada en Taiga se desarrolla en una rama independiente creada a partir de `develop`.
  * Ejemplos: `feature/carga-csv`, `fix/error-metricas`, `docs/manual-usuario`, `test/pytest-modelos`.

## 2. Política de Nombrado de Commits

Seguimos la especificación **Conventional Commits** con la estructura `<tipo>: <descripción breve en imperativo>`:

* **`feat:`** Nueva funcionalidad para la aplicación (ej. `feat: añadir lectura de series temporales desde CSV`).
* **`fix:`** Corrección de un error o fallo (ej. `fix: controlar excepción cuando el archivo CSV está vacío`).
* **`docs:`** Cambios exclusivamente en la documentación (ej. `docs: actualizar guía de instalación en README`).
* **`style:`** Cambios de formato o estilo que no afectan a la lógica del código (ej. `style: aplicar formato PEP 8 en módulo de datos`).
* **`refactor:`** Reestructuración de código sin cambiar su comportamiento (ej. `refactor: separar lógica de validación en función auxiliar`).
* **`test:`** Creación o modificación de pruebas automatizadas (ej. `test: añadir tests unitarios con pytest para persistencia`).
* **`ci:`** Cambios en los flujos de integración continua de GitHub Actions (ej. `ci: configurar workflow de ejecución de pytest`).

## 3. Normas de Estilo de Código (Python)

Todo el código Python del repositorio debe cumplir con la guía oficial **PEP 8**:

* **Indentación:** 4 espacios por nivel (nunca tabuladores).
* **Longitud máxima de línea:** 79–88 caracteres.
* **Nomenclatura:**
  * Variables, funciones y módulos en `snake_case` (ej. `cargar_datos_csv`).
  * Clases en `PascalCase` (ej. `GestorModelos`).
  * Constantes en `MAYUSCULAS_CON_GUIONES_BAJOS` (ej. `UMBRAL_ERROR_MAXIMO`).
* **Documentación interna:** Todas las clases y funciones públicas deben incluir un *docstring* explicando brevemente su propósito, parámetros de entrada y valor de retorno.
* **Imports:** Agrupados al inicio del archivo en tres bloques separados por una línea en blanco: librería estándar, librerías de terceros (`pandas`, `scikit-learn`, etc.) y módulos propios del proyecto.
