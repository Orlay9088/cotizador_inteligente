"""
Motor de precios (núcleo del sistema).

Es independiente de la interfaz: recibe una configuración y devuelve un
precio con su estado y su origen (trazabilidad).

Prioridad de coincidencia (según el diseño del sistema):
  NIVEL 1  -> Coincidencia exacta (producto + modelo + medidas + material
              + acabado + ciudad + zona + año).
  NIVEL 2  -> Coincidencia por producto + medidas + material + acabado
              (también por referencia cuando el producto es "0").
  NIVEL 3  -> Precio por rango (producto + ancho máximo).
  NIVEL 4  -> Precio manual autorizado.

Regla de oro: NUNCA se inventa un precio. Si no existe, se informa.
"""

import re
from typing import Any

from .database import consultar

CATEGORIAS_RANGO = {"PUERTAS", "PUERTAS CORTAFUEGO"}
CONCEPTO_INSTALACION = "INSTALACION"


def _extraer_ancho_max(registro: dict[str, Any]) -> float | None:
    """Obtiene el ancho máximo a partir del campo RANGO (p. ej. HASTA70 -> 70)."""
    rango = (registro.get("RANGO") or "").upper()
    if "HASTA" in rango:
        m = re.search(r"HASTA\s*([0-9.,]+)", rango)
        if m:
            try:
                return float(m.group(1).replace(",", "."))
            except ValueError:
                return None
    ancho_max = registro.get("ANCHO_MAX") or 0
    return float(ancho_max) if ancho_max else None


def _identificadores(config: dict[str, Any]) -> list[str]:
    """Lista de valores que identifican al producto (nombre y/o referencia)."""
    producto = (config.get("producto") or "").strip()
    referencia = (config.get("referencia") or "").strip()
    ids = []
    if producto:
        ids.append(producto)
    if referencia and referencia not in ids:
        ids.append(referencia)
    return ids


def _es_rango(config: dict[str, Any]) -> bool:
    categoria = (config.get("categoria") or "").upper().strip()
    return categoria in CATEGORIAS_RANGO


def procesar_resultado(registro: dict[str, Any], estado: str, nivel: str) -> dict[str, Any]:
    """Da formato al resultado de la búsqueda con datos de trazabilidad."""
    unidad = registro.get("UNIDAD")
    if not unidad or unidad in ("0", ""):
        unidad = "UND"
    try:
        id_registro = int(float(registro.get("ID")))
    except (TypeError, ValueError):
        id_registro = registro.get("ID")
    return {
        "precio_unitario": float(registro.get("PRECIO") or 0),
        "estado_precio": estado,
        "tipo_precio": registro.get("CONCEPTO_PRECIO") or registro.get("TIPO_TARIFA") or "UNITARIO",
        "fuente_precio": registro.get("FUENTE"),
        "unidad": unidad,
        "nivel": nivel,
        "detalles": {
            "id_registro": id_registro,
            "fila_origen": registro.get("FILA_ORIGEN"),
            "producto": registro.get("PRODUCTO"),
            "referencia": registro.get("REFERENCIA"),
            "acabado": registro.get("ACABADO"),
            "rango": registro.get("RANGO"),
            "ciudad": registro.get("CIUDAD"),
            "zona": registro.get("ZONA"),
            "ano": registro.get("ANO"),
            "material": registro.get("MATERIAL"),
        },
    }


def _buscar_nivel_1(config: dict[str, Any]) -> dict[str, Any] | None:
    """Coincidencia exacta con todos los campos disponibles."""
    modelo = config.get("modelo") or ""
    ciudad = config.get("ciudad") or ""
    zona = config.get("zona")
    ano = config.get("ano") or ""
    if not (modelo or ciudad or zona or ano):
        return None
    filtros = {
        "PRODUCTO": config.get("producto"),
        "MODELO": modelo,
        "ANCHO": config.get("ancho"),
        "ALTO": config.get("alto"),
        "PROFUNDIDAD": config.get("profundidad"),
        "MATERIAL": config.get("material"),
        "ACABADO": config.get("acabado"),
        "CIUDAD": ciudad,
        "ZONA": zona,
        "ANO": ano,
    }
    resultados = consultar(filtros)
    if resultados:
        return resultados[0]
    return None


def _buscar_nivel_2(config: dict[str, Any]) -> dict[str, Any] | None:
    """Producto (o referencia) + medidas + material + acabado."""
    for ident in _identificadores(config):
        resultados = consultar({
            "PRODUCTO": ident,
            "ANCHO": config.get("ancho"),
            "ALTO": config.get("alto"),
            "PROFUNDIDAD": config.get("profundidad"),
            "MATERIAL": config.get("material"),
            "ACABADO": config.get("acabado"),
        })
        if resultados:
            return resultados[0]
        resultados = consultar({
            "REFERENCIA": ident,
            "ANCHO": config.get("ancho"),
            "ALTO": config.get("alto"),
            "PROFUNDIDAD": config.get("profundidad"),
            "ACABADO": config.get("acabado"),
        })
        if resultados:
            return resultados[0]
    return None


