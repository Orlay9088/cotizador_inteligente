"""
Configuración del proyecto.

Centraliza rutas y parámetros. Cambiar precios o parámetros NO requiere
modificar código: todo se lee de la base de datos (tabla `parametros`) y
del catálogo (`catalog.json`).
"""

import json
import logging
import sqlite3
from functools import lru_cache
from pathlib import Path

logger = logging.getLogger(__name__)

RUTA_RAIZ = Path(__file__).resolve().parents[2]
RUTA_DATA = RUTA_RAIZ / "data"
RUTA_DB = RUTA_DATA / "cotizador.db"
RUTA_CATALOGO = RUTA_DATA / "catalog.json"
RUTA_FRONTEND = RUTA_RAIZ / "frontend"
RUTA_PLANTILLA = RUTA_RAIZ / "frontend" / "plantilla_cotizacion.html"

PUERTO_DEFAULT = 8080
ORIGENES_PERMITIDOS = [
    f"http://127.0.0.1:{PUERTO_DEFAULT}",
    f"http://localhost:{PUERTO_DEFAULT}",
]

PARAMETROS_POR_DEFECTO = {
    "EMPRESA": "INTERDOORS S.A.S",
    "CIUDAD_DEFAULT": "MEDELLIN",
    "ZONA_DEFAULT": 1,
    "ANO_DEFAULT": 2026,
    "IVA": 0.19,
    "MARGEN_DEFAULT": 0.35,
    "DESCUENTO_MAXIMO": 0.15,
    "MODALIDAD_UTILIDAD": "MARGEN",
    "CIF": 0.0,
    "MONEDA": "COP",
    "DECIMALES": 0,
}


@lru_cache(maxsize=1)
def cargar_catalogo():
    """Carga el catálogo de filtros dependientes (archivo JSON), en caché.

    El catálogo solo cambia al reimportar el Excel; el servidor se reinicia
    después de una importación (ver README), por eso la caché es segura.
    """
    with open(RUTA_CATALOGO, encoding="utf-8") as f:
        return json.load(f)


@lru_cache(maxsize=1)
def parametros_del_sistema():
    """
    Lee los parámetros de la tabla `parametros` de la base de datos y los
    fusiona con los valores por defecto. El Excel es la fuente maestra.
    El resultado queda en caché hasta que el servidor se reinicie.
    """
    parametros = dict(PARAMETROS_POR_DEFECTO)
    try:
        conn = sqlite3.connect(RUTA_DB)
        cur = conn.cursor()
        for nombre, valor in cur.execute("SELECT PARAMETRO, VALOR FROM parametros").fetchall():
            clave = nombre.strip().upper()
            if clave in parametros:
                v = valor
                try:
                    if clave in ("IVA", "MARGEN_DEFAULT", "CIF", "DESCUENTO_MAXIMO"):
                        v = float(valor)
                    elif clave in ("ZONA_DEFAULT", "ANO_DEFAULT"):
                        v = int(float(valor))
                except (TypeError, ValueError):
                    pass
                parametros[clave] = v
        conn.close()
    except (OSError, sqlite3.Error) as e:
        # La base puede faltar antes de la primera importación; se usan los
        # valores por defecto. No es un error fatal.
        logger.debug("No se pudieron leer los parámetros del sistema: %s", e)
    return parametros


def garantizar_rutas():
    for ruta in (RUTA_DATA, RUTA_FRONTEND):
        ruta.mkdir(parents=True, exist_ok=True)
