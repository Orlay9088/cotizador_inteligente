# Arquitectura

El sistema es una aplicación web de tres capas: **frontend estático** (HTML/CSS/JS),
**API REST** (FastAPI) y **motor de precios** sobre una **base de datos SQLite**
generada desde el Excel maestro.

```
┌─────────────────────┐        ┌──────────────────────────┐        ┌───────────────┐
│   Frontend (JS)     │  HTTP  │        Backend (FastAPI) │  SQL   │   SQLite      │
│  filtros depend.    │───────▶│   /api/products/*        │───────▶│ cotizador.db  │
│  carrito / resumen  │        │   /api/quotes/*          │        │ bd_cotizador  │
└─────────────────────┘        │   / (frontend estático)  │        │ parametros …  │
                               └──────────┬───────────────┘        └───────────────┘
                                          │
                                          ▼
                               ┌───────────────────────┐
                               │      engine.py        │
                               │  búsqueda NIVEL 1-4   │
                               │  reglas por tipo      │
                               │  calculos financieros │
                               └───────────────────────┘
```

## Flujo de datos

1. **Importación (`data/import_excel.py`):** lee la hoja `BD_COTIZADOR` del
   Excel maestro, normaliza (mayúsculas, vacíos → 0, precios como números) y
   genera dos artefactos:
   - `data/cotizador.db` → tabla `bd_cotizador` (precios) + `parametros`
     (parámetros del sistema) + tablas de apoyo.
   - `data/catalog.json` → catálogo de filtros dependientes (categorías,
     productos, referencias, medidas, acabados, rangos) para la interfaz.
2. **Consulta de precio:** el frontend envía un `ProductoConfig` con
   categoría/producto/referencia/medidas/acabado. El motor busca en
   `bd_cotizador` y devuelve `estado_precio`, `precio_unitario` (costo), y el
   precio de venta ya calculado.
3. **Cotización:** las líneas confirmadas se envían a `/api/quotes` y se
   persisten como `cotizaciones` + `detalle_cotizacion`. La numeración
   consecutiva se gestiona en la tabla `secuencia`.
4. **Histórico:** `/api/quotes` permite listar, ver detalle, cambiar cliente y
   finalizar cotizaciones (inmutables).

## Motor de precios (`engine.py`)

Los precios de `bd_cotizador` se tratan como **costo**. El precio de venta se
calcula en la consulta usando los parámetros vigentes (margen, IVA, modalidad).

### Búsqueda por niveles

Para cada configuración se intentan, en orden:

| Nivel | Coincidencia                            | Estado                    |
|-------|-----------------------------------------|---------------------------|
| 1     | Referencia exacta                       | `PRECIO ENCONTRADO`       |
| 2     | Producto + medidas + acabado + rango    | `PRECIO ENCONTRADO`       |
| 3     | Producto + acabado (sin medidas)        | `PRECIO ENCONTRADO`       |
| 4     | Producto + rango de medida mayor        | `PRECIO POR RANGO`        |
| —     | Ninguna                                 | `PRECIO NO ENCONTRADO`    |

Cada nivel prueba las 4 combinaciones de categoría/producto (con y sin
categoría, con y sin producto) para tolerar variaciones de nombres en el Excel.

### Estados de precio

- `PRECIO ENCONTRADO` → coincidencia exacta (nivel 1-3).
- `PRECIO POR RANGO` → se usó un rango de medida mayor; se advierte al usuario.
- `PRECIO MANUAL` → el asesor definió el precio; requiere motivo.
- `PRECIO NO ENCONTRADO` → no hay precio; el sistema NO lo inventa.

### Reglas especiales (`rules.py`)

- **Servicios de instalación:** la categoría identifica el tipo
  (INSTALACION → zona, PRODUCCION → año); el precio se busca por
  ciudad/zona/año.
- **Puertas por rango:** las puertas usan `RANGO` (p. ej. `HASTA70`,
  `HASTA80`) con altos 205/235; el rango elegido se convierte a centímetros.
- **Marcos y unidades:** los marcos cotizan por unidad; los servicios de obra
  usan unitarios por metro.
- **Flexibilidad de medidas:** si el producto tiene `flexible: true`, las
  medidas no se pasan como filtro (se usa el rango/unitario).

## Cálculos financieros (`calculations.py`)

```
subtotal        = Σ (cantidad × precio_unitario)
base            = subtotal − descuento
margen/`MARGEN` → utilidad = base × p / (1 − p)
margen/`MARKUP` → utilidad = base × p
subtotal_venta  = base + utilidad
total           = subtotal_venta × (1 + IVA)
```

`MARGEN_DEFAULT = 0.35`, `IVA = 0.19`, `DESCUENTO_MAXIMO = 0.15`. Todos se leen
de la tabla `parametros`, así que se pueden cambiar **sin tocar código**.

## API

| Método | Ruta                        | Descripción                              |
|--------|-----------------------------|------------------------------------------|
| GET    | `/api/products/catalog`     | Catálogo de filtros dependientes         |
| GET    | `/api/products/filters`     | Listas globales (ciudades, zonas, años)  |
| GET    | `/api/products/search`      | Búsqueda de productos por texto          |
| POST   | `/api/products/price`       | Consulta de precio de un `ProductoConfig`|
| GET    | `/api/parametros`           | Parámetros vigentes                      |
| POST   | `/api/quotes`               | Crea una cotización                      |
| GET    | `/api/quotes`               | Lista el histórico                       |
| GET    | `/api/quotes/{n}`           | Detalle de una cotización                |
| PATCH  | `/api/quotes/{n}`           | Actualiza datos del cliente              |
| POST   | `/api/quotes/{n}/finalize`  | Finaliza la cotización                   |
| GET    | `/api/quotes/{n}/imprimir`  | Documento imprimible (PDF desde el navegador) |
| GET    | `/api/quotes/{n}/excel`     | Descarga la cotización en `.xlsx`        |
| GET    | `/api/health`               | Estado del sistema                       |

## Decisión de diseño

La capa de datos es **SQLite** (no JSON en memoria) porque permite consultas
paramétricas (WHERE dinámicos con `IN`) para los 2.244 registros y persistir el
histórico de cotizaciones. El Excel sigue siendo la **fuente maestra**: para
actualizar precios se edita el Excel y se re-ejecuta la importación, lo que
regenera la base y el catálogo de forma idempotente.
