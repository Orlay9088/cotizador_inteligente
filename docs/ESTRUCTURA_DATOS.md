# Estructura de Datos

## Fuente maestra: Excel `BD_COTIZADOR`

La hoja `BD_COTIZADOR` del libro `Cotizador_Base_Datos_PRINCIPAL_CORREGIDO.xlsx`
es la única fuente de verdad para precios. Tiene 2.252 filas y 30 columnas.

### Columnas principales

| Columna         | Uso                                                            |
|-----------------|----------------------------------------------------------------|
| CATEGORIA       | Agrupación: PUERTAS, MUEBLES ALTOS, MUEBLES BAJOS, MARCOS, ACCESORIOS, INSTALACION, PRODUCCION… |
| PRODUCTO        | Nombre del producto (si está vacío/0 se usa DESCRIPCION)        |
| DESCRIPCION     | Descripción; se usa como nombre si PRODUCTO está vacío          |
| REFERENCIA      | Código único (clave de coincidencia NIVEL 1)                    |
| MODELO          | Modelo comercial                                               |
| MATERIAL        | Material (cuerpo, perfil, herraje)                              |
| ACABADO         | Acabado (RH/RH, STD/STD, CRUDO, PINTADO…)                       |
| CIUDAD          | Ciudad (para servicios)                                         |
| ZONA            | Zona (para servicios de instalación)                            |
| ANO             | Año (para servicios de producción)                              |
| ANCHO / ALTO / PROFUNDIDAD | Medidas en milímetros o centímetros (según línea)     |
| RANGO           | Rango de medida para puertas (HASTA70, HASTA80…)                |
| PRECIO_VENTA    | Precio base (costo) de la línea                                 |
| UNIDAD          | UND, ML, M2…                                                    |
| TIPO_REGISTRO   | PRODUCTO_UNITARIO, PRODUCTO_PRECIO_RANGO, SERVICIO_POR_ZONA, SERVICIO_POR_ANO… |
| FUENTE          | Hoja/forma de la cual proviene el registro                       |

### Normalización aplicada en la importación

- Todo texto se pasa a **mayúsculas** y se recorta.
- Celdas vacías → `0` (para numéricas) o cadena `"0"` (para texto).
- Precios se convierten a **float** (se soporta coma o punto decimal).
- `UNIDAD` `"0"`/vacío → `"UND"`.
- Categorías con espacios → se consolidan (p. ej. "MUEBLES ALTOS").

## Base SQLite generada: `data/cotizador.db`

### `bd_cotizador` (2.244 registros)

Representa cada fila del Excel con los mismos campos. Índice sobre
`(CATEGORIA, PRODUCTO)` y `(REFERENCIA, CATEGORIA)` para acelerar la búsqueda
por niveles.

### `parametros`

| PARAMETRO        | VALOR (ejemplo)  | Descripción                    |
|------------------|------------------|--------------------------------|
| EMPRESA          | INTERDOORS S.A.S | Nombre de la empresa           |
| CIUDAD_DEFAULT   | MEDELLIN         | Ciudad preseleccionada         |
| ZONA_DEFAULT     | 1                | Zona preseleccionada           |
| ANO_DEFAULT      | 2026             | Año preseleccionado            |
| IVA              | 0.19             | IVA sobre subtotal de venta    |
| MARGEN_DEFAULT   | 0.35             | Margen de utilidad por defecto |
| DESCUENTO_MAXIMO | 0.15             | Descuento máximo permitido     |
| MODALIDAD_UTILIDAD | MARGEN         | MARGEN o MARKUP                |

### Tablas de apoyo

- `materiales`, `herrajes`, `accesorios`, `reglas_costeo`, `categorias`,
  `medidas`, `materiales_busqueda`, `zonas`: catálogos auxiliares leídos desde
  las demás hojas del Excel (herrajes, accesorios, reglas de costeo…).
- `cotizaciones` y `detalle_cotizacion`: histórico de cotizaciones (encabezado
  + líneas), creado por la API.
- `secuencia`: contador del consecutivo `COT-{AÑO}-{6 dígitos}`.

## Catálogo de la interfaz: `data/catalog.json`

Estructura:

```json
{
  "categorias": ["PUERTAS", "MUEBLES ALTOS", "MUEBLES BAJOS", "MARCOS", "ACCESORIOS", "INSTALACION", "PRODUCCION", ...],
  "productos": [
    {
      "categoria": "PUERTAS",
      "producto": "PUERTA OKUME BASIC",
      "tipo_registro": "PRODUCTO_PRECIO_RANGO",
      "referencias": ["PUTK00", ...],
      "modelos": [],
      "materiales": [],
      "acabados": ["CRUDO", ...],
      "medidas": [ {"ancho": 700, "alto": 700, "profundidad": 320}, ... ],
      "anchos": [700, 900],
      "altos": [700],
      "profundidades": [320],
      "ciudades": [],
      "zonas": [],
      "anos": [],
      "rangos": [70, 80, 100],
      "unidad": "UND",
      "tiene_rango": true,
      "flexible": false,
      "fuente": "MUEBLES"
    }
  ],
  "ciudades": [...],
  "zonas": [...],
  "anos": [2026, 2027]
}
```

Reglas de generación:
- `producto` = `PRODUCTO`, o `DESCRIPCION` si `PRODUCTO` está vacío (`"0"`).
- `referencias`/`acabados`/`medidas` solo agregan valores no vacíos (un `"0"`
  se descarta), así la interfaz no muestra opciones inválidas.
- `tiene_rango` es `true` solo para `TIPO_REGISTRO = PRODUCTO_PRECIO_RANGO`.

## Cómo actualizar datos

1. Edite el Excel maestro (nunca la base directamente).
2. Re-ejecute la importación:

```bash
python data/import_excel.py "ruta/al/Cotizador_Base_Datos_PRINCIPAL_CORREGIDO.xlsx"
```

La importación es idempotente: regenera `cotizador.db` y `catalog.json` desde
cero. El histórico de cotizaciones se pierde al regenerar la base (las pruebas
dejaron cotizaciones de ejemplo que se limpian de esta forma antes de entregar).
