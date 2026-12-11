from hashlib import sha256
from pathlib import Path
from typing import Any

import joblib

from models.modelo_demanda import ModeloDemanda

FORMATO_ARTEFACTO = "mlsoft-modelo-demanda-v1"
EXTENSION_PERMITIDA = ".joblib"


def guardar_modelo(
    modelo: ModeloDemanda,
    ruta: str | Path,
    *,
    descripcion: str,
    paso_temporal: str,
    variable_observada: str = "demanda",
    metricas: dict[str, float] | None = None,
) -> Path:
    """Serializa un ModeloDemanda entrenado junto con sus metadatos y firma SHA-256.

    Lanza ValueError si el modelo no está entrenado, faltan metadatos obligatorios
    o la extensión del archivo no es ``.joblib``.
    """
    if not isinstance(modelo, ModeloDemanda):
        raise TypeError("El objeto a guardar debe ser una instancia de ModeloDemanda.")
    if not getattr(modelo, "_entrenado", False):
        raise ValueError("No se puede guardar un modelo que no ha sido entrenado.")
    if (
        not descripcion.strip()
        or not paso_temporal.strip()
        or not variable_observada.strip()
    ):
        raise ValueError(
            "La descripción, el paso temporal y la variable observada son obligatorios."
        )

    destino = Path(ruta)
    if destino.suffix.lower() != EXTENSION_PERMITIDA:
        raise ValueError(
            f"Formato no soportado ({destino.suffix}). Usa la extensión {EXTENSION_PERMITIDA}."
        )

    destino.parent.mkdir(parents=True, exist_ok=True)

    metadatos: dict[str, Any] = {
        "descripcion": descripcion.strip(),
        "paso_temporal": paso_temporal.strip(),
        "variable_observada": variable_observada.strip(),
        "metodo_predictivo": type(modelo.modelo).__name__,
        "hiperparametros": modelo.modelo.get_params(),
        "retardos": list(modelo.columnas_caracteristicas),
        "metricas": dict(metricas) if metricas is not None else {},
    }

    artefacto = {
        "formato": FORMATO_ARTEFACTO,
        "modelo": modelo,
        "metadatos": metadatos,
    }

    joblib.dump(artefacto, destino)

    huella = _calcular_sha256(destino)
    _ruta_huella(destino).write_text(huella, encoding="utf-8")

    return destino


def cargar_modelo(
    ruta: str | Path,
    *,
    directorio_confianza: str | Path | None = None,
    verificar_integridad: bool = True,
) -> dict[str, Any]:
    """Recupera un ModeloDemanda y sus metadatos desde un archivo ``.joblib`` de confianza.

    Devuelve un diccionario con las claves ``modelo`` (``ModeloDemanda``) y
    ``metadatos`` (``dict``). Lanza ``FileNotFoundError`` si no existe o
    ``ValueError`` si el archivo no es de confianza, está corrupto o es inválido.
    """
    origen = Path(ruta)
    if not origen.is_file():
        raise FileNotFoundError(f"No se encontró el archivo del modelo: {origen}")
    if origen.suffix.lower() != EXTENSION_PERMITIDA:
        raise ValueError(
            f"Extensión no permitida ({origen.suffix}). Solo se admiten archivos {EXTENSION_PERMITIDA}."
        )

    if directorio_confianza is not None:
        base_segura = Path(directorio_confianza).resolve()
        if base_segura not in origen.resolve().parents:
            raise ValueError(
                "El archivo está fuera del directorio de artefactos de confianza."
            )

    if verificar_integridad:
        fichero_huella = _ruta_huella(origen)
        if not fichero_huella.is_file():
            raise ValueError(
                "Falta el archivo de verificación de integridad (.sha256) del modelo."
            )
        huella_esperada = fichero_huella.read_text(encoding="utf-8").strip()
        if _calcular_sha256(origen) != huella_esperada:
            raise ValueError(
                "El archivo del modelo está corrupto o ha sido modificado (SHA-256 no coincide)."
            )

    try:
        artefacto = joblib.load(origen)
    except Exception as error:
        raise ValueError(
            f"El archivo del modelo está corrupto o no se pudo deserializar: {origen}"
        ) from error

    if (
        not isinstance(artefacto, dict)
        or artefacto.get("formato") != FORMATO_ARTEFACTO
        or not isinstance(artefacto.get("modelo"), ModeloDemanda)
        or not isinstance(artefacto.get("metadatos"), dict)
    ):
        raise ValueError("El contenido del archivo no corresponde a un modelo válido.")

    modelo_recuperado: ModeloDemanda = artefacto["modelo"]
    if not getattr(modelo_recuperado, "_entrenado", False):
        raise ValueError("El modelo recuperado no se encuentra entrenado.")

    return {
        "modelo": modelo_recuperado,
        "metadatos": artefacto["metadatos"],
    }


def _ruta_huella(ruta_modelo: Path) -> Path:
    return ruta_modelo.with_name(f"{ruta_modelo.name}.sha256")


def _calcular_sha256(ruta_archivo: Path) -> str:
    hasher = sha256()
    with ruta_archivo.open("rb") as f:
        for bloque in iter(lambda: f.read(65536), b""):
            hasher.update(bloque)
    return hasher.hexdigest()
