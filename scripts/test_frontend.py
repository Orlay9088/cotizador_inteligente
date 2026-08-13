"""
Prueba end-to-end del frontend con navegador headless (Edge/Chrome del sistema).

Usa Playwright para cargar la página y ejercitar el flujo completo:
  1. Cargar catálogo.
  2. Seleccionar categoría -> producto -> acabado -> medidas.
  3. Consultar precio.
  4. Agregar al carrito (múltiples productos).
  5. Generar cotización y verificar el consecutivo en el preview.
  6. Revisar el histórico.

Ejecutar con el servidor levantado en el puerto 8080.
"""

import os
import sys

from playwright.sync_api import sync_playwright

BASE = f"http://127.0.0.1:{os.environ.get('PORT', '8080')}"


def main():
    resultados = []
    with sync_playwright() as p:
        try:
            navegador = p.chromium.launch(channel="msedge", headless=True)
        except Exception:  # noqa: BLE001 - si no hay Edge se usa Chromium por defecto
            navegador = p.chromium.launch(headless=True)
        pagina = navegador.new_page()
        errores_consola = []
        pagina.on("console", lambda msg: errores_consola.append(msg.text)
                  if msg.type == "error" else None)
        pagina.on("pageerror", lambda exc: errores_consola.append(str(exc)))

        pagina.goto(BASE, wait_until="networkidle")
        titulo = pagina.title()
        resultados.append(("Título de la página", "Cotización" in titulo))
        print("Título:", titulo)

        # 1. Seleccionar categoría MUEBLES ALTOS
        pagina.select_option("#categoria", label="MUEBLES ALTOS")
        pagina.wait_for_function(
            "document.querySelector('#producto').options.length > 1")
        pagina.select_option("#producto", label="MA 2P ABATIBLES LATERAL COMPARTIDO")
        pagina.wait_for_function(
            "document.querySelector('#acabado').options.length > 1")
        pagina.select_option("#acabado", label="RH/RH")
        pagina.wait_for_selector("#dim-ancho")
        pagina.select_option("#dim-ancho", "700")
        pagina.select_option("#dim-alto", "700")
        pagina.select_option("#dim-prof", "320")
        pagina.fill("#cantidad", "2")

        pagina.click("button:has-text('Consultar precio')")
        pagina.wait_for_selector("#caja-precio.visible")
        estado = pagina.text_content("#estado-precio").strip()
        resultados.append(("Precio consultado (estado)", estado == "PRECIO ENCONTRADO"))
        print("Estado precio:", estado)

        pagina.click("button:has-text('Agregar al carrito')")
        pagina.wait_for_selector("#cuerpo-carrito tr")
        filas = pagina.locator("#cuerpo-carrito tr").count()
        resultados.append(("Línea agregada al carrito", filas == 1))
        print("Filas carrito:", filas)

        # 2. Agregar una puerta por rango
        pagina.select_option("#categoria", label="PUERTAS")
        pagina.wait_for_function(
            "document.querySelector('#producto').options.length > 1")
        pagina.select_option("#producto", label="PUERTA OKUME BASIC")
        pagina.wait_for_function(
            "document.querySelector('#referencia').options.length > 1")
        pagina.select_option("#referencia", "PUTK00")
        pagina.wait_for_selector("#dim-ancho")
        pagina.select_option("#dim-ancho", "HASTA 80")
        pagina.select_option("#dim-alto", "205")
        pagina.fill("#cantidad", "1")
        pagina.click("button:has-text('Consultar precio')")
        pagina.wait_for_selector("#caja-precio.visible")
        estado = pagina.text_content("#estado-precio").strip()
        resultados.append(("Puerta por rango (estado)", estado == "PRECIO POR RANGO"))
        print("Estado puerta:", estado)
        pagina.click("button:has-text('Agregar al carrito')")
        pagina.wait_for_selector("#cuerpo-carrito tr:nth-child(2)")
        filas = pagina.locator("#cuerpo-carrito tr").count()
        resultados.append(("Segunda línea agregada", filas == 2))
        print("Filas carrito tras puerta:", filas)

        # 3. Verificar resumen en tiempo real
        total_texto = pagina.text_content("#resumen-total").strip()
        resultados.append(("Resumen total mostrado", total_texto != "$0"))
        print("Resumen total:", total_texto)

        # 4. Generar cotización
        pagina.fill("#cliente", "CLIENTE PRUEBA E2E")
        pagina.click("button:has-text('Generar cotización')")
        pagina.wait_for_selector("#preview-cotizacion:not(.oculto)")
        consecutivo = pagina.text_content("#preview-consecutivo").strip()
        resultados.append(("Preview generado con consecutivo", consecutivo.startswith("COTIZACIÓN COT-")))
        print("Consecutivo:", consecutivo)

        # 5. Histórico
        pagina.click("#tab-boton-historico")
        pagina.wait_for_selector(".tarjeta-cotizacion")
        tarjetas = pagina.locator(".tarjeta-cotizacion").count()
        resultados.append(("Histórico muestra cotizaciones", tarjetas >= 1))
        print("Tarjetas histórico:", tarjetas)
        pagina.locator(".tarjeta-cotizacion").first.click()
        pagina.wait_for_selector("#detalle-historico-contenido")
        detalles = pagina.text_content("#detalle-historico-contenido")
        resultados.append(("Detalle histórico con total", "TOTAL" in detalles))
        print("Detalle histórico OK")

        # 6. Errores de consola JS
        resultados.append(("Sin errores de consola JS", len(errores_consola) == 0))
        if errores_consola:
            print("ERRORES DE CONSOLA:")
            for e in errores_consola:
                print("  -", e[:200])

        navegador.close()

    print("=" * 60)
    total = len(resultados)
    ok = sum(1 for _, b in resultados if b)
    for nombre, b in resultados:
        print(f"  [{'OK ' if b else 'FALLO'}] {nombre}")
    print(f"RESULTADO: {ok}/{total}")
    sys.exit(0 if ok == total else 1)


if __name__ == "__main__":
    main()
