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
    comandos = parser.add_subparsers(dest="comando")
    prevision = comandos.add_parser(
        "prevision", help="Preprocesar y evaluar un CSV de demanda en la consola."
    )
    prevision.add_argument("csv", type=Path, help="Ruta del CSV de demanda real.")
    opciones = parser.parse_args()

    if opciones.comando == "prevision":
        from desarrolloscrum.consola import ejecutar_prevision

        try:
            ejecutar_prevision(opciones.csv)
        except (OSError, ValueError, OverflowError) as error:
            prevision.exit(1, f"Error: {error}\n")
        except (EOFError, KeyboardInterrupt):
            prevision.exit(1, "\nPrevisión cancelada.\n")
        return

    from gui.views.vista_principal import crear_aplicacion

    crear_aplicacion().run(host="127.0.0.1", port=opciones.port)
