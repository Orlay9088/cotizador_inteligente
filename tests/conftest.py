"""
Configuración compartida de las pruebas.

- Pone `backend/` en el path para importar `app`.
- `bd_temporal`: copia la base real a un archivo temporal para que las
  pruebas de creación de cotizaciones no ensucien la base de entrega.
- `cliente`: TestClient de FastAPI (no requiere servidor levantado).
"""

import shutil
import sys
from pathlib import Path

import pytest

RUTA_RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RUTA_RAIZ / "backend"))

from app import (
    config,
    database,
)
from app.main import app
from app.routes import quotes
from fastapi.testclient import TestClient


@pytest.fixture()
def cliente():
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def bd_temporal(tmp_path, monkeypatch):
    """Copia la base maestra a un archivo temporal y la usa en la prueba."""
    destino = tmp_path / "cotizador.db"
    shutil.copy2(config.RUTA_DB, destino)
    config.cargar_catalogo.cache_clear()
    config.parametros_del_sistema.cache_clear()
    monkeypatch.setattr(config, "RUTA_DB", str(destino))
    monkeypatch.setattr(database, "RUTA_DB", str(destino))
    monkeypatch.setattr(quotes, "RUTA_DB", str(destino))
    config.parametros_del_sistema.cache_clear()
    yield destino
    config.cargar_catalogo.cache_clear()
    config.parametros_del_sistema.cache_clear()
