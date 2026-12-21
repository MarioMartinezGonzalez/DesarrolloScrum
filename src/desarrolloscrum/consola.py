import re
from pathlib import Path

import pandas as pd

from data.carga_csv import leer_demanda_csv
from data.preprocesado import preprocesar_demanda
from data.serie_temporal import separar_ventanas
from gui.controllers.controlador_prevision import (
    ControladorPrevision,
    formatear_metricas,
    interpretar_duracion,
    interpretar_ventana,
)
from models.artefacto import (
    ArtefactoModelo,
    cargar_modelos,
    construir_ficha,
    guardar_modelos,
)
from models.modelo_demanda import ModeloDemanda
from models.prevision import entrenar_modelos, errores, pronosticar
from utils.metricas import calcular_metricas

UNIDADES = {
    "hora": "hours",
    "día": "days",
    "dia": "days",
    "mes": "months",
    "año": "years",
}


def _duracion(texto: str) -> dict[str, int]:
    coincidencia = re.fullmatch(
        r"([1-9][0-9]*)\s+(hora|día|dia|mes|año)(?:es|s)?", texto.strip().casefold()
    )
    if coincidencia is None:
        raise ValueError(
            "Introduce una duración como «12 meses», «7 días» o «24 horas»."
        )
    cantidad, unidad = coincidencia.groups()
    return {UNIDADES[unidad]: int(cantidad)}


def _preprocesar(datos: pd.DataFrame) -> pd.DataFrame:
    metodos = {"1": "eliminar", "2": "media", "3": "mediana", "4": "constante"}
    print(
        f"Valores de demanda inexistentes o inválidos: {datos['demanda'].isna().sum()}"
    )
    if not datos["demanda"].isna().any():
        return preprocesar_demanda(datos, "eliminar")

    while True:
        print("1. Eliminar filas   2. Media móvil   3. Mediana móvil   4. Constante")
        metodo = metodos.get(input("Elige una opción [1-4]: ").strip())
        try:
            if metodo is None:
                raise ValueError("Elige una opción del 1 al 4.")
            ventana = None
            constante = None
            if metodo in ("media", "mediana"):
                duracion = _duracion(input("Ventana previa (p. ej. 7 días): "))
                if "months" in duracion or "years" in duracion:
                    raise ValueError("Expresa la ventana de relleno en horas o días.")
                ventana = pd.Timedelta(**duracion)
            if metodo == "constante":
                texto = input("Valor para rellenar la demanda: ").strip()
                try:
                    constante = float(texto.replace(",", "."))
                except ValueError as error:
                    raise ValueError("Introduce un valor numérico.") from error
            if input("¿Aplicar el preprocesado? [s/N]: ").strip().casefold() not in (
                "s",
                "sí",
                "si",
            ):
                continue
            return preprocesar_demanda(
                datos, metodo, ventana=ventana, constante=constante
            )
        except (ValueError, OverflowError) as error:
            print(f"Error de preprocesado: {error}")


def _guardar_si_procede(
    destino: Path | None,
    modelos: dict[str, ModeloDemanda],
    metricas: dict[str, dict[str, dict[str, float]]],
    entrenamiento: pd.DataFrame,
    origen: Path,
) -> None:
    """Guarda los modelos entrenados con su ficha si se indicó una ruta."""
    if destino is None:
        return
    fichas = {
        nombre: construir_ficha(
            nombre,
            modelo,
            origen=origen,
            entrenamiento=entrenamiento,
            metricas=metricas[nombre],
        )
        for nombre, modelo in modelos.items()
    }
    guardada = guardar_modelos(destino, ArtefactoModelo(fichas=fichas, modelos=modelos))
    print(f"Modelo guardado en {guardada}.")


