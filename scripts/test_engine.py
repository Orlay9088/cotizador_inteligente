"""
Pruebas del motor de precios.

Ejecutar desde la raíz del proyecto:
    python scripts/test_engine.py

Cubre los niveles de coincidencia del diseño del sistema:
    NIVEL 1 y 2 (exacto por medidas y acabado)
    NIVEL 2 servicios (por zona y por año)
    NIVEL 3 rango (puertas)
    NIVEL 4 precio manual autorizado
    Precio no encontrado
"""

import os
import sys

RUTA_RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RUTA_RAIZ, "backend"))

from app.engine import buscar_precio_producto

RESULTADOS = []


def prueba(nombre, estado_esperado, valor_esperado=None):
    """Registra y verifica el resultado de una prueba."""
    def decorador(func):
        def envolver(*args, **kwargs):
            resultado = func(*args, **kwargs)
            ok = resultado["estado_precio"] == estado_esperado
            if valor_esperado is not None:
                ok = ok and abs(resultado["precio_unitario"] - valor_esperado) < 0.01
            RESULTADOS.append((nombre, ok))
            marca = "OK " if ok else "FALLO"
            print(f"  [{marca}] {nombre}")
            print(f"         estado: {resultado['estado_precio']} | "
                  f"precio: {resultado.get('precio_unitario')} | "
                  f"fuente: {resultado.get('fuente_precio')} | "
                  f"nivel: {resultado.get('nivel')}")
            if resultado.get("mensaje"):
                print(f"         mensaje: {resultado['mensaje']}")
            return resultado
        return envolver
    return decorador


@prueba("MUEBLE ALTO RH/RH 700x700x320", "PRECIO ENCONTRADO", 225.238)
def t1():
    return buscar_precio_producto({
        "producto": "MA 2P ABATIBLES LATERAL COMPARTIDO",
        "categoria": "MUEBLES ALTOS",
        "acabado": "RH/RH",
        "ancho": 700, "alto": 700, "profundidad": 320,
    })


@prueba("MUEBLE ALTO STD/STD 900x900x320", "PRECIO ENCONTRADO", 264.011)
def t2():
    return buscar_precio_producto({
        "producto": "MA 2P ABATIBLES LATERAL COMPARTIDO",
        "categoria": "MUEBLES ALTOS",
        "acabado": "STD/STD",
        "ancho": 900, "alto": 900, "profundidad": 320,
    })


@prueba("INSTALACION ZONA 2 MEDELLIN", "PRECIO ENCONTRADO", 146460.7386)
def t3():
    return buscar_precio_producto({
        "producto": "MARCO, PUERTA ENTAMBORADA, CHAPA, MOLDURA 2 LADOS Y TOPE",
        "tipo": "SERVICIO",
        "concepto": "INSTALACION",
        "ciudad": "MEDELLIN",
        "zona": 2,
    })


@prueba("INSTALACION AÑO 2026 MEDELLIN", "PRECIO ENCONTRADO", 127357.164)
def t4():
    return buscar_precio_producto({
        "producto": "MARCO, PUERTA ENTAMBORADA, CHAPA, MOLDURA 2 LADOS Y TOPE",
        "tipo": "SERVICIO",
        "concepto": "INSTALACION",
        "ciudad": "MEDELLIN",
        "ano": "2026",
    })


@prueba("PUERTA RANGO ancho 75 x 205", "PRECIO POR RANGO", 123000)
def t5():
    return buscar_precio_producto({
        "producto": "PUERTA OKUME BASIC",
        "categoria": "PUERTAS",
        "referencia": "PUTK00",
        "ancho": 75, "alto": 205,
    })


@prueba("PUERTA fuera de rango (ancho 120)", "PRECIO NO ENCONTRADO")
def t6():
    return buscar_precio_producto({
        "producto": "PUERTA OKUME BASIC",
        "categoria": "PUERTAS",
        "referencia": "PUTK00",
        "ancho": 120, "alto": 205,
    })


@prueba("ACCESORIO BISAGRA HBP444-01", "PRECIO ENCONTRADO", 3184)
def t7():
    return buscar_precio_producto({
        "producto": "BISAGRA EN ACERO ZINC OMEGA 3\"X1.8MM",
        "tipo": "ACCESORIO",
        "referencia": "HBP444-01",
    })


@prueba("Configuración inexistente", "PRECIO NO ENCONTRADO")
def t8():
    return buscar_precio_producto({
        "producto": "MA 2P ABATIBLES LATERAL COMPARTIDO",
        "categoria": "MUEBLES ALTOS",
        "acabado": "ACABADO FANTASIA",
        "ancho": 700, "alto": 700, "profundidad": 320,
    })


@prueba("PRECIO MANUAL AUTORIZADO", "PRECIO MANUAL", 500000)
def t9():
    return buscar_precio_producto({
        "producto": "MA 2P ABATIBLES LATERAL COMPARTIDO",
        "categoria": "MUEBLES ALTOS",
        "acabado": "ACABADO FANTASIA",
        "ancho": 700, "alto": 700, "profundidad": 320,
        "precio_manual": 500000,
        "motivo_precio_manual": "Cotización especial autorizada.",
    })


PRUEBAS = [t1, t2, t3, t4, t5, t6, t7, t8, t9]


if __name__ == "__main__":
    print("=" * 70)
    print("PRUEBAS DEL MOTOR DE PRECIOS")
    print("=" * 70)
    for p in PRUEBAS:
        p()
    print("=" * 70)
    total = len(RESULTADOS)
    ok = sum(1 for _, o in RESULTADOS if o)
    print(f"RESULTADO: {ok}/{total} pruebas superadas")
    sys.exit(0 if ok == total else 1)
