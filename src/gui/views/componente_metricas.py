from html import escape
from typing import Any

ORDEN_METRICAS = ("MAE", "RMSE", "MAPE")

DESCRIPCIONES_METRICAS = {
    "MAE": "Error Absoluto Medio",
    "RMSE": "Raíz del Error Cuadrático Medio",
    "MAPE": "Error Porcentual Absoluto Medio",
}


def formatear_numero_es(valor: float) -> str:
    """Formatea un número al estándar español (punto de miles y coma decimal)."""
    texto = f"{float(valor):,.2f}"
    return texto.replace(",", "_").replace(".", ",").replace("_", ".")


def formatear_valor_metrica(nombre: str, valor: float | None) -> str:
    """Convierte el valor numérico de una métrica en texto legible para el visor web."""
    if valor is None:
        return "--"

    clave = nombre.strip().upper()
    numero = float(valor)
    if clave == "MAPE":
        porcentaje = numero * 100 if abs(numero) <= 1.0 else numero
        return f"{formatear_numero_es(porcentaje)} %"
    return formatear_numero_es(numero)


def construir_tarjetas_metricas(
    metricas: dict[str, Any] | None,
) -> list[dict[str, str]]:
    """Prepara la estructura visual de tarjetas para MAE, RMSE y MAPE."""
    datos = metricas or {}
    tarjetas: list[dict[str, str]] = []

    for clave in ORDEN_METRICAS:
        valor_crudo = datos.get(clave)
        if valor_crudo is None:
            valor_crudo = datos.get(clave.lower())

        tarjetas.append(
            {
                "codigo": clave,
                "titulo": DESCRIPCIONES_METRICAS[clave],
                "valor_formateado": formatear_valor_metrica(clave, valor_crudo),
            }
        )

    return tarjetas


def renderizar_panel_metricas_html(metricas: dict[str, Any] | None) -> str:
    """Genera el bloque HTML con las tarjetas de MAE, RMSE y MAPE para Flask."""
    tarjetas = construir_tarjetas_metricas(metricas)
    bloques_html = [
        (
            '<section id="panel-metricas" class="panel-metricas" '
            'aria-label="Métricas de error del modelo">'
        )
    ]

    for tarjeta in tarjetas:
        codigo = escape(tarjeta["codigo"])
        titulo = escape(tarjeta["titulo"])
        valor = escape(tarjeta["valor_formateado"])
        bloques_html.append(
            f'  <article class="tarjeta-metrica" data-metrica="{codigo}">\n'
            f'    <span class="metrica-codigo">{codigo}</span>\n'
            f'    <strong class="metrica-valor">{valor}</strong>\n'
            f'    <small class="metrica-descripcion">{titulo}</small>\n'
            f"  </article>"
        )

    bloques_html.append("</section>")
    return "\n".join(bloques_html)
