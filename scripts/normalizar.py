"""
Normaliza el Excel maestro y genera la base de datos SQLite.

Uso:
    python scripts/normalizar.py "ruta/al/Cotizador_Base_Datos_PRINCIPAL_CORREGIDO.xlsx"

Es un atajo de data/import_excel.py (que además genera catalog.json).
"""

import sys
from pathlib import Path

RUTA_RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUTA_RAIZ / "data"))

from import_excel import importar_excel


def main():
    if len(sys.argv) < 2:
        print("Uso: python scripts/normalizar.py <ruta_al_excel>")
        sys.exit(1)
    importar_excel(sys.argv[1])


if __name__ == "__main__":
    main()
