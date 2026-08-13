# Guía de Usuario — Sistema de Cotización Inteligente

## Inicio

1. Inicie el servidor con `iniciar.bat` (o `python run.py` desde `backend/`).
2. Abra **http://127.0.0.1:8080** en el navegador (recomendado: Chrome o Edge).

## Pantalla principal

La interfaz tiene tres bloques:

1. **Configuración del producto** (izquierda): seleccione los filtros en orden.
2. **Carrito y datos de la cotización** (centro/derecha): líneas agregadas,
   cliente, ciudad, zona, año, descuento y resumen en tiempo real.
3. **Pestañas**: *Cotizador* · *Histórico*.

## Cotizar un producto

1. En **Categoría** elija el grupo (PUERTAS, MUEBLES ALTOS, MUEBLES BAJOS,
   MARCOS, ACCESORIOS, INSTALACION, PRODUCCION…).
2. En **Producto** elija el artículo. Según el producto aparecerán:
   - **Referencia** (códigos del fabricante),
   - **Acabado** (RH/RH, STD/STD, CRUDO…),
   - **Medidas** (ancho/alto/profundidad) o **Rango** (puertas: HASTA 70,
     HASTA 80…) y **Alto**,
   - **Cantidad**.
3. Haga clic en **Consultar precio**. El sistema mostrará:
   - **Estado**: `PRECIO ENCONTRADO`, `PRECIO POR RANGO` (se usó un rango
     mayor al solicitado) o `PRECIO NO ENCONTRADO`.
   - **Precio de venta** unitario y el detalle de cómo se obtuvo.
   - En caso de no encontrar precio, se activa el campo **Precio manual**
     donde debe ingresar un valor y un **motivo obligatorio**.
4. Si el precio es correcto, haga clic en **Agregar al carrito**.

> Si un producto no aparece en el selector, use la **búsqueda** por texto
> (botón de búsqueda) que localiza productos similares por referencia o nombre.

## Confirmar la cotización

1. Verifique las líneas en el carrito (puede eliminar líneas).
2. Diligencie **Cliente** (obligatorio).
3. Confirme **Ciudad**, **Zona** y **Año** (se preseleccionan los valores por
   defecto del sistema; son importantes para servicios).
4. Si aplica, ingrese un **descuento** (máximo 15 %).
5. Revise el **resumen**: subtotal, descuento, utilidad, IVA y total.
6. Haga clic en **Generar cotización**.

Se mostrará el **documento de cotización** con numeración `COT-AÑO-NÚMERO`
(listo para imprimir o guardar). La cotización queda registrada.

## Exportar una cotización (PDF y Excel)

En el documento recién generado o en el detalle de cualquier cotización del
histórico encontrará dos botones:

- **Ver PDF**: abre una vista imprimible en una pestaña nueva. Desde el
  navegador use *Imprimir → Guardar como PDF* (Ctrl+P).
- **Descargar Excel**: descarga un archivo `.xlsx` con la cotización completa
  (cliente, líneas, fuentes de precio y totales).

## Histórico

En la pestaña **Histórico** puede:

- Ver todas las cotizaciones generadas (consecutivo, cliente, fecha, total).
- **Abrir** una cotización para ver su detalle completo.
- **Finalizar** una cotización (cambia su estado; las líneas no se pueden
  modificar).
- Cambiar el **cliente** de una cotización abierta desde el detalle.
- **Ver PDF** o **Descargar Excel** desde el detalle de la cotización.

## Estados de una cotización

| Estado       | Significado                                      |
|--------------|--------------------------------------------------|
| CREADA       | Guardada, aún puede editarse el cliente          |
| FINALIZADA   | Cerrada, lista para envío; ya no admite cambios  |

## Estados de precio (líneas)

| Estado               | Qué significa                                  |
|----------------------|------------------------------------------------|
| PRECIO ENCONTRADO    | Coincidencia exacta en la tabla maestra        |
| PRECIO POR RANGO     | Se usó un rango de medida mayor (advertencia)  |
| PRECIO MANUAL        | Precio definido por el asesor (con motivo)     |
| PRECIO NO ENCONTRADO | No hay precio; se exige precio manual          |

## Buenas prácticas

- Revise siempre el **estado del precio** antes de agregar al carrito.
- Cuando aparezca `PRECIO POR RANGO`, confirme que el cliente acepta la medida
  del rango mayor; de lo contrario, use precio manual con el valor real.
- Valide la **zona/año** en servicios de instalación y producción: cambian el
  precio de la línea.
