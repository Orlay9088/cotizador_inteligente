"""
Pruebas de reglas de cotización: consecutivo por año y atómico, descuento,
inmutabilidad y persistencia de líneas.
"""

import threading

from app.routes.quotes import _siguiente_consecutivo


def _payload(producto="MA 2P ABATIBLES LATERAL COMPARTIDO"):
    return {
        "cliente": "EMPRESA DE PRUEBA",
        "ano": "2026",
        "productos": [{
            "producto": producto,
            "categoria": "MUEBLES ALTOS",
            "acabado": "RH/RH",
            "ancho": 700, "alto": 700, "profundidad": 320,
            "cantidad": 1,
        }],
    }


def test_consecutivo_por_ano(cliente, bd_temporal):
    """Cada año tiene su propio contador."""
    r1 = cliente.post("/api/quotes", json=_payload())
    r2 = cliente.post("/api/quotes", json={**_payload(), "ano": "2027"})
    assert r1.json()["consecutivo"] == "COT-2026-000001"
    assert r2.json()["consecutivo"] == "COT-2027-000001"
    r3 = cliente.post("/api/quotes", json=_payload())
    assert r3.json()["consecutivo"] == "COT-2026-000002"


def test_consecutivo_atomico(cliente, bd_temporal):
    """Dos peticiones simultáneas no duplican el consecutivo."""
    numeros = []

    def crear():
        r = cliente.post("/api/quotes", json=_payload())
        consecutivo = r.json()["consecutivo"]
        numeros.append(consecutivo)

    hilos = [threading.Thread(target=crear) for _ in range(5)]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()

    unicos = set(numeros)
    assert len(unicos) == 5, f"Consecutivos duplicados: {numeros}"
    assert numeros == sorted(numeros)


def test_finalizar_y_vencer(cliente, bd_temporal):
    r = cliente.post("/api/quotes", json=_payload())
    id_cot = r.json()["id"]

    fin = cliente.post(f"/api/quotes/{id_cot}/finalize")
    assert fin.status_code == 200
    assert fin.json()["estado"] == "ENVIADA"

    # Finalizar de nuevo no revierte el estado.
    fin2 = cliente.post(f"/api/quotes/{id_cot}/finalize")
    assert fin2.json()["estado"] == "ENVIADA"

    # Cambio de estado manual.
    cambio = cliente.post(f"/api/quotes/{id_cot}/estado", json={"estado": "ACEPTADA"})
    assert cambio.status_code == 200
    assert cambio.json()["estado"] == "ACEPTADA"


def test_no_finalizar_sin_precio(cliente, bd_temporal):
    payload = _payload()
    payload["productos"][0] = {
        "producto": "PUERTA OKUME BASIC",
        "categoria": "PUERTAS",
        "referencia": "PUTK00",
        "ancho": 120, "alto": 205,  # fuera de rango -> PRECIO NO ENCONTRADO
        "cantidad": 1,
    }
    r = cliente.post("/api/quotes", json=payload)
    assert r.status_code == 200
    assert r.json()["lineas"][0]["estado_precio"] == "PRECIO NO ENCONTRADO"

    fin = cliente.post(f"/api/quotes/{r.json()['id']}/finalize")
    assert fin.status_code == 400


def test_descuento_tipo_valor_se_valida(cliente, bd_temporal):
    """Un descuento en VALOR mayor al máximo genera advertencia."""
    payload = _payload()
    payload["descuento_tipo"] = "VALOR"
    payload["descuento"] = 1_000_000  # mayor al 15% de una cotización pequeña
    r = cliente.post("/api/quotes", json=payload)
    assert r.status_code == 200
    advertencias = r.json()["advertencias"]
    assert any("DESCUENTO SUPERIOR" in a for a in advertencias)


def test_descuento_porcentaje_normal(cliente, bd_temporal):
    payload = _payload()
    payload["descuento_tipo"] = "PORCENTAJE"
    payload["descuento"] = 10.0
    r = cliente.post("/api/quotes", json=payload)
    assert r.status_code == 200
    assert r.json()["descuento_porcentaje"] == 10.0
    assert r.json()["advertencias"] == []


def test_cantidad_entera_en_detalle(cliente, bd_temporal):
    payload = _payload()
    payload["productos"][0]["cantidad"] = 3
    r = cliente.post("/api/quotes", json=payload)
    assert r.status_code == 200
    assert r.json()["lineas"][0]["cantidad"] == 3
    assert r.json()["lineas"][0]["total"] == round(r.json()["lineas"][0]["precio_unitario"] * 3, 2)


def test_siguiente_consecutivo_bd(bd_temporal):
    """Verifica la asignación atómica con una conexión por petición (como en producción)."""
    from app.routes import quotes as modulo_quotes

    conn1 = modulo_quotes._conectar()
    n1 = _siguiente_consecutivo(conn1, "2026")
    conn1.commit()
    conn1.close()

    conn2 = modulo_quotes._conectar()
    n2 = _siguiente_consecutivo(conn2, "2026")
    conn2.commit()
    conn2.close()

    assert (n1, n2) == (1, 2)


def test_exportar_pdf(cliente, bd_temporal):
    """La vista imprimible devuelve HTML con los datos de la cotización."""
    creada = cliente.post("/api/quotes", json=_payload()).json()
    r = cliente.get(f"/api/quotes/{creada['id']}/imprimir")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/html")
    assert creada["consecutivo"] in r.text
    assert "COT-2026-000001" in r.text
    assert "TOTAL" in r.text
    assert r.text.count("<tr>") >= 1


def test_exportar_excel(cliente, bd_temporal):
    """La descarga Excel es un archivo .xlsx válido con totales."""
    creada = cliente.post("/api/quotes", json=_payload()).json()
    r = cliente.get(f"/api/quotes/{creada['id']}/excel")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/vnd.openxmlformats-officedocument")
    assert creada["consecutivo"].replace("/", "-") + ".xlsx" in r.headers["content-disposition"]
    assert len(r.content) > 1000

    import io

    import openpyxl

    wb = openpyxl.load_workbook(io.BytesIO(r.content))
    ws = wb.active
    valores = [c.value for fila in ws.iter_rows() for c in fila]
    assert ws.title == "Cotización"
    assert creada["consecutivo"] in valores
    assert "TOTAL" in valores
