# -*- coding: utf-8 -*-
"""
Importador de la base de datos maestra.

Convierte el archivo Excel normalizado (Cotizador_Base_Datos_PRINCIPAL_CORREGIDO.xlsx)
en:
  1. cotizador.db    -> base de datos SQLite con todas las tablas maestras.
  2. catalog.json    -> catálogo de filtros dependientes para el frontend.

Uso:
    python data/import_excel.py [ruta_del_excel]

Reglas aplicadas (según diseño del sistema):
  - Texto -> MAYÚSCULAS, sin espacios dobles, sin saltos de línea, sin espacios extremos.
  - Celdas vacías -> 0 (se conserva 0 como "NO APLICA / NO DISPONIBLE").
  - Precios por año/zona/rango ya están normalizados en registros verticales.
"""

import os
import sys
import json
import sqlite3
from collections import OrderedDict

import pandas as pd

RUTA_PROYECTO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(RUTA_PROYECTO, "data")
RUTA_DB = os.path.join(DATA_DIR, "cotizador.db")
RUTA_CATALOGO = os.path.join(DATA_DIR, "catalog.json")

# Esquema compartido (fuente única): backend/app/schema.py
_RUTA_SCHEMA = os.path.join(RUTA_PROYECTO, "backend", "app")
if _RUTA_SCHEMA not in sys.path:
    sys.path.insert(0, _RUTA_SCHEMA)
from schema import (  # noqa: E402
    COLUMNAS_BD_COTIZADOR,
    CAMPOS_NUMERICOS,
    CAMPOS_TEXTO,
    INDICES_COMPUESTOS,
)

RUTA_EXCEL_DEFAULT = os.path.join(
    RUTA_PROYECTO, "..", "Cotizador_Base_Datos_PRINCIPAL_CORREGIDO.xlsx"
)

HOJAS_REQUERIDAS = [
    "BD_COTIZADOR",
    "MATERIALES",
    "HERRAJES",
    "ACCESORIOS",
    "REGLAS_COSTEO",
    "PARAMETROS",
    "LISTA_CATEGORIAS",
    "LISTA_MEDIDAS",
    "LISTA_MATERIALES_BUSQUEDA",
    "ZONAS",
]


# ---------------------------------------------------------------------------
# Funciones de normalización
# ---------------------------------------------------------------------------

def normalizar_texto(valor):
    """Convierte a MAYÚSCULAS y limpia espacios/saltos de línea."""
    if valor is None:
        return ""
    texto = str(valor)
    texto = " ".join(texto.split())
    return texto.upper().strip()


def normalizar_numero(valor):
    """Convierte a número; los vacíos quedan en 0 (regla del sistema)."""
    if valor is None:
        return 0
    if isinstance(valor, str):
        valor = valor.strip().replace(",", ".")
        if valor == "":
            return 0
        try:
            return float(valor)
        except ValueError:
            return 0
    try:
        return float(valor)
    except (TypeError, ValueError):
        return 0


def normalizar_hoja(df, columnas, col_texto):
    """Aplica normalización texto/número a un DataFrame cargado."""
    df = df.copy()
    for col in columnas:
        if col not in df.columns:
            df[col] = 0
    df = df[columnas]
    for col in col_texto:
        df[col] = df[col].apply(normalizar_texto)
    for col in df.columns:
        if col not in col_texto:
            df[col] = df[col].apply(normalizar_numero)
    return df


# ---------------------------------------------------------------------------
# Carga del Excel
# ---------------------------------------------------------------------------

def cargar_excel(ruta_excel):
    xl = pd.ExcelFile(ruta_excel)
    disponibles = set(xl.sheet_names)
    faltantes = [h for h in HOJAS_REQUERIDAS if h not in disponibles]
    if faltantes:
        raise ValueError(f"Hojas requeridas ausentes: {faltantes}")

    data = {}
    for hoja in HOJAS_REQUERIDAS:
        data[hoja] = xl.parse(hoja)
    return data


def construir_bd_cotizador(df):
    df = normalizar_hoja(df, COLUMNAS_BD_COTIZADOR, CAMPOS_TEXTO)
    df = df.drop_duplicates(subset=COLUMNAS_BD_COTIZADOR)
    df = df[df["PRECIO"] > 0]
    df = df.sort_values("ID").reset_index(drop=True)
    return df