def ejecutar_prevision(ruta: Path, *, guardar: Path | None = None) -> None:
    if ruta.suffix.casefold() != ".csv":
        raise ValueError("Selecciona un fichero con extensión .csv.")
    datos = leer_demanda_csv(ruta)
    if datos.empty:
        raise ValueError("El CSV no contiene observaciones de demanda.")
    print("Primeras filas de la demanda real:")
    print(datos.head().to_string(index=False))
    if datos["fecha"].isna().any() or datos["fecha"].duplicated().any():
        raise ValueError(
            "Hay fechas inválidas o duplicadas. Corrige el CSV y vuelve a cargarlo."
        )
    limpios = _preprocesar(datos)
    print(f"Preprocesado completado: {len(limpios)} filas.")
    duracion_entrenamiento = pd.DateOffset(
        **_duracion(input("Duración de entrenamiento (p. ej. 12 meses): "))
    )
    duracion_test = pd.DateOffset(
        **_duracion(input("Duración de test (p. ej. 1 mes): "))
    )
    entrenamiento, test = separar_ventanas(
        limpios, duracion_entrenamiento, duracion_test, datos["fecha"]
    )
    print(
        f"Separación completada: {len(entrenamiento)} filas de entrenamiento y {len(test)} de test."
    )

    observadas = datos.set_index("fecha")["demanda"].reindex(test["fecha"])
    evaluables = observadas.notna()
    if not evaluables.any():
        raise ValueError(
            "La ventana de test no contiene demanda observada para evaluar."
        )
    modelos, ejemplos = entrenar_modelos(entrenamiento)
    print(f"Observaciones reales para evaluar el test: {int(evaluables.sum())}.")
    metricas: dict[str, dict[str, dict[str, float]]] = {}
    for nombre, modelo in modelos.items():
        prediccion_train = modelo.predecir(ejemplos)
        prediccion_test = pd.Series(
            pronosticar(modelo, entrenamiento["demanda"], len(test)),
            index=observadas.index,
        )
        metricas[nombre] = {
            "Entrenamiento": calcular_metricas(ejemplos["demanda"], prediccion_train),
            "Test": calcular_metricas(
                observadas[evaluables], prediccion_test[evaluables]
            ),
        }
        print(
            f"{nombre} | Entrenamiento: {errores(ejemplos['demanda'], prediccion_train)}"
        )
        print(
            f"{nombre} | Test: {errores(observadas[evaluables], prediccion_test[evaluables])}"
        )
    _guardar_si_procede(guardar, modelos, metricas, entrenamiento, ruta)


def _validar_opciones(
    metodo: str,
    ventana: pd.Timedelta | None,
    constante: float | None,
) -> None:
    if metodo not in ("eliminar", "media", "mediana", "constante"):
        raise ValueError("Elige eliminar, media, mediana o constante para los nulos.")
    if metodo in ("media", "mediana"):
        if ventana is None:
            raise ValueError(
                "Indica --ventana (p. ej. «7 días») para media o mediana móvil."
            )
        if constante is not None:
            raise ValueError("--constante solo se usa con el método constante.")
    elif metodo == "constante":
        if constante is None:
            raise ValueError("Indica --constante para rellenar la demanda.")
        if ventana is not None:
            raise ValueError("--ventana solo se usa con media o mediana móvil.")
    elif ventana is not None or constante is not None:
        raise ValueError(
            "--ventana y --constante requieren media, mediana o constante."
        )


def ejecutar_prevision_no_interactiva(
    ruta: Path,
    *,
    entrenamiento: str,
    test: str,
    metodo: str = "eliminar",
    ventana: str | None = None,
    constante: float | None = None,
    guardar: Path | None = None,
) -> None:
    """Ejecuta el flujo completo sin preguntas, apto para scripts."""
    duracion_entrenamiento = interpretar_duracion(entrenamiento)
    duracion_test = interpretar_duracion(test)
    ventana_previa = interpretar_ventana(ventana) if ventana is not None else None
    _validar_opciones(metodo, ventana_previa, constante)

    controlador = ControladorPrevision()
    resumen = controlador.cargar(ruta)
    print(
        f"CSV: {ruta} · {resumen.filas} filas · {resumen.nulos} nulos · "
        f"{resumen.inicio:%d/%m/%Y} – {resumen.fin:%d/%m/%Y}"
    )
    filas = controlador.preprocesar(metodo, ventana=ventana_previa, constante=constante)
    resultado = controlador.ejecutar(duracion_entrenamiento, duracion_test)
    print(
        f"Preprocesado ({metodo}): {filas} filas · "
        f"Entrenamiento: {len(resultado.entrenamiento)} · "
        f"Test: {len(resultado.test)}"
    )
    print(formatear_metricas(resultado))
    _guardar_si_procede(
        guardar, resultado.modelos, resultado.metricas, resultado.entrenamiento, ruta
    )


def ejecutar_carga_modelo(ruta: Path) -> None:
    """Carga en la consola un modelo guardado y resume su contenido."""
    while True:
        try:
            if ruta.suffix.lower() == ".joblib":
                from models.persistencia import cargar_modelo

                datos = cargar_modelo(ruta, directorio_confianza=Path("data/modelos"))
                print(f"Modelo cargado desde {ruta}")
                for clave, valor in datos["metadatos"].items():
                    print(f"{clave.replace('_', ' ').capitalize()}: {valor}")
                return
            artefacto = cargar_modelos(ruta)
            break
        except (ValueError, OSError) as error:
            print(error)
            try:
                alternativa = input(
                    "Otra ruta de modelo de confianza (Intro para cancelar): "
                ).strip()
            except (EOFError, OSError, KeyboardInterrupt):
                raise error from None
            if not alternativa:
                raise
            ruta = Path(alternativa)
    print(
        f"Modelo cargado desde {ruta}: {len(artefacto.modelos)} modelo(s) "
        f"({', '.join(artefacto.nombres)})."
    )
    print(artefacto.ficha)


def ejecutar_ficha_modelo(ruta: Path) -> None:
    """Muestra en la consola la ficha de los modelos guardados."""
    print(cargar_modelos(ruta).ficha)
