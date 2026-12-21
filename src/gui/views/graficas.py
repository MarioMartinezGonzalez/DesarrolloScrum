import re
from collections import Counter
from datetime import UTC, datetime
from math import ceil, isfinite, sqrt
from statistics import quantiles

from data.carga_csv import MESES

PUNTOS_LINEA = 600
CATEGORIAS_VISIBLES = 60
RANGO_HORARIO = re.compile(
    r"(?:[a-z]{3}\s*\|\s*)?([01]?\d|2[0-3])[-.](\d{2})", re.IGNORECASE
)


def numero_csv(celda: str | float) -> float | None:
    """Interpreta una celda como número finito, con coma o punto decimal."""
    try:
        valor = float(str(celda).strip().replace(",", "."))
    except ValueError:
        return None
    return valor if isfinite(valor) else None


def preparar_grafica(cabecera: list[str], filas: list) -> tuple[dict, list[int]]:
    """Identifica los ejes y devuelve datos graficables e índices numéricos."""
    etiquetas = [str(fila[0]).strip() for fila in filas]
    valores = [[numero_csv(celda) for celda in columna] for columna in zip(*filas)]
    numericas = [
        i for i, columna in enumerate(valores) if any(v is not None for v in columna)
    ]
    medidas = [i for i in numericas if i and not _es_identificador(cabecera[i])]
    temporal = _posiciones_temporales(etiquetas, cabecera[0])
    if temporal is not None and medidas:
        tipo = "linea"
        series = _series_por_columna(cabecera, valores, medidas)
    else:
        fechas_columnas = [(i, _instante(cabecera[i])) for i in medidas]
        fechas_columnas = [
            (i, fecha) for i, fecha in fechas_columnas if fecha is not None
        ]
        if len(fechas_columnas) >= 2 and len(fechas_columnas) * 2 >= len(medidas):
            tipo = "linea"
            temporal = [fecha for _, fecha in fechas_columnas]
            series = [
                (etiqueta, [valores[i][fila] for i, _ in fechas_columnas])
                for fila, etiqueta in enumerate(etiquetas)
            ]
            etiquetas = [cabecera[i] for i, _ in fechas_columnas]
        elif medidas and any(valor is None for valor in valores[0]):
            tipo = "barras"
            series = _series_por_columna(cabecera, valores, medidas)
        else:
            indices = [i for i in numericas if not _es_identificador(cabecera[i])]
            series = _series_por_columna(cabecera, valores, indices)
            muestras = max(
                (sum(v is not None for v in datos) for _, datos in series), default=0
            )
            tipo = "caja" if 5 <= muestras <= 10 else "histograma"

    if tipo == "linea":
        orden = sorted(range(len(etiquetas)), key=temporal.__getitem__)
        muestra = (
            [
                orden[i * (len(orden) - 1) // (PUNTOS_LINEA - 1)]
                for i in range(PUNTOS_LINEA)
            ]
            if len(orden) > PUNTOS_LINEA
            else orden
        )
    else:
        muestra = (
            range(min(len(etiquetas), CATEGORIAS_VISIBLES)) if tipo == "barras" else []
        )

    graficables = []
    for nombre, datos in series:
        presentes = [valor for valor in datos if valor is not None]
        if presentes:
            graficables.append(
                {
                    "nombre": nombre,
                    "valores": [datos[i] for i in muestra],
                    "histograma": _histograma(presentes),
                    "caja": _caja(presentes) if len(presentes) >= 4 else None,
                }
            )

    tabla_numericas = [i for i in numericas if i or tipo not in {"barras", "linea"}]
    return {
        "tipo": tipo,
        "etiquetas": [etiquetas[i] for i in muestra],
        "posiciones": [temporal[i] for i in muestra] if tipo == "linea" else [],
        "categorias": len(etiquetas),
        "series": graficables,
    }, tabla_numericas


def _series_por_columna(cabecera, valores, indices):
    repetidos = Counter(cabecera)
    apariciones = Counter()
    series = []
    for i in indices:
        nombre = cabecera[i]
        apariciones[nombre] += 1
        etiqueta = (
            f"{nombre} ({apariciones[nombre]})" if repetidos[nombre] > 1 else nombre
        )
        series.append((etiqueta, valores[i]))
    return series


def _es_identificador(nombre: str) -> bool:
    clave = nombre.casefold().strip()
    return clave in {"id", "índice", "index", "registro"} or clave.endswith("(hc-key)")


def _instante(etiqueta: str) -> int | None:
    texto = etiqueta.strip().casefold()
    if re.fullmatch(r"(?:18|19|20|21)\d{2}", texto):
        return datetime(int(texto), 1, 1).toordinal() * 86400
    mes_anio = re.fullmatch(r"([a-z]+)/(\d{2}|\d{4})", texto)
    anio_mes = re.fullmatch(r"(\d{4})\s+([a-z]+)", texto)
    if mes_anio or anio_mes:
        mes, anio = mes_anio.groups() if mes_anio else reversed(anio_mes.groups())
        if mes[:3] in MESES:
            anio = f"20{anio}" if len(anio) == 2 else anio
            try:
                return datetime(int(anio), int(MESES[mes[:3]]), 1).toordinal() * 86400
            except ValueError:
                return None
    fecha = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+-\s+\([\d-]+\))?", texto)
    if fecha:
        dia, mes, anio = (int(parte) for parte in fecha.groups())
        try:
            return datetime(anio, mes, dia).toordinal() * 86400
        except ValueError:
            return None
    if not re.match(r"^\d{4}-\d{2}(?:-\d{2}|$)", texto):
        return None
    try:
        iso = texto + "-01" if len(texto) == 7 else texto.upper()
        fecha_iso = datetime.fromisoformat(iso)
    except ValueError:
        return None
    if fecha_iso.tzinfo is not None:
        fecha_iso = fecha_iso.astimezone(UTC)
    return (
        fecha_iso.toordinal() * 86400
        + fecha_iso.hour * 3600
        + fecha_iso.minute * 60
        + fecha_iso.second
    )