def construir_tabla_generica(df, columnas, col_texto):
    return normalizar_hoja(df, columnas, col_texto)


# ---------------------------------------------------------------------------
# SQLite
# ---------------------------------------------------------------------------

def crear_db(bd_cotizador, tablas):
    if os.path.exists(RUTA_DB):
        os.remove(RUTA_DB)
    conn = sqlite3.connect(RUTA_DB)
    cur = conn.cursor()

    cols = COLUMNAS_BD_COTIZADOR
    ddl = ", ".join(f'"{c}" REAL' if c in CAMPOS_NUMERICOS else f'"{c}" TEXT' for c in cols)
    cur.execute(f"CREATE TABLE bd_cotizador ({ddl});")

    registros = []
    for r in bd_cotizador.to_dict("records"):
        fila = []
        for c in cols:
            v = r[c]
            if c == "ID":
                v = int(float(v))
            elif c in CAMPOS_NUMERICOS:
                v = float(v)
            fila.append(v)
        registros.append(tuple(fila))
    placeholders = ", ".join("?" * len(cols))
    cur.executemany(
        f"INSERT INTO bd_cotizador VALUES ({placeholders})", registros
    )
    cur.execute("CREATE INDEX idx_producto ON bd_cotizador (PRODUCTO);")
    cur.execute("CREATE INDEX idx_referencia ON bd_cotizador (REFERENCIA);")
    cur.execute("CREATE INDEX idx_categoria ON bd_cotizador (CATEGORIA);")
    cur.execute("CREATE INDEX idx_acabado ON bd_cotizador (ACABADO);")
    cur.execute("CREATE INDEX idx_tipo_reg ON bd_cotizador (TIPO_REGISTRO);")
    for ddl_index in INDICES_COMPUESTOS:
        cur.execute(ddl_index)

    for nombre, df in tablas.items():
        if df is None or df.empty:
            continue
        columns = list(df.columns)
        tcols = ", ".join(f'"{c}" REAL' if c in ("PRECIO", "ZONA") else f'"{c}" TEXT' for c in columns)
        cur.execute(f"CREATE TABLE {nombre} ({tcols});")
        ph = ", ".join("?" * len(columns))
        rows = [tuple(float(v) if c in ("PRECIO", "ZONA") else v for c, v in r.items())
                for r in df.to_dict("records")]
        cur.executemany(f"INSERT INTO {nombre} VALUES ({ph})", rows)

    conn.commit()
    conn.close()
    print(f"[OK] Base de datos creada: {RUTA_DB}")


# ---------------------------------------------------------------------------
# Catálogo para filtros dependientes
# ---------------------------------------------------------------------------

