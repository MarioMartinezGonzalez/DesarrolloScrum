# DesarrolloScrum

Aplicación para la previsión y visualización de la demanda eléctrica.

## Preparación del entorno

Con `uv` instalado, ejecuta estos comandos desde la raíz del repositorio.

```bash
uv sync --locked
uv run desarrolloscrum
uv run desarrolloscrum --version
```

El proyecto usa Python 3.13 por defecto. `pandas` se usa para los datos, `scikit-learn` para los modelos y `matplotlib` para los gráficos. `uv.lock` fija las versiones que instala el equipo.

El comando `desarrolloscrum` muestra la ayuda de inicio mientras se desarrolla la vista principal.
