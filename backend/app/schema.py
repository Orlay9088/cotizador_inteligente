"""
Definición única del esquema de la tabla maestra.

Es la FUENTE ÚNICA de verdad para las columnas de `bd_cotizador`: la usan
`data/import_excel.py` (al importar el Excel), `database.py` (al consultar)
y cualquier otra capa. Si el Excel cambia de columnas, se ajusta aquí.
"""

# Columnas de la tabla maestra (mismo orden que la hoja BD_COTIZADOR).
COLUMNAS_BD_COTIZADOR = [
    "ID", "FUENTE", "FILA_ORIGEN", "TIPO_REGISTRO", "CATEGORIA", "PRODUCTO",
    "REFERENCIA", "DESCRIPCION", "DETALLE", "MODELO", "MATERIAL", "ACABADO",
    "MEDIDAS_ORIGEN", "ANCHO", "ANCHO_MIN", "ANCHO_MAX", "ALTO", "ALTO_MAX",
    "PROFUNDIDAD", "UNIDAD", "PROVEEDOR", "CIUDAD", "ZONA", "ANO", "RANGO",
    "TIPO_TARIFA", "CONCEPTO_PRECIO", "PRECIO", "APLICA_A", "OBSERVACIONES",
]

# Columnas numéricas (se almacenan como REAL).
CAMPOS_NUMERICOS = {
    "FILA_ORIGEN", "ANCHO", "ANCHO_MIN", "ANCHO_MAX", "ALTO", "ALTO_MAX",
    "PROFUNDIDAD", "ZONA", "PRECIO",
}

# Columnas de texto (se almacenan como TEXT y se normalizan a MAYÚSCULAS).
CAMPOS_TEXTO = {
    "FUENTE", "TIPO_REGISTRO", "CATEGORIA", "PRODUCTO", "REFERENCIA",
    "DESCRIPCION", "DETALLE", "MODELO", "MATERIAL", "ACABADO",
    "MEDIDAS_ORIGEN", "UNIDAD", "PROVEEDOR", "CIUDAD", "ANO", "RANGO",
    "TIPO_TARIFA", "CONCEPTO_PRECIO", "APLICA_A", "OBSERVACIONES",
}

# Índices adicionales para acelerar las consultas por niveles del motor.
INDICES_COMPUESTOS = [
    "CREATE INDEX idx_ref_acabado ON bd_cotizador (REFERENCIA, ACABADO);",
    "CREATE INDEX idx_cat_prod_acab ON bd_cotizador (CATEGORIA, PRODUCTO, ACABADO);",
    "CREATE INDEX idx_prod_acab ON bd_cotizador (PRODUCTO, ACABADO);",
    "CREATE INDEX idx_tipo_rango ON bd_cotizador (TIPO_REGISTRO, REFERENCIA);",
]