def construir_catalogo(bd, parametros, zonas):
    registros = bd.to_dict("records")

    def valor_presente(v):
        return v is not None and v != "" and v != "0" and v != 0

    categorias = []
    productos_map = OrderedDict()

    for r in registros:
        cat = r["CATEGORIA"]
        if valor_presente(cat) and cat not in categorias:
            categorias.append(cat)

    def clave_producto(r):
        if valor_presente(r["PRODUCTO"]):
            return r["PRODUCTO"]
        if valor_presente(r["DESCRIPCION"]):
            return r["DESCRIPCION"]
        return r["REFERENCIA"]

    for r in registros:
        cat = r["CATEGORIA"]
        nombre = clave_producto(r)
        key = f"{cat}|{nombre}"
        prod = productos_map.setdefault(key, {
            "categoria": cat,
            "producto": nombre,
            "tipo_registro": r["TIPO_REGISTRO"],
            "referencias": [],
            "modelos": [],
            "materiales": [],
            "acabados": [],
            "medidas": [],
            "anchos": [],
            "altos": [],
            "profundidades": [],
            "ciudades": [],
            "zonas": [],
            "anos": [],
            "rangos": [],
            "unidad": r["UNIDAD"] if valor_presente(r["UNIDAD"]) else "UND",
            "tiene_rango": r["TIPO_REGISTRO"] == "PRODUCTO_PRECIO_RANGO",
            "flexible": False,
            "fuente": r["FUENTE"],
        })
        if valor_presente(r["REFERENCIA"]) and r["REFERENCIA"] not in prod["referencias"]:
            prod["referencias"].append(r["REFERENCIA"])
        if valor_presente(r["MODELO"]) and r["MODELO"] not in prod["modelos"]:
            prod["modelos"].append(r["MODELO"])
        if valor_presente(r["MATERIAL"]) and r["MATERIAL"] not in prod["materiales"]:
            prod["materiales"].append(r["MATERIAL"])
        if valor_presente(r["ACABADO"]) and r["ACABADO"] not in prod["acabados"]:
            prod["acabados"].append(r["ACABADO"])
        if valor_presente(r["CIUDAD"]) and r["CIUDAD"] not in prod["ciudades"]:
            prod["ciudades"].append(r["CIUDAD"])
        zona = r["ZONA"]
        if valor_presente(zona) and zona not in prod["zonas"]:
            prod["zonas"].append(zona)
        ano = r["ANO"]
        if valor_presente(ano) and ano not in prod["anos"]:
            prod["anos"].append(ano)
        if valor_presente(r["RANGO"]):
            valor = r["RANGO"].replace("HASTA", "")
            try:
                num = int(float(valor))
            except ValueError:
                num = valor
            if num not in prod["rangos"]:
                prod["rangos"].append(num)
        if r["TIPO_REGISTRO"] == "PRODUCTO_PRECIO_RANGO":
            if valor_presente(r["ALTO"]) and r["ALTO"] not in prod["altos"]:
                prod["altos"].append(int(r["ALTO"]) if r["ALTO"] == int(r["ALTO"]) else r["ALTO"])
        else:
            ancho = r["ANCHO"]
            alto = r["ALTO"]
            prof = r["PROFUNDIDAD"]
            if valor_presente(ancho) and ancho not in prod["anchos"]:
                prod["anchos"].append(ancho)
            if valor_presente(alto) and alto not in prod["altos"]:
                prod["altos"].append(alto)
            if valor_presente(prof) and prof not in prod["profundidades"]:
                prod["profundidades"].append(prof)
            if valor_presente(ancho) and valor_presente(alto) and valor_presente(prof):
                combo = {
                    "ancho": ancho,
                    "alto": alto,
                    "profundidad": prof,
                }
                if combo not in prod["medidas"]:
                    prod["medidas"].append(combo)

    def sort_claves(d):
        try:
            return float(d)
        except (TypeError, ValueError):
            return 0.0

    for prod in productos_map.values():
        prod["referencias"] = sorted(set(prod["referencias"]))
        prod["modelos"] = sorted(set(prod["modelos"]))
        prod["materiales"] = sorted(set(prod["materiales"]))
        prod["acabados"] = sorted(set(prod["acabados"]))
        prod["ciudades"] = sorted(set(prod["ciudades"]))
        prod["zonas"] = sorted(set(prod["zonas"]))
        prod["anos"] = sorted(set(prod["anos"]), key=sort_claves)
        prod["rangos"] = sorted(set(prod["rangos"]), key=sort_claves)
        prod["anchos"] = sorted(set(prod["anchos"]), key=sort_claves)
        prod["altos"] = sorted(set(prod["altos"]), key=sort_claves)
        prod["profundidades"] = sorted(set(prod["profundidades"]), key=sort_claves)
        prod["medidas"] = sorted(prod["medidas"], key=lambda m: (m["ancho"], m["alto"], m["profundidad"]))
        prod["flexible"] = len(prod["medidas"]) > 40

    ciudades = []
    zonas_por_ciudad = OrderedDict()
    for r in zonas.to_dict("records"):
        ciudad = r["CIUDAD"]
        zona = r["ZONA"]
        if ciudad == "CIUDAD" or not ciudad:
            continue
        if ciudad not in ciudades:
            ciudades.append(ciudad)
        zonas_por_ciudad.setdefault(ciudad, [])
        if zona and zona not in zonas_por_ciudad[ciudad]:
            zonas_por_ciudad[ciudad].append(zona)

    parametros_out = OrderedDict()
    if parametros is not None:
        for r in parametros.to_dict("records"):
            parametros_out[r["PARAMETRO"]] = r["VALOR"]

    catalogo = {
        "generado": "Sistema de Cotización Inteligente",
        "parametros": parametros_out,
        "categorias": categorias,
        "productos": list(productos_map.values()),
        "ciudades": ciudades,
        "zonas_por_ciudad": {k: sorted(v) for k, v in zonas_por_ciudad.items()},
    }
    with open(RUTA_CATALOGO, "w", encoding="utf-8") as f:
        json.dump(catalogo, f, ensure_ascii=False, indent=2)
    print(f"[OK] Catálogo creado: {RUTA_CATALOGO}")
    return catalogo