def _posiciones_temporales(etiquetas: list[str], cabecera: str) -> list[int] | None:
    if not etiquetas:
        return None
    fechas = [_instante(etiqueta) for etiqueta in etiquetas]
    if all(fecha is not None for fecha in fechas):
        return fechas
    etiquetas_min = [etiqueta.casefold() for etiqueta in etiquetas]
    if cabecera.casefold() in {"mes", "meses"}:
        if all(etiqueta[:3] in MESES for etiqueta in etiquetas_min):
            return [int(MESES[etiqueta[:3]]) for etiqueta in etiquetas_min]
        if etiquetas_min == list("efmamjjasond"):
            return list(range(12))
    horas = [RANGO_HORARIO.fullmatch(etiqueta) for etiqueta in etiquetas]
    if all(horas):
        if any("|" in etiqueta for etiqueta in etiquetas):
            return list(range(len(etiquetas)))
        return [int(hora[1]) for hora in horas]
    if cabecera.casefold() in {"hora", "horas"} and all(
        e.isdecimal() for e in etiquetas
    ):
        return [int(etiqueta) for etiqueta in etiquetas]
    return None


def _histograma(valores: list[float]) -> list[dict]:
    minimo, maximo = min(valores), max(valores)
    if minimo == maximo:
        return [{"inicio": minimo, "fin": maximo, "frecuencia": len(valores)}]
    escala = max(abs(minimo), abs(maximo))
    desde, hasta = minimo / escala, maximo / escala
    cantidad = min(18, ceil(sqrt(len(valores))))
    paso = (hasta - desde) / cantidad
    if not paso:  # pragma: no cover - con valores finitos nunca se anula
        return [{"inicio": minimo, "fin": maximo, "frecuencia": len(valores)}]
    frecuencias = [0] * cantidad
    for valor in valores:
        indice = min(cantidad - 1, int((valor / escala - desde) / paso))
        frecuencias[indice] += 1
    limites = (
        [minimo] + [(desde + paso * i) * escala for i in range(1, cantidad)] + [maximo]
    )
    return [
        {"inicio": limites[i], "fin": limites[i + 1], "frecuencia": frecuencia}
        for i, frecuencia in enumerate(frecuencias)
    ]


def _caja(valores: list[float]) -> dict:
    escala = max(map(abs, valores)) or 1
    cuartil_1, mediana, cuartil_3 = quantiles(
        [v / escala for v in valores], method="inclusive"
    )
    rango = (cuartil_3 - cuartil_1) * 1.5
    centrales = [
        v for v in valores if cuartil_1 - rango <= v / escala <= cuartil_3 + rango
    ]
    inferior, superior = min(centrales), max(centrales)
    extremos = sorted(v for v in valores if v < inferior or v > superior)
    return {
        "cuartil_1": cuartil_1 * escala,
        "mediana": mediana * escala,
        "cuartil_3": cuartil_3 * escala,
        "inferior": inferior,
        "superior": superior,
        "extremos": extremos if len(extremos) <= 48 else extremos[:24] + extremos[-24:],
    }
