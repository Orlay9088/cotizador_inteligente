"""
Pruebas de la API (app.main + rutas) con TestClient.

No requiere servidor levantado: usa el cliente ASGI de FastAPI.
La creación de cotizaciones corre contra una base temporal.
"""


def test_health(cliente):
    r = cliente.get("/api/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["empresa"] == "INTERDOORS S.A.S"
    assert data["iva"] == 0.19


def test_parametros(cliente):
    r = cliente.get("/api/parametros")
    assert r.status_code == 200
    assert r.json()["MARGEN_DEFAULT"] == 0.35


def test_catalog(cliente):
    r = cliente.get("/api/products/catalog")
    assert r.status_code == 200
    data = r.json()
    assert len(data["categorias"]) >= 20
    assert len(data["productos"]) > 100
    assert "MUEBLES ALTOS" in data["categorias"]


def test_filtros_por_categoria(cliente):
    r = cliente.get("/api/products/filters", params={"categoria": "PUERTAS"})
    assert r.status_code == 200
    productos = r.json()["productos"]
    assert len(productos) >= 1
    assert all(p["categoria"] == "PUERTAS" for p in productos)


def test_consulta_precio(cliente):
    r = cliente.post("/api/products/price", json={
        "producto": "MA 2P ABATIBLES LATERAL COMPARTIDO",
        "categoria": "MUEBLES ALTOS",
        "acabado": "RH/RH",
        "ancho": 700, "alto": 700, "profundidad": 320,
    })
    assert r.status_code == 200
    data = r.json()
    assert data["estado_precio"] == "PRECIO ENCONTRADO"
    assert abs(data["precio_unitario"] - 225.238) < 0.01


def test_consulta_precio_no_encontrado(cliente):
    # Acabado válido pero medidas inexistentes en la tabla maestra.
    r = cliente.post("/api/products/price", json={
        "producto": "MA 2P ABATIBLES LATERAL COMPARTIDO",
        "categoria": "MUEBLES ALTOS",
        "acabado": "RH/RH",
        "ancho": 555, "alto": 555, "profundidad": 320,
    })
    assert r.status_code == 200
    assert r.json()["estado_precio"] == "PRECIO NO ENCONTRADO"


def test_consulta_precio_incompatibilidad(cliente):
    # Acabado no permitido para el producto -> rechazado por reglas de negocio.
    r = cliente.post("/api/products/price", json={
        "producto": "MA 2P ABATIBLES LATERAL COMPARTIDO",
        "categoria": "MUEBLES ALTOS",
        "acabado": "ACABADO FANTASIA",
        "ancho": 700, "alto": 700, "profundidad": 320,
    })
    assert r.status_code == 400


def test_consulta_precio_invalida_cantidad(cliente):
    r = cliente.post("/api/products/price", json={
        "producto": "PUERTA OKUME BASIC",
        "cantidad": 0,
    })
    assert r.status_code == 422


def test_crear_y_recuperar_cotizacion(cliente, bd_temporal):
    body = {
        "cliente": "EMPRESA DE PRUEBA",
        "productos": [{
            "producto": "MA 2P ABATIBLES LATERAL COMPARTIDO",
            "categoria": "MUEBLES ALTOS",
            "acabado": "RH/RH",
            "ancho": 700, "alto": 700, "profundidad": 320,
            "cantidad": 2,
        }],
    }
    r = cliente.post("/api/quotes", json=body)
    assert r.status_code == 200
    data = r.json()
    assert data["consecutivo"].startswith("COT-")
    assert data["total"] > 0
    assert data["estado"] == "BORRADOR"
    assert len(data["lineas"]) == 1

    detalle = cliente.get(f"/api/quotes/{data['id']}")
    assert detalle.status_code == 200
    assert detalle.json()["cliente"] == "EMPRESA DE PRUEBA"

    lista = cliente.get("/api/quotes")
    assert lista.status_code == 200
    assert any(c["id"] == data["id"] for c in lista.json())


def test_cliente_obligatorio(cliente, bd_temporal):
    r = cliente.post("/api/quotes", json={
        "cliente": "",
        "productos": [],
    })
    assert r.status_code == 400