def _buscar_nivel_3(config: dict[str, Any]) -> dict[str, Any] | None:
    """Precio por rango: elige la banda más pequeña que contenga el ancho."""
    ancho = config.get("ancho")
    if not ancho:
        return None
    candidatos = []
    for ident in _identificadores(config):
        candidatos += consultar({"REFERENCIA": ident, "TIPO_REGISTRO": "PRODUCTO_PRECIO_RANGO"})
        candidatos += consultar({"PRODUCTO": ident, "TIPO_REGISTRO": "PRODUCTO_PRECIO_RANGO"})
    if not candidatos:
        # Sin tipo de registro: buscar por referencia dentro de categorías de rango
        for ident in _identificadores(config):
            candidatos += consultar({"REFERENCIA": ident, "CONCEPTO_PRECIO": "RANGO_ANCHO"})

    alto = config.get("alto")
    aptos = []
    for c in candidatos:
        c_alto = c.get("ALTO") or 0
        if alto and c_alto and abs(c_alto - alto) > 0.001:
            continue
        ancho_max = _extraer_ancho_max(c)
        if ancho_max is None:
            continue
        if ancho <= ancho_max:
            aptos.append((ancho_max, c))
    if not aptos:
        return None
    aptos.sort(key=lambda t: (t[0], t[1].get("PRECIO") or 0))
    return aptos[0][1]


def _buscar_servicio(config: dict[str, Any]) -> dict[str, Any] | None:
    """
    Precio de servicio/instalación: servicio + ciudad + zona o año.

    Prioridad: por ZONA (si se indica zona) o por AÑO (si se indica año).
    """
    ciudad = config.get("ciudad") or ""
    zona = config.get("zona")
    ano = config.get("ano") or ""

    if zona:
        resultados = consultar({
            "PRODUCTO": config.get("producto"),
            "CIUDAD": ciudad,
            "ZONA": zona,
            "TIPO_TARIFA": "ZONA",
            "CONCEPTO_PRECIO": CONCEPTO_INSTALACION,
        })
        if resultados:
            return resultados[0]
    if ano:
        resultados = consultar({
            "PRODUCTO": config.get("producto"),
            "CIUDAD": ciudad,
            "ANO": str(ano),
            "TIPO_TARIFA": "ANO",
            "CONCEPTO_PRECIO": CONCEPTO_INSTALACION,
        })
        if resultados:
            return resultados[0]
    resultados = consultar({
        "PRODUCTO": config.get("producto"),
        "CIUDAD": ciudad,
        "CONCEPTO_PRECIO": CONCEPTO_INSTALACION,
    })
    if resultados:
        return resultados[0]
    return None


def _buscar_unitario(config: dict[str, Any]) -> dict[str, Any] | None:
    """Accesorios, herrajes y materiales: precio unitario por referencia."""
    for ident in _identificadores(config):
        resultados = consultar({"REFERENCIA": ident})
        if resultados:
            return resultados[0]
    return None


def buscar_precio_producto(config: dict[str, Any]) -> dict[str, Any]:
    """
    Punto de entrada del motor de precios.

    Entrada:
      {
        producto, categoria, referencia, modelo, material, acabado,
        ancho, alto, profundidad, ciudad, zona, ano,
        precio_manual, motivo_precio_manual
      }
    Salida: ver `procesar_resultado`.
    """
    config = config or {}
    tipo = (config.get("tipo") or "").upper()
    concepto = (config.get("concepto") or "").upper()

    # Servicios / instalaciones
    if tipo == "SERVICIO" or concepto == CONCEPTO_INSTALACION:
        registro = _buscar_servicio(config)
        if registro:
            return procesar_resultado(registro, "PRECIO ENCONTRADO", "NIVEL 2")
        return _no_encontrado(config)

    # Accesorios / herrajes / materiales (unitarios por referencia)
    if tipo in ("ACCESORIO", "HERRAJE", "MATERIAL") or config.get("tipo_registro") in (
        "ACCESORIO", "HERRAJE_PRECIO", "MATERIAL_PRECIO"):
        registro = _buscar_unitario(config)
        if registro:
            return procesar_resultado(registro, "PRECIO ENCONTRADO", "NIVEL 2")
        return _no_encontrado(config)

    # Productos por rango (puertas, etc.)
    if _es_rango(config) or config.get("tipo_registro") == "PRODUCTO_PRECIO_RANGO":
        registro = _buscar_nivel_3(config)
        if registro:
            return procesar_resultado(registro, "PRECIO POR RANGO", "NIVEL 3")
        return _no_encontrado(config)

    # Productos normales: NIVEL 1, luego NIVEL 2.
    registro = _buscar_nivel_1(config)
    if registro:
        return procesar_resultado(registro, "PRECIO ENCONTRADO", "NIVEL 1")
    registro = _buscar_nivel_2(config)
    if registro:
        return procesar_resultado(registro, "PRECIO ENCONTRADO", "NIVEL 2")

    # NIVEL 4: precio manual autorizado (nunca automático).
    precio_manual = config.get("precio_manual")
    if precio_manual is not None and precio_manual > 0:
        return {
            "precio_unitario": float(precio_manual),
            "estado_precio": "PRECIO MANUAL",
            "tipo_precio": "MANUAL",
            "fuente_precio": "PRECIO MANUAL AUTORIZADO",
            "unidad": config.get("unidad") or "UND",
            "nivel": "NIVEL 4",
            "detalles": {
                "motivo": config.get("motivo_precio_manual") or "SIN JUSTIFICACIÓN",
                "id_registro": 0,
                "fila_origen": 0,
            },
        }
    return _no_encontrado(config)


def _no_encontrado(config: dict[str, Any]) -> dict[str, Any]:
    producto = config.get("producto") or config.get("referencia") or "PRODUCTO"
    return {
        "precio_unitario": None,
        "estado_precio": "PRECIO NO ENCONTRADO",
        "tipo_precio": "NO APLICA",
        "fuente_precio": "N/A",
        "unidad": "UND",
        "nivel": None,
        "detalles": {},
        "mensaje": (
            f"No existe una configuración exacta para la combinación "
            f"'{producto}'. Puede buscar un precio similar o ingresar un "
            f"precio manual autorizado."
        ),
    }
