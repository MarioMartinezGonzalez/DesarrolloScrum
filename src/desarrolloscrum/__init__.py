from argparse import ArgumentParser
from importlib.metadata import version
from pathlib import Path


def main() -> None:
    """Ejecuta el punto de entrada instalado por el proyecto."""
    parser = ArgumentParser(
        description="Previsión y visualización de la demanda eléctrica."
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version('desarrolloscrum')}"
    )
    parser.add_argument(
        "--port", type=int, default=8765, help="Puerto del visor web local."
    )
    parser.add_argument(
        "--gui",
        action="store_true",
        help="Abre la interfaz de escritorio de previsión.",
    )
    comandos = parser.add_subparsers(dest="comando")
    prevision = comandos.add_parser(
        "prevision", help="Preprocesar y evaluar un CSV de demanda en la consola."
    )
    prevision.add_argument("csv", type=Path, help="Ruta del CSV de demanda real.")
    prevision.add_argument(
        "--entrenamiento",
        help="Duración del entrenamiento («12 meses»). Con --test omite las preguntas.",
    )
    prevision.add_argument(
        "--test",
        help="Duración del test («1 mes»). Con --entrenamiento omite las preguntas.",
    )
    prevision.add_argument(
        "--nulos",
        choices=("eliminar", "media", "mediana", "constante"),
        default="eliminar",
        help="Tratamiento de los valores ausentes sin interacción.",
    )
    prevision.add_argument(
        "--ventana",
        help="Ventana previa para media o mediana móvil («7 días»).",
    )
    prevision.add_argument(
        "--constante",
        type=float,
        help="Valor para rellenar la demanda con el método constante.",
    )
    prevision.add_argument(
        "--guardar-modelo",
        type=Path,
        metavar="RUTA",
        help="Guarda los modelos entrenados para cargarlos con «modelo».",
    )
    modelo = comandos.add_parser(
        "modelo", help="Carga un modelo guardado y consulta su ficha en la consola."
    )
    acciones_modelo = modelo.add_subparsers(dest="accion", required=True)
    cargar_modelo = acciones_modelo.add_parser(
        "cargar", help="Carga en la consola un modelo guardado."
    )
    cargar_modelo.add_argument("ruta", type=Path, help="Ruta del modelo guardado.")
    ficha_modelo = acciones_modelo.add_parser(
        "ficha", help="Muestra en la consola la ficha del modelo guardado."
    )
    ficha_modelo.add_argument("ruta", type=Path, help="Ruta del modelo guardado.")
    opciones = parser.parse_args()

    if opciones.comando == "prevision":
        from desarrolloscrum.consola import (
            ejecutar_prevision,
            ejecutar_prevision_no_interactiva,
        )

        if (opciones.entrenamiento is None) != (opciones.test is None):
            prevision.error(
                "Usa --entrenamiento y --test juntos para ejecutar sin preguntas."
            )
        try:
            if opciones.entrenamiento is None:
                ejecutar_prevision(opciones.csv, guardar=opciones.guardar_modelo)
            else:
                ejecutar_prevision_no_interactiva(
                    opciones.csv,
                    entrenamiento=opciones.entrenamiento,
                    test=opciones.test,
                    metodo=opciones.nulos,
                    ventana=opciones.ventana,
                    constante=opciones.constante,
                    guardar=opciones.guardar_modelo,
                )
        except (OSError, ValueError, OverflowError) as error:
            prevision.exit(1, f"Error: {error}\n")
        except (EOFError, KeyboardInterrupt):
            prevision.exit(1, "\nPrevisión cancelada.\n")
        return

    if opciones.comando == "modelo":
        from desarrolloscrum.consola import (
            ejecutar_carga_modelo,
            ejecutar_ficha_modelo,
        )

        accion = (
            ejecutar_ficha_modelo
            if opciones.accion == "ficha"
            else ejecutar_carga_modelo
        )
        try:
            accion(opciones.ruta)
        except (OSError, ValueError, OverflowError) as error:
            modelo.exit(1, f"Error: {error}\n")
        return

    if opciones.gui:
        from gui.views.vista_prevision import ejecutar_interfaz

        ejecutar_interfaz()
        return

    from gui.views.vista_principal import crear_aplicacion

    crear_aplicacion().run(host="127.0.0.1", port=opciones.port)
