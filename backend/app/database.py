"""
Capa de acceso a datos.

Lee exclusivamente de la base SQLite `cotizador.db` que se genera desde el
Excel mediante `data/import_excel.py`. Toda consulta aquí es de solo lectura;
la información maestra vive en el archivo de origen.

Regla de oro: si un precio no está en la base, el sistema NO lo inventa.
"""

import sqlite3
from typing import Any

from .config import RUTA_DB
from .schema import COLUMNAS_BD_COTIZADOR


def _conectar():
    return sqlite3.connect(RUTA_DB)


def _fila_a_dict(fila, columnas):
    return {col: valor for col, valor in zip(columnas, fila)}


def consultar(filtros: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """
    Consulta la tabla maestra con filtros flexibles.

    Regla de coincidencia:
      - Un filtro con valor None, 0, "" o "0" NO se aplica (se ignora).
      - Los demás filtros deben coincidir exactamente.
    """
    filtros = filtros or {}
    where = []
    valores = []
    for clave, valor in filtros.items():
        if valor is None or valor == "" or valor == 0 or valor == "0":
            continue
        if clave not in COLUMNAS_BD_COTIZADOR:
            continue
        where.append(f'"{clave}" = ?')
        valores.append(valor)
    sql = "SELECT * FROM bd_cotizador"
    if where:
        sql += " WHERE " + " AND ".join(where)
    sql += " ORDER BY PRECIO ASC"
    conn = _conectar()
    try:
        filas = conn.execute(sql, valores).fetchall()
        return [_fila_a_dict(f, COLUMNAS_BD_COTIZADOR) for f in filas]
    finally:
        conn.close()


def consultar_por_id(id_registro: int) -> dict[str, Any] | None:
    conn = _conectar()
    try:
        fila = conn.execute(
            "SELECT * FROM bd_cotizador WHERE ID = ?", (id_registro,)
        ).fetchone()
        if not fila:
            return None
        return _fila_a_dict(fila, COLUMNAS_BD_COTIZADOR)
    finally:
        conn.close()


def consultar_tabla(nombre_tabla: str) -> list[dict[str, Any]]:
    """Consulta genérica de tablas auxiliares (materiales, herrajes, etc.)."""
    conn = _conectar()
    try:
        cur = conn.execute(f"SELECT * FROM {nombre_tabla}")
        columnas = [d[0] for d in cur.description]
        return [dict(zip(columnas, fila)) for fila in cur.fetchall()]
    finally:
        conn.close()


def consultar_zonas() -> list[dict[str, Any]]:
    return consultar_tabla("zonas")


def consultar_materiales() -> list[dict[str, Any]]:
    return consultar_tabla("materiales")


def consultar_herrajes() -> list[dict[str, Any]]:
    return consultar_tabla("herrajes")


def consultar_accesorios() -> list[dict[str, Any]]:
    return consultar_tabla("accesorios")
