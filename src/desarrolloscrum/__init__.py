from argparse import ArgumentParser
from importlib.metadata import version


def main() -> None:
    """Ejecuta el punto de entrada instalado por el proyecto."""
    parser = ArgumentParser(
        description="Previsión y visualización de la demanda eléctrica."
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {version('desarrolloscrum')}"
    )
    parser.parse_args()

    try:
        from tkinter import TclError
    except ImportError:
        parser.exit(
            1, "La interfaz gráfica requiere una instalación de Python con Tkinter.\n"
        )

    from gui.views.vista_principal import abrir_vista_principal

    try:
        abrir_vista_principal()
    except TclError as error:
        parser.exit(
            1, f"No se pudo abrir la ventana. Comprueba la sesión gráfica.\n{error}\n"
        )
