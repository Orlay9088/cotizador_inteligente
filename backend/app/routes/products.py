"""
Endpoints de catálogo y consulta de precios para los filtros dependientes.

GET  /api/products/catalog         -> catálogo completo de filtros
GET  /api/products/categories      -> categorías
GET  /api/products/{categoria}     -> productos de una categoría
GET  /api/products/filters         -> opciones dependientes (producto, modelo,
                                       acabado, medidas, etc.)
POST /api/products/price           -> precio de una configuración (motor)
GET  /api/products/materials       -> materiales
GET  /api/products/hardware        -> herrajes
GET  /api/products/accessories     -> accesorios
GET  /api/products/zones           -> zonas por ciudad
"""


from fastapi import APIRouter, HTTPException

from ..config import cargar_catalogo
from ..database import (
    consultar_accesorios,
    consultar_herrajes,
    consultar_materiales,
    consultar_zonas,
)
from ..engine import buscar_precio_producto
from ..models import ProductoConfig, ResultadoPrecio
from ..rules import validar_configuracion

router = APIRouter()


@router.get("/catalog")
async def get_catalog():
    """Catálogo completo para construir los filtros dependientes."""
    return cargar_catalogo()


@router.get("/categories")
async def get_categories():
    catalogo = cargar_catalogo()
    return {"categorias": catalogo.get("categorias", [])}


@router.get("/cities")
async def get_cities():
    catalogo = cargar_catalogo()
    return {
        "ciudades": catalogo.get("ciudades", []),
        "zonas_por_ciudad": catalogo.get("zonas_por_ciudad", {}),
    }


@router.get("/filters")
async def get_filters(
    categoria: str | None = None,
    producto: str | None = None,
):
    """
    Opciones dependientes.

    Si se envía `categoria`, devuelve los productos de esa categoría.
    Si se envía `producto`, devuelve modelos, acabados, medidas, etc.
    """
    catalogo = cargar_catalogo()
    productos = catalogo.get("productos", [])

    if categoria:
        lista = [p for p in productos if p.get("categoria") == categoria]
        return {"categoria": categoria, "productos": lista}

    if producto:
        for p in productos:
            if p.get("producto") == producto:
                return p
        raise HTTPException(status_code=404, detail="Producto no encontrado")

    raise HTTPException(status_code=400, detail="Debe enviar 'categoria' o 'producto'")


@router.get("/{categoria}")
async def get_productos(categoria: str):
    catalogo = cargar_catalogo()
    lista = [p for p in catalogo.get("productos", []) if p.get("categoria") == categoria]
    if not lista:
        raise HTTPException(status_code=404, detail="Categoría sin productos")
    return {"categoria": categoria, "productos": lista}


@router.post("/price", response_model=ResultadoPrecio)
async def cotizar_linea(config: ProductoConfig):
    """
    Consulta el precio de una configuración sin agregarla al carrito.

    Esta es la forma de obtener el precio unitario de un producto antes de
    agregarlo a la cotización. Devuelve el estado del precio para que el
    frontend pueda informar correctamente al usuario.
    """
    config_dict = config.model_dump()

    validacion = validar_configuracion(config_dict)
    if validacion["errores"]:
        raise HTTPException(status_code=400, detail="; ".join(validacion["errores"]))

    resultado = buscar_precio_producto(config_dict)
    if resultado["estado_precio"] == "PRECIO NO ENCONTRADO":
        resultado["mensaje"] = (
            resultado.get("mensaje")
            or "No existe una configuración exacta para esta combinación."
        )
    return resultado


@router.get("/materials/list")
async def get_materials():
    return consultar_materiales()


@router.get("/hardware/list")
async def get_hardware():
    return consultar_herrajes()


@router.get("/accessories/list")
async def get_accessories():
    return consultar_accesorios()


@router.get("/zones/list")
async def get_zones():
    return consultar_zonas()
