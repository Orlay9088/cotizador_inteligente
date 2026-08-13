"""
Motor financiero.

Cálculos de subtotales, descuentos, utilidad (margen/markup), IVA y precio
final. Todos los parámetros son configurables desde la tabla `parametros`.

Cadena de cálculo (diseño del sistema):
    SUBTOTAL PRODUCTOS + COMPONENTES + SERVICIOS + TRANSPORTE
    - DESCUENTO
    = BASE
    + UTILIDAD (MARGEN o MARKUP)
    = BASE IMPONIBLE
    + IVA
    = PRECIO FINAL
"""

from typing import Any

from .config import parametros_del_sistema


def total_linea(precio_unitario: float, cantidad: float) -> float:
    return round(precio_unitario * cantidad, 2)


def calcular_utilidad(base: float, porcentaje: float, modalidad: str) -> float:
    """
    MARGEN:  precio = costo / (1 - margen)  -> utilidad = base * margen / (1 - margen)
    MARKUP:  precio = costo * (1 + markup)  -> utilidad = base * markup
    """
    if porcentaje <= 0:
        return 0.0
    if modalidad == "MARKUP":
        return round(base * porcentaje, 2)
    # MARGEN: el porcentaje se aplica sobre el precio de venta.
    if porcentaje >= 1:
        return 0.0
    return round(base * porcentaje / (1 - porcentaje), 2)


def calcular_cotizacion(
    lineas: list[dict[str, Any]],
    descuento: float = 0.0,
    descuento_tipo: str = "PORCENTAJE",
    utilidad: float | None = None,
    modalidad_utilidad: str | None = None,
    incluir_iva: bool = True,
) -> dict[str, Any]:
    """
    Calcula todos los totales de la cotización.

    Args:
        lineas: listas con claves `total` (cada línea ya tiene total).
        descuento: valor o porcentaje según `descuento_tipo`.
        utilidad: porcentaje; si es None se usa MARGEN_DEFAULT.
    """
    parametros = parametros_del_sistema()

    if modalidad_utilidad is None:
        modalidad_utilidad = parametros.get("MODALIDAD_UTILIDAD", "MARGEN")
    if utilidad is None:
        utilidad = parametros.get("MARGEN_DEFAULT", 0.35)

    subtotal = round(sum(float(l.get("total", 0)) for l in lineas), 2)

    if descuento_tipo == "VALOR":
        valor_descuento = round(float(descuento), 2)
        porcentaje_descuento = round(valor_descuento / subtotal, 4) if subtotal else 0.0
    else:
        porcentaje_descuento = float(descuento) / 100.0
        valor_descuento = round(subtotal * porcentaje_descuento, 2)

    base_descuento = round(subtotal - valor_descuento, 2)

    utilidad_porcentaje = float(utilidad) / 100.0 if utilidad > 1 else float(utilidad)
    valor_utilidad = calcular_utilidad(base_descuento, utilidad_porcentaje, modalidad_utilidad)
    base_imponible = round(base_descuento + valor_utilidad, 2)

    iva_porcentaje = float(parametros.get("IVA", 0.19))
    iva = round(base_imponible * iva_porcentaje, 2) if incluir_iva else 0.0
    total = round(base_imponible + iva, 2)

    return {
        "subtotal": subtotal,
        "descuento": valor_descuento,
        "descuento_porcentaje": round(porcentaje_descuento * 100, 2),
        "base_descuento": base_descuento,
        "utilidad": valor_utilidad,
        "utilidad_porcentaje": round(utilidad_porcentaje * 100, 2),
        "modalidad_utilidad": modalidad_utilidad,
        "base_imponible": base_imponible,
        "iva": iva,
        "iva_porcentaje": round(iva_porcentaje * 100, 2),
        "total": total,
    }


def formatear_moneda(valor: float, moneda: str = "COP") -> str:
    """Formatea un número como moneda COP."""
    try:
        return f"${valor:,.0f}".replace(",", ".")
    except (TypeError, ValueError):
        return "$0"
