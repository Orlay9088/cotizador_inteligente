"""
Punto de entrada de la API.

Ejecutar:
    python run.py                 # puerto por defecto: 8080
    PORT=9000 python run.py       # puerto personalizado

La API sirve:
  - /api/products/*  -> catálogo, filtros y consulta de precios.
  - /api/quotes/*    -> creación, consulta y estados de cotizaciones.
  - /                -> el frontend (interfaz del cotizador).
  - /docs            -> documentación interactiva de la API (Swagger).
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import ORIGENES_PERMITIDOS, RUTA_FRONTEND, garantizar_rutas, parametros_del_sistema
from .routes import products, quotes

garantizar_rutas()

app = FastAPI(
    title="Sistema de Cotización Inteligente",
    description=(
        "Motor de precios + cotizador. Los precios provienen de la tabla "
        "maestra (BD_COTIZADOR) normalizada desde el Excel. "
        "El sistema nunca inventa un precio."
    ),
    version="2.0.0",
)

# Orígenes permitidos: por defecto el servidor local; amplíe con la variable
# de entorno ALLOWED_ORIGINS (separados por coma) si se expone en red.
import os

_origenes = [
    o.strip()
    for o in os.environ.get("ALLOWED_ORIGINS", "").split(",")
    if o.strip()
] or ORIGENES_PERMITIDOS

app.add_middleware(
    CORSMiddleware,
    allow_origins=_origenes,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(products.router, prefix="/api/products", tags=["Catálogo y Precios"])
app.include_router(quotes.router, prefix="/api/quotes", tags=["Cotizaciones"])


@app.get("/api/health")
async def health():
    parametros = parametros_del_sistema()
    return {
        "status": "ok",
        "empresa": parametros.get("EMPRESA"),
        "iva": parametros.get("IVA"),
        "margen": parametros.get("MARGEN_DEFAULT"),
        "ano_default": parametros.get("ANO_DEFAULT"),
    }


@app.get("/api/parametros")
async def get_parametros():
    return parametros_del_sistema()


# ---------------------------------------------------------------------------
# Frontend estático
# ---------------------------------------------------------------------------
app.mount("/static", StaticFiles(directory=str(RUTA_FRONTEND), html=True), name="static")


@app.get("/")
async def index():
    return FileResponse(RUTA_FRONTEND / "index.html")
