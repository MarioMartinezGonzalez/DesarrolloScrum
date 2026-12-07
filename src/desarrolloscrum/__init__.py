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
    parser.print_help()
