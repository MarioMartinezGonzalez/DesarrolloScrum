import re
from pathlib import Path

import pandas as pd

from data.carga_csv import leer_demanda_csv
from data.preprocesado import preprocesar_demanda
from data.serie_temporal import separar_ventanas
from models.prevision import entrenar_modelos, errores, pronosticar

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


def ejecutar_prevision(ruta: Path) -> None:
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
    for nombre, modelo in modelos.items():
        prediccion_train = modelo.predecir(ejemplos)
        prediccion_test = pd.Series(
            pronosticar(modelo, entrenamiento["demanda"], len(test)),
            index=observadas.index,
        )
        print(
            f"{nombre} | Entrenamiento: {errores(ejemplos['demanda'], prediccion_train)}"
        )
        print(
            f"{nombre} | Test: {errores(observadas[evaluables], prediccion_test[evaluables])}"
        )
