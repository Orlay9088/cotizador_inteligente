"""
Pruebas del motor financiero (app.calculations).
"""


from app.calculations import (
    calcular_cotizacion,
    calcular_utilidad,
    formatear_moneda,
    total_linea,
)


def test_total_linea():
    assert total_linea(100.5, 3) == 301.5


def test_utilidad_margen():
    # MARGEN 35% sobre la base: utilidad = base * 0.35 / 0.65
    utilidad = calcular_utilidad(1000, 0.35, "MARGEN")
    assert abs(utilidad - 538.46) < 0.01


def test_utilidad_markup():
    utilidad = calcular_utilidad(1000, 0.35, "MARKUP")
    assert abs(utilidad - 350.0) < 0.01


def test_cotizacion_porcentaje():
    lineas = [{"total": 1000.0}, {"total": 500.0}]
    r = calcular_cotizacion(lineas, descuento=10.0, descuento_tipo="PORCENTAJE")
    assert r["subtotal"] == 1500.0
    assert r["descuento"] == 150.0
    assert r["base_descuento"] == 1350.0
    # MARGEN 0.35 sobre base 1350
    utilidad_esperada = 1350 * 0.35 / 0.65
    assert abs(r["utilidad"] - utilidad_esperada) < 0.01
    assert abs(r["total"] - (1350 + utilidad_esperada) * 1.19) < 0.01


def test_cotizacion_tipo_valor():
    # Descuento en VALOR (por ejemplo 100.000) sobre subtotal 1.000.000.
    lineas = [{"total": 1000000.0}]
    r = calcular_cotizacion(lineas, descuento=100000.0, descuento_tipo="VALOR")
    assert r["subtotal"] == 1000000.0
    assert r["descuento"] == 100000.0
    assert r["descuento_porcentaje"] == 10.0
    assert r["base_descuento"] == 900000.0


def test_cotizacion_sin_iva():
    lineas = [{"total": 1000.0}]
    r = calcular_cotizacion(lineas, incluir_iva=False)
    assert r["iva"] == 0.0
    assert r["iva_porcentaje"] == 19.0


def test_cotizacion_vacia():
    r = calcular_cotizacion([])
    assert r["subtotal"] == 0.0
    assert r["total"] == 0.0


def test_formatear_moneda():
    assert formatear_moneda(1234567.89) == "$1.234.568"
