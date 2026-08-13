import json
import os
import sqlite3

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.path.join(BASE, "data", "cotizador.db")
CAT = os.path.join(BASE, "data", "catalog.json")

conn = sqlite3.connect(DB)
cur = conn.cursor()

print("Tablas:", [r[0] for r in cur.execute(
    "SELECT name FROM sqlite_master WHERE type='table'").fetchall()])
print("bd_cotizador:", cur.execute("SELECT COUNT(*) FROM bd_cotizador").fetchone()[0])
print("materiales:", cur.execute("SELECT COUNT(*) FROM materiales").fetchone()[0])
print("herrajes:", cur.execute("SELECT COUNT(*) FROM herrajes").fetchone()[0])
print("accesorios:", cur.execute("SELECT COUNT(*) FROM accesorios").fetchone()[0])
print("reglas_costeo:", cur.execute("SELECT COUNT(*) FROM reglas_costeo").fetchone()[0])
print("parametros:", cur.execute("SELECT COUNT(*) FROM parametros").fetchone()[0])
print("zonas:", cur.execute("SELECT COUNT(*) FROM zonas").fetchone()[0])
print()
print("Ejemplo MUEBLES ALTOS (producto + acabado + medidas + precio):")
for row in cur.execute(
    "SELECT PRODUCTO, ACABADO, ANCHO, ALTO, PROFUNDIDAD, PRECIO "
    "FROM bd_cotizador "
    "WHERE CATEGORIA='MUEBLES ALTOS' "
    "AND PRODUCTO LIKE '%LATERAL COMPARTIDO' LIMIT 6"):
    print("  ", row)
print()
print("Ejemplo INSTALACION por ANO y ZONA:")
for row in cur.execute(
    "SELECT PRODUCTO, CIUDAD, ZONA, ANO, TIPO_TARIFA, PRECIO "
    "FROM bd_cotizador WHERE CATEGORIA='INSTALACION' "
    "AND PRODUCTO LIKE '%MOLDURA 2 LADOS%' AND CIUDAD='MEDELLIN' LIMIT 6"):
    print("  ", row)
print()
print("Ejemplo PUERTAS por rango:")
for row in cur.execute(
    "SELECT DESCRIPCION, REFERENCIA, RANGO, ALTO, PRECIO "
    "FROM bd_cotizador WHERE CATEGORIA='PUERTAS' "
    "AND REFERENCIA='PUTK00' LIMIT 6"):
    print("  ", row)

with open(CAT, encoding="utf-8") as f:
    cat = json.load(f)
print()
print("Catálogo: categorias =", cat["categorias"])
print("Catálogo: ciudades =", cat["ciudades"])
print("Catálogo: productos =", len(cat["productos"]))
print("Catálogo: zonas =", cat["zonas_por_ciudad"])
p0 = cat["productos"][0]
print("Catálogo: ejemplo producto =", p0["producto"], "| acabados:", p0["acabados"])

conn.close()
print("\n[OK] Verificación completada")
