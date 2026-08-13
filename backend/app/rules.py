"""
Motor de reglas de negocio.

Las reglas NO están escritas en cada componente: se centralizan aquí para
que puedan evolucionar sin tocar la base ni la interfaz.

Tipos de regla:
  - REGLA_001 PRECIO_PRODUCTO : producto + medida + acabado.
  - REGLA_002 PRECIO_SERVICIO : servicio + ciudad + zona + año.
  - REGLA_003 PRECIO_RANGO     : producto + ancho máximo.
  - REGLA_004 COMPATIBILIDAD   : combos válidos producto/acabado/material.
  - REGLA_005 DESCUENTO        : límites de descuento.
"""

from typing import Any

# Reglas de compatibilidad conocidas (se pueden ampliar en la BD en el futuro).
# Estructura: (CATEGORIA, PRODUCTO) -> acabados permitidos.
_REGLAS_COMPATIBILIDAD = {
    ("MUEBLES ALTOS", "MA 1P BATIENTE LATERAL COMPARTIDO"): ["RH/RH", "STD/STD"],
    ("MUEBLES ALTOS", "MA 2P ABATIBLES LATERAL COMPARTIDO"): ["RH/RH", "STD/STD"],
    ("MUEBLES ALTOS", "MA 2P BATIENTES LATERAL COMPARTIDO"): ["RH/RH", "STD/STD"],
    ("MUEBLES BAJOS", "MB 1P BATIENTE LATERAL COMPARTIDO"): ["RH/RH", "STD/STD"],
    ("MUEBLES BAJOS", "MB 2P BATIENTES LATERAL COMPARTIDO"): ["RH/RH", "STD/STD"],
    ("MUEBLES BAJOS", "MB 2C OLLEROS LATERAL COMPARTIDO"): ["RH/RH", "STD/STD"],
    ("MUEBLES BAJOS", "MB 3C IGUALES LATERAL COMPARTIDO"): ["RH/RH", "STD/STD"],
    ("MUEBLES BAJOS", "MB 4C IGUALES LATERAL COMPARTIDO"): ["RH/RH", "STD/STD"],
}


def validar_compatibilidad(config: dict[str, Any]) -> bool:
    """
    Valida que la combinación producto/acabado sea permitida.

    Si no hay regla registrada para el producto, se asume compatible
    (porque la tabla maestra ya restringe las combinaciones existentes).
    """
    producto = (config.get("producto") or "").upper().strip()
    categoria = (config.get("categoria") or "").upper().strip()
    acabado = (config.get("acabado") or "").upper().strip()

    if not acabado or not producto:
        return True

    permitidos = _REGLAS_COMPATIBILIDAD.get((categoria, producto))
    if permitidos is None:
        return True

    return acabado in permitidos


def validar_descuento(descuento_porcentaje: float, maximo: float | None = None) -> dict[str, Any]:
    """
    Valida el descuento contra el límite configurable.

    Retorna un dict con:
      - permitido: bool
      - requiere_autorizacion: bool
      - mensaje: str
    """
    limite = maximo if maximo is not None else 0.15
    resultado = {
        "permitido": True,
        "requiere_autorizacion": False,
        "mensaje": "",
    }
    if descuento_porcentaje <= limite:
        return resultado
    resultado["permitido"] = False
    resultado["requiere_autorizacion"] = True
    resultado["mensaje"] = (
        f"DESCUENTO SUPERIOR AL PERMITIDO: {descuento_porcentaje:.2%} "
        f"excede el máximo de {limite:.2%}. Requiere autorización."
    )
    return resultado


def validar_configuracion(config: dict[str, Any]) -> dict[str, Any]:
    """
    Aplica todas las validaciones de reglas de negocio a una configuración.
    Devuelve lista de advertencias/errores.
    """
    errores = []
    advertencias = []

    if not validar_compatibilidad(config):
        producto = config.get("producto")
        acabado = config.get("acabado")
        errores.append(
            f"CONFIGURACIÓN NO DISPONIBLE: el acabado '{acabado}' "
            f"no está permitido para el producto '{producto}'."
        )

    cantidad = config.get("cantidad", 1)
    if not isinstance(cantidad, (int, float)) or cantidad <= 0:
        errores.append("CANTIDAD INVÁLIDA: la cantidad debe ser mayor que cero.")

    return {"errores": errores, "advertencias": advertencias}


def describir_regla(nivel: str | None) -> str:
    """Descripción de la regla que encontró el precio."""
    descripciones = {
        "NIVEL 1": "Coincidencia exacta: producto + modelo + medidas + material + acabado + ciudad + zona + año.",
        "NIVEL 2": "Coincidencia: producto + medidas + material + acabado.",
        "NIVEL 3": "Precio por rango: producto + ancho máximo.",
        "NIVEL 4": "Precio manual autorizado.",
    }
    return descripciones.get(nivel, "")
