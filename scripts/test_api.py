"""
Prueba de la API (requiere el servidor uvicorn levantado, por defecto puerto 8080).

Ejecutar:
    python scripts/test_api.py
"""

import json
import os
import sys
import urllib.request

BASE = f"http://127.0.0.1:{os.environ.get('PORT', '8080')}"


def get(ruta):
    with urllib.request.urlopen(BASE + ruta) as r:
        return json.loads(r.read().decode("utf-8"))


def post(ruta, data):
    req = urllib.request.Request(
        BASE + ruta,
        data=json.dumps(data).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    print("1) HEALTH:", get("/api/health"))
    print("2) PARAMETROS:", get("/api/parametros"))
    cat = get("/api/products/categories")
    print("3) CATEGORIAS:", len(cat["categorias"]))

    precio = post("/api/products/price", {
        "producto": "MA 2P ABATIBLES LATERAL COMPARTIDO",
        "categoria": "MUEBLES ALTOS",
        "acabado": "RH/RH",
        "ancho": 700, "alto": 700, "profundidad": 320,
        "cantidad": 3,
    })
    print("4) PRICE:", json.dumps(precio, ensure_ascii=False))

    q = post("/api/quotes/", {
        "cliente": "EMPRESA XYZ",
        "empresa": "XYZ S.A.S",
        "ciudad": "MEDELLIN",
        "zona": 2,
        "asesor": "JUAN PEREZ",
        "descuento": 5,
        "descuento_tipo": "PORCENTAJE",
        "modalidad_utilidad": "MARGEN",
        "utilidad": 20,
        "productos": [
            {"producto": "MA 2P ABATIBLES LATERAL COMPARTIDO",
             "categoria": "MUEBLES ALTOS", "acabado": "RH/RH",
             "ancho": 700, "alto": 700, "profundidad": 320, "cantidad": 2},
            {"producto": "PUERTA OKUME BASIC", "categoria": "PUERTAS",
             "referencia": "PUTK00", "ancho": 75, "alto": 205, "cantidad": 1},
            {"producto": "MARCO, PUERTA ENTAMBORADA, CHAPA, MOLDURA 2 LADOS Y TOPE",
             "tipo": "SERVICIO", "concepto": "INSTALACION",
             "ciudad": "MEDELLIN", "zona": 2, "cantidad": 5},
        ],
    })
    print("\n5) COTIZACION CREADA")
    print("   consecutivo:", q["consecutivo"], "| estado:", q["estado"])
    for l in q["lineas"]:
        print(f"   {l['producto'][:45]:<45} x{l['cantidad']} = {l['total']:12,.2f}  [{l['estado_precio']}]")
    print(f"   subtotal={q['subtotal']:,.2f} desc={q['descuento']:,.2f} "
          f"util={q['utilidad']:,.2f} iva={q['iva']:,.2f} TOTAL={q['total']:,.2f}")
    print("   advertencias:", q["advertencias"])

    detalle = get("/api/quotes/" + q["id"])
    print("\n6) DETALLE RECUPERADO:", detalle["consecutivo"], detalle["cliente"], "| lineas:", len(detalle["lineas"]))

    lista = get("/api/quotes/")
    print(f"\n7) LISTADO: {len(lista)} cotizaciones en histórico")
    for c in lista[:5]:
        print("   -", c["consecutivo"], c["fecha"], c["cliente"], c["total"], c["estado"])

    fin = post("/api/quotes/" + q["id"] + "/finalize", {})
    print("\n8) FINALIZAR:", fin)

    print("\n[OK] Prueba de API completada")


if __name__ == "__main__":
    try:
        main()
    except urllib.error.HTTPError as e:
        print("ERROR HTTP", e.code, e.read().decode("utf-8", errors="replace"))
        sys.exit(1)
    except Exception as e:  # noqa: BLE001 - script de prueba
        print("ERROR:", e)
        sys.exit(1)
