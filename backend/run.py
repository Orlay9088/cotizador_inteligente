"""
Punto de entrada del servidor en producción/local.

Centraliza el puerto de la aplicación: se lee de la variable de entorno
PORT y, si no está definida, se usa el puerto por defecto (8080).

Uso:
    python run.py
    PORT=9000 python run.py   (Windows: set PORT=9000 y luego python run.py)
"""

import os

import uvicorn
from app.config import PUERTO_DEFAULT

if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", str(PUERTO_DEFAULT)))
    uvicorn.run("app.main:app", host="127.0.0.1", port=puerto)