# ---------------------------------------------------------------------------
# Orquestación
# ---------------------------------------------------------------------------

def main():
    ruta_excel = sys.argv[1] if len(sys.argv) > 1 else RUTA_EXCEL_DEFAULT
    ruta_excel = os.path.normpath(ruta_excel)
    if not os.path.exists(ruta_excel):
        print(f"[ERROR] No existe el Excel: {ruta_excel}")
        print("        Pase la ruta como argumento, por ejemplo:")
        print("        python data/import_excel.py C:\\ruta\\al\\archivo.xlsx")
        sys.exit(1)

    print(f"[INFO] Leyendo: {ruta_excel}")
    data = cargar_excel(ruta_excel)

    bd = construir_bd_cotizador(data["BD_COTIZADOR"])
    tablas = {
        "materiales": construir_tabla_generica(
            data["MATERIALES"],
            ["CODIGO", "CATEGORIA", "DESCRIPCION", "UNIDAD", "PRECIO", "PROVEEDOR", "FECHA"],
            ["CODIGO", "CATEGORIA", "DESCRIPCION", "UNIDAD", "PROVEEDOR", "FECHA"]),
        "herrajes": construir_tabla_generica(
            data["HERRAJES"],
            ["REFERENCIA", "CATEGORIA", "DESCRIPCION", "UNIDAD", "PRECIO", "APLICA_A"],
            ["REFERENCIA", "CATEGORIA", "DESCRIPCION", "UNIDAD", "APLICA_A"]),
        "accesorios": construir_tabla_generica(
            data["ACCESORIOS"],
            ["CATEGORIA", "REFERENCIA", "DESCRIPCION", "PROVEEDOR", "UNIDAD", "PRECIO", "OBSERVACIONES"],
            ["CATEGORIA", "REFERENCIA", "DESCRIPCION", "PROVEEDOR", "UNIDAD", "OBSERVACIONES"]),
        "reglas_costeo": construir_tabla_generica(
            data["REGLAS_COSTEO"],
            ["PLANTILLA", "CELDA", "REGLA_O_FORMULA", "RESULTADO_ACTUAL", "TIPO", "RESERVADO"],
            ["PLANTILLA", "CELDA", "REGLA_O_FORMULA", "TIPO"]),
        "parametros": construir_tabla_generica(
            data["PARAMETROS"],
            ["PARAMETRO", "VALOR", "UNIDAD", "DESCRIPCION"],
            ["PARAMETRO", "VALOR", "UNIDAD", "DESCRIPCION"]),
        "categorias": construir_tabla_generica(
            data["LISTA_CATEGORIAS"], ["CATEGORIAS"], ["CATEGORIAS"]),
        "medidas": construir_tabla_generica(
            data["LISTA_MEDIDAS"], ["MEDIDAS"], ["MEDIDAS"]),
        "materiales_busqueda": construir_tabla_generica(
            data["LISTA_MATERIALES_BUSQUEDA"], ["MATERIALES_BUSQUEDA"], ["MATERIALES_BUSQUEDA"]),
        "zonas": construir_tabla_generica(
            data["ZONAS"], ["CIUDAD", "ZONA", "DESCRIPCION"], ["CIUDAD", "DESCRIPCION"]),
    }

    crear_db(bd, tablas)
    construir_catalogo(bd, tablas.get("parametros"), tablas.get("zonas"))

    print(f"[OK] Registros en bd_cotizador: {len(bd)}")


if __name__ == "__main__":
    main()
