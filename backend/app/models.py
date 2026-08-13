"""
Modelos de datos (Pydantic) para la API.

Definen los contratos de entrada y salida entre el frontend, la API y el
motor de cotización.
"""

from typing import Any

from pydantic import BaseModel, Field

# ---------------------------------------------------------------------------
# Entrada
# ---------------------------------------------------------------------------

class ProductoConfig(BaseModel):
    """Configuración de un producto dentro de una cotización."""
    producto: str
    categoria: str | None = None
    referencia: str | None = None
    modelo: str | None = None
    material: str | None = None
    acabado: str | None = None
    ancho: float | None = None
    alto: float | None = None
    profundidad: float | None = None
    ciudad: str | None = None
    zona: int | None = None
    ano: str | None = None
    cantidad: int = Field(default=1, ge=1)
    descripcion: str | None = None
    # Tipo de registro: PRODUCTO, SERVICIO, ACCESORIO, HERRAJE, MATERIAL.
    tipo: str | None = None
    concepto: str | None = None
    tipo_registro: str | None = None
    unidad: str | None = None
    # Precio manual autorizado (solo cuando no existe precio en la base).
    precio_manual: float | None = None
    motivo_precio_manual: str | None = None


class CotizacionRequest(BaseModel):
    """Solicitud completa de cotización."""
    cliente: str
    empresa: str | None = None
    nit: str | None = None
    contacto: str | None = None
    telefono: str | None = None
    email: str | None = None
    direccion: str | None = None
    ciudad: str | None = None
    zona: int | None = None
    asesor: str | None = None
    canal: str | None = None
    forma_pago: str | None = None
    observaciones: str | None = None
    ano: str | None = None
    descuento_tipo: str | None = "PORCENTAJE"
    descuento: float = Field(default=0, ge=0)
    modalidad_utilidad: str | None = "MARGEN"
    utilidad: float | None = None
    incluir_iva: bool = True
    productos: list[ProductoConfig]
    servicios: list[ProductoConfig] | None = None


# ---------------------------------------------------------------------------
# Salida
# ---------------------------------------------------------------------------

class ResultadoPrecio(BaseModel):
    """Resultado del motor de precios para una configuración."""
    precio_unitario: float | None = None
    estado_precio: str
    tipo_precio: str | None = None
    fuente_precio: str | None = None
    unidad: str | None = None
    nivel: str | None = None
    detalles: dict[str, Any] | None = None
    mensaje: str | None = None


class LineaCotizacion(BaseModel):
    """Línea del detalle de la cotización."""
    id_linea: int
    tipo_registro: str = "PRODUCTO"
    producto: str
    referencia: str | None = None
    descripcion: str | None = None
    unidad: str | None = None
    cantidad: int
    precio_unitario: float
    total: float
    tipo_precio: str
    fuente_precio: str
    estado_precio: str
    configuracion: dict[str, Any]


class CotizacionResponse(BaseModel):
    """Respuesta de una cotización calculada."""
    id: str
    consecutivo: str
    fecha: str
    cliente: str
    empresa: str | None = None
    ciudad: str | None = None
    zona: int | None = None
    asesor: str | None = None
    lineas: list[LineaCotizacion]
    subtotal: float
    descuento: float
    descuento_porcentaje: float
    base_descuento: float
    utilidad: float
    utilidad_porcentaje: float
    base_imponible: float
    iva: float
    iva_porcentaje: float
    total: float
    estado: str
    advertencias: list[str] = []
