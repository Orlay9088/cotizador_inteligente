"""
Pruebas del motor de precios (app.engine).

Cubre los niveles de coincidencia del diseño del sistema:
    NIVEL 1 y 2 (exacto por medidas y acabado)
    NIVEL 2 servicios (por zona y por año)
    NIVEL 3 rango (puertas)
    NIVEL 4 precio manual autorizado
    Precio no encontrado
"""

import pytest
from app.engine import buscar_precio_producto


def consulta(cfg):
    return buscar_precio_producto(cfg)


def test_mueble_alto_rh_700x700x320():
    r = consulta({
        "producto": "MA 2P ABATIBLES LATERAL COMPARTIDO",
        "categoria": "MUEBLES ALTOS",
        "acabado": "RH/RH",
        "ancho": 700, "alto": 700, "profundidad": 320,
    })
    assert r["estado_precio"] == "PRECIO ENCONTRADO"
    assert abs(r["precio_unitario"] - 225.238) < 0.01


def test_mueble_alto_std_900x900x320():
    r = consulta({
        "producto": "MA 2P ABATIBLES LATERAL COMPARTIDO",
        "categoria": "MUEBLES ALTOS",
        "acabado": "STD/STD",
        "ancho": 900, "alto": 900, "profundidad": 320,
    })
    assert r["estado_precio"] == "PRECIO ENCONTRADO"
    assert abs(r["precio_unitario"] - 264.011) < 0.01


def test_instalacion_zona_2_medellin():
    r = consulta({
        "producto": "MARCO, PUERTA ENTAMBORADA, CHAPA, MOLDURA 2 LADOS Y TOPE",
        "tipo": "SERVICIO",
        "concepto": "INSTALACION",
        "ciudad": "MEDELLIN",
        "zona": 2,
    })
    assert r["estado_precio"] == "PRECIO ENCONTRADO"
    assert abs(r["precio_unitario"] - 146460.7386) < 0.01


def test_instalacion_ano_2026_medellin():
    r = consulta({
        "producto": "MARCO, PUERTA ENTAMBORADA, CHAPA, MOLDURA 2 LADOS Y TOPE",
        "tipo": "SERVICIO",
        "concepto": "INSTALACION",
        "ciudad": "MEDELLIN",
        "ano": "2026",
    })
    assert r["estado_precio"] == "PRECIO ENCONTRADO"
    assert abs(r["precio_unitario"] - 127357.164) < 0.01


def test_puerta_rango_ancho_75x205():
    r = consulta({
        "producto": "PUERTA OKUME BASIC",
        "categoria": "PUERTAS",
        "referencia": "PUTK00",
        "ancho": 75, "alto": 205,
    })
    assert r["estado_precio"] == "PRECIO POR RANGO"
    assert abs(r["precio_unitario"] - 123000) < 0.01


def test_puerta_fuera_de_rango():
    r = consulta({
        "producto": "PUERTA OKUME BASIC",
        "categoria": "PUERTAS",
        "referencia": "PUTK00",
        "ancho": 120, "alto": 205,
    })
    assert r["estado_precio"] == "PRECIO NO ENCONTRADO"


def test_accesorio_bisagra_hbp444():
    r = consulta({
        "producto": "BISAGRA EN ACERO ZINC OMEGA 3\"X1.8MM",
        "tipo": "ACCESORIO",
        "referencia": "HBP444-01",
    })
    assert r["estado_precio"] == "PRECIO ENCONTRADO"
    assert abs(r["precio_unitario"] - 3184) < 0.01


def test_configuracion_inexistente():
    r = consulta({
        "producto": "MA 2P ABATIBLES LATERAL COMPARTIDO",
        "categoria": "MUEBLES ALTOS",
        "acabado": "ACABADO FANTASIA",
        "ancho": 700, "alto": 700, "profundidad": 320,
    })
    assert r["estado_precio"] == "PRECIO NO ENCONTRADO"


def test_precio_manual_autorizado():
    r = consulta({
        "producto": "MA 2P ABATIBLES LATERAL COMPARTIDO",
        "categoria": "MUEBLES ALTOS",
        "acabado": "ACABADO FANTASIA",
        "ancho": 700, "alto": 700, "profundidad": 320,
        "precio_manual": 500000,
        "motivo_precio_manual": "Cotización especial autorizada.",
    })
    assert r["estado_precio"] == "PRECIO MANUAL"
    assert abs(r["precio_unitario"] - 500000) < 0.01
    assert r["nivel"] == "NIVEL 4"


@pytest.mark.parametrize("nivel,esperado", [
    ("NIVEL 1", "Coincidencia exacta"),
    ("NIVEL 3", "rango"),
    (None, ""),
])
def test_describir_regla(nivel, esperado):
    from app.rules import describir_regla
    assert esperado in describir_regla(nivel)
