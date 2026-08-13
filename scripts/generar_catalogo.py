"""
Regenera el catálogo de filtros dependientes (data/catalog.json)
a partir de la base de datos (data/cotizador.db).

La base debe existir (ejecute antes data/import_excel.py o scripts/normalizar.py).

Uso:
    python scripts/generar_catalogo.py
"""

import sqlite3
import sys
from pathlib import Path

import pandas as pd

RUTA_RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUTA_RAIZ / "data"))

from import_excel import construir_catalogo


def leer_db(ruta_db):
    conn = sqlite3.connect(ruta_db)
    bd = pd.read_sql_query("SELECT * FROM bd_cotizador ORDER BY ID", conn)
    parametros = pd.read_sql_query("SELECT * FROM parametros", conn)
    zonas = pd.read_sql_query("SELECT * FROM zonas", conn)
    conn.close()
    return bd, parametros, zonas


def main():
    ruta_db = RUTA_RAIZ / "data" / "cotizador.db"
    if not ruta_db.exists():
        print("[ERROR] No existe data/cotizador.db. Ejecute primero:")
        print("        python data/import_excel.py <ruta_al_excel>")
        sys.exit(1)
    bd, parametros, zonas = leer_db(ruta_db)
    construir_catalogo(bd, parametros, zonas)


if __name__ == "__main__":
    main()
