"""
Endpoints de cotizaciones.

POST /api/quotes                    -> crear/calcular una cotización
GET  /api/quotes                    -> listar cotizaciones
GET  /api/quotes/{id}               -> detalle de una cotización
POST /api/quotes/{id}/finalize      -> finalizar cotización
POST /api/quotes/{id}/estado        -> cambiar estado

Las cotizaciones finalizadas son INMUTABLES: los precios quedan guardados
incluso si la tabla maestra cambia después (versión de precios).
"""

import html
import json
import sqlite3
import uuid
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from string import Template

from fastapi import APIRouter, HTTPException
from fastapi.responses import HTMLResponse, StreamingResponse

from ..calculations import calcular_cotizacion, formatear_moneda, total_linea
from ..config import RUTA_DB, RUTA_PLANTILLA, parametros_del_sistema
from ..engine import buscar_precio_producto
from ..models import (
    CotizacionRequest,
    CotizacionResponse,
    LineaCotizacion,
)
from ..rules import validar_configuracion, validar_descuento

router = APIRouter()

_PLANTILLA_COTIZACION = Template(Path(RUTA_PLANTILLA).read_text(encoding="utf-8"))

ESTADOS = ["BORRADOR", "ENVIADA", "ACEPTADA", "RECHAZADA", "VENCIDA", "CANCELADA"]


# ---------------------------------------------------------------------------
# Almacenamiento
# ---------------------------------------------------------------------------

def _conectar():
    conn = sqlite3.connect(RUTA_DB)
    conn.execute(
        "CREATE TABLE IF NOT EXISTS cotizaciones ("
        "id TEXT PRIMARY KEY, consecutivo TEXT, fecha TEXT, cliente TEXT,"
        "empresa TEXT, ciudad TEXT, zona REAL, asesor TEXT, subtotal REAL,"
        "descuento REAL, utilidad REAL, base_imponible REAL, iva REAL,"
        "total REAL, estado TEXT, datos TEXT)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS detalle_cotizacion ("
        "id TEXT, id_linea INTEGER, tipo_registro TEXT, producto TEXT,"
        "referencia TEXT, descripcion TEXT, cantidad INTEGER, precio_unitario REAL,"
        "total REAL, tipo_precio TEXT, fuente_precio TEXT, estado_precio TEXT,"
        "configuracion TEXT)"
    )
    conn.execute(
        "CREATE TABLE IF NOT EXISTS secuencia (id TEXT PRIMARY KEY, consecutivo INTEGER)"
    )
    return conn


def _siguiente_consecutivo(conn, ano: str) -> int:
    """
    Asigna el siguiente número de forma ATÓMICA y con contador POR AÑO.

    Cada año tiene su propio contador (id = año), por lo que COT-2026-000001
    y COT-2027-000001 pueden convivir sin colisionar. `BEGIN IMMEDIATE` toma
    el bloqueo de escritura antes de incrementar, evitando consecutivos
    duplicados cuando dos peticiones llegan a la vez.
    """
    conn.execute("BEGIN IMMEDIATE")
    conn.execute(
        "INSERT OR IGNORE INTO secuencia (id, consecutivo) VALUES (?, 0)",
        (str(ano),),
    )
    fila = conn.execute(
        "UPDATE secuencia SET consecutivo = consecutivo + 1 "
        "WHERE id = ? RETURNING consecutivo",
        (str(ano),),
    ).fetchone()
    return int(fila[0])


# ---------------------------------------------------------------------------
# Construcción de la cotización
# ---------------------------------------------------------------------------

def _construir_lineas(request: CotizacionRequest) -> list[dict]:
    """Calcula cada línea (productos y servicios) con el motor de precios."""
    parametros = parametros_del_sistema()
    ano_por_defecto = str(parametros.get("ANO_DEFAULT", "2026"))
    ciudad_por_defecto = request.ciudad or parametros.get("CIUDAD_DEFAULT", "MEDELLIN")
    zona_por_defecto = request.zona or parametros.get("ZONA_DEFAULT", 1)

    lineas = []
    id_linea = 1

    todos = [("PRODUCTO", p) for p in request.productos]
    for s in request.servicios or []:
        todos.append(("SERVICIO", s))

    for tipo, item in todos:
        config = item.model_dump()
        config["tipo"] = tipo
        config["ciudad"] = config.get("ciudad") or ciudad_por_defecto
        config["zona"] = config.get("zona") or zona_por_defecto
        config["ano"] = config.get("ano") or ano_por_defecto

        validacion = validar_configuracion(config)
        if validacion["errores"]:
            raise HTTPException(status_code=400, detail="; ".join(validacion["errores"]))

        resultado = buscar_precio_producto(config)

        precio = resultado["precio_unitario"]
        cantidad = config.get("cantidad", 1)

        lineas.append({
            "id_linea": id_linea,
            "tipo_registro": tipo,
            "producto": config.get("producto") or "",
            "referencia": config.get("referencia"),
            "descripcion": config.get("descripcion"),
            "cantidad": cantidad,
            "precio_unitario": precio or 0,
            "total": total_linea(precio or 0, cantidad),
            "tipo_precio": resultado["tipo_precio"],
            "fuente_precio": resultado["fuente_precio"],
            "estado_precio": resultado["estado_precio"],
            "unidad": resultado["unidad"],
            "configuracion": config,
        })
        id_linea += 1

    return lineas


def _generar_respuesta(
    request: CotizacionRequest,
    lineas: list[dict],
    advertencias: list[str],
    estado: str = "BORRADOR",
    id_cotizacion: str | None = None,
    consecutivo: str | None = None,
    fecha: str | None = None,
    calculos: dict | None = None,
) -> CotizacionResponse:
    parametros = parametros_del_sistema()
    if calculos is None:
        calculos = calcular_cotizacion(
            lineas,
            descuento=request.descuento,
            descuento_tipo=request.descuento_tipo,
            utilidad=request.utilidad,
            modalidad_utilidad=request.modalidad_utilidad,
            incluir_iva=request.incluir_iva,
        )
    if id_cotizacion is None:
        id_cotizacion = str(uuid.uuid4())
    if fecha is None:
        fecha = datetime.now(UTC).astimezone().isoformat(timespec="seconds")
    if consecutivo is None:
        ano = (request.ano or str(parametros.get("ANO_DEFAULT", 2026)))
        consecutivo = f"COT-{ano}-{id_cotizacion[:6].upper()}"

    return CotizacionResponse(
        id=id_cotizacion,
        consecutivo=consecutivo,
        fecha=fecha,
        cliente=request.cliente,
        empresa=request.empresa,
        ciudad=request.ciudad or parametros.get("CIUDAD_DEFAULT"),
        zona=request.zona or parametros.get("ZONA_DEFAULT"),
        asesor=request.asesor,
        lineas=[LineaCotizacion(**l) for l in lineas],
        subtotal=calculos["subtotal"],
        descuento=calculos["descuento"],
        descuento_porcentaje=calculos["descuento_porcentaje"],
        base_descuento=calculos["base_descuento"],
        utilidad=calculos["utilidad"],
        utilidad_porcentaje=calculos["utilidad_porcentaje"],
        base_imponible=calculos["base_imponible"],
        iva=calculos["iva"],
        iva_porcentaje=calculos["iva_porcentaje"],
        total=calculos["total"],
        estado=estado,
        advertencias=advertencias,
    )


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.post("/", response_model=CotizacionResponse)
async def crear_cotizacion(request: CotizacionRequest):
    parametros = parametros_del_sistema()
    advertencias = []

    if not request.cliente or not request.cliente.strip():
        raise HTTPException(status_code=400, detail="El cliente es obligatorio.")

    lineas = _construir_lineas(request)

    # Validación de descuento contra el límite configurable.
    # Para descuentos tipo VALOR, el porcentaje real se calcula sobre el
    # subtotal (que solo se conoce después de construir las líneas).
    subtotal_lineas = round(
        sum(total_linea(l["precio_unitario"], l["cantidad"]) for l in lineas), 2
    )
    if subtotal_lineas > 0 and request.descuento > 0:
        if request.descuento_tipo == "VALOR":
            porcentaje_descuento = request.descuento / subtotal_lineas
        else:
            porcentaje_descuento = request.descuento / 100.0
        limite = parametros.get("DESCUENTO_MAXIMO", 0.15)
        validacion_descuento = validar_descuento(porcentaje_descuento, limite)
        if not validacion_descuento["permitido"]:
            advertencias.append(validacion_descuento["mensaje"])

    # Advertencias por líneas sin precio.
    sin_precio = [l for l in lineas if l["estado_precio"] == "PRECIO NO ENCONTRADO"]
    for l in sin_precio:
        advertencias.append(
            f"PRECIO NO ENCONTRADO: '{l['producto']}'. "
            "Ingrese un precio manual autorizado antes de finalizar."
        )

    conn = _conectar()
    try:
        ano = request.ano or str(parametros.get("ANO_DEFAULT", 2026))
        consecutivo_num = _siguiente_consecutivo(conn, ano)
        id_cot = str(uuid.uuid4())
        consecutivo = f"COT-{ano}-{consecutivo_num:06d}"
        fecha = datetime.now(UTC).astimezone().isoformat(timespec="seconds")

        calculos = calcular_cotizacion(
            lineas,
            descuento=request.descuento,
            descuento_tipo=request.descuento_tipo,
            utilidad=request.utilidad,
            modalidad_utilidad=request.modalidad_utilidad,
            incluir_iva=request.incluir_iva,
        )

        conn.execute(
            "INSERT INTO cotizaciones (id, consecutivo, fecha, cliente, empresa,"
            "ciudad, zona, asesor, subtotal, descuento, utilidad, base_imponible,"
            "iva, total, estado, datos) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                id_cot, consecutivo, fecha, request.cliente, request.empresa,
                request.ciudad, request.zona, request.asesor,
                calculos["subtotal"], calculos["descuento"], calculos["utilidad"],
                calculos["base_imponible"], calculos["iva"], calculos["total"],
                "BORRADOR", json.dumps(request.model_dump(), ensure_ascii=False),
            ),
        )
        for l in lineas:
            conn.execute(
                "INSERT INTO detalle_cotizacion (id, id_linea, tipo_registro,"
                "producto, referencia, descripcion, cantidad, precio_unitario,"
                "total, tipo_precio, fuente_precio, estado_precio, configuracion)"
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    id_cot, l["id_linea"], l["tipo_registro"], l["producto"],
                    l["referencia"], l["descripcion"], l["cantidad"],
                    l["precio_unitario"], l["total"], l["tipo_precio"],
                    l["fuente_precio"], l["estado_precio"],
                    json.dumps(l["configuracion"], ensure_ascii=False),
                ),
            )
        conn.commit()
    finally:
        conn.close()

    return _generar_respuesta(
        request, lineas, advertencias,
        estado="BORRADOR",
        id_cotizacion=id_cot,
        consecutivo=consecutivo,
        fecha=fecha,
        calculos=calculos,
    )


@router.get("/", response_model=list[dict])
async def listar_cotizaciones():
    conn = _conectar()
    try:
        filas = conn.execute(
            "SELECT id, consecutivo, fecha, cliente, empresa, ciudad, zona,"
            "asesor, subtotal, descuento, utilidad, iva, total, estado "
            "FROM cotizaciones ORDER BY fecha DESC"
        ).fetchall()
        columnas = [
            "id", "consecutivo", "fecha", "cliente", "empresa", "ciudad", "zona",
            "asesor", "subtotal", "descuento", "utilidad", "iva", "total", "estado",
        ]
        return [dict(zip(columnas, f)) for f in filas]
    finally:
        conn.close()


def _recuperar_cotizacion(id_cotizacion: str):
    """Lee cabecera, request original y líneas de una cotización guardada."""
    conn = _conectar()
    try:
        cab = conn.execute(
            "SELECT * FROM cotizaciones WHERE id = ? OR consecutivo = ?",
            (id_cotizacion, id_cotizacion),
        ).fetchone()
        if not cab:
            raise HTTPException(status_code=404, detail="Cotización no encontrada")
        columnas = [d[0] for d in conn.execute("SELECT * FROM cotizaciones LIMIT 0").description]
        cab = dict(zip(columnas, cab))
        request = CotizacionRequest(**json.loads(cab["datos"]))

        filas = conn.execute(
            "SELECT * FROM detalle_cotizacion WHERE id = ? ORDER BY id_linea",
            (cab["id"],),
        ).fetchall()
        cols = [d[0] for d in conn.execute("SELECT * FROM detalle_cotizacion LIMIT 0").description]
        lineas = []
        for f in filas:
            d = dict(zip(cols, f))
            lineas.append({
                "id_linea": d["id_linea"],
                "tipo_registro": d["tipo_registro"],
                "producto": d["producto"],
                "referencia": d["referencia"],
                "descripcion": d["descripcion"],
                "cantidad": d["cantidad"],
                "precio_unitario": d["precio_unitario"],
                "total": d["total"],
                "tipo_precio": d["tipo_precio"],
                "fuente_precio": d["fuente_precio"],
                "estado_precio": d["estado_precio"],
                "configuracion": json.loads(d["configuracion"]),
            })
        return cab, request, lineas
    finally:
        conn.close()


@router.get("/{id_cotizacion}", response_model=CotizacionResponse)
async def detalle_cotizacion(id_cotizacion: str):
    cab, request, lineas = _recuperar_cotizacion(id_cotizacion)
    return _generar_respuesta(
        request, lineas, [],
        estado=cab["estado"],
        id_cotizacion=cab["id"],
        consecutivo=cab["consecutivo"],
        fecha=cab["fecha"],
    )


def _respuesta_completa(id_cotizacion: str):
    """Devuelve el request original y la respuesta completa de una cotización."""
    cab, request, lineas = _recuperar_cotizacion(id_cotizacion)
    respuesta = _generar_respuesta(
        request, lineas, [],
        estado=cab["estado"],
        id_cotizacion=cab["id"],
        consecutivo=cab["consecutivo"],
        fecha=cab["fecha"],
    )
    return request, respuesta


@router.get("/{id_cotizacion}/imprimir", response_class=HTMLResponse)
async def imprimir_cotizacion(id_cotizacion: str):
    """Vista imprimible de la cotización (para exportar a PDF desde el navegador)."""
    request, q = _respuesta_completa(id_cotizacion)
    plantilla = _PLANTILLA_COTIZACION

    filas = ""
    for l in q.lineas:
        desc = f"{l.producto or ''}" + (
            f"<br><small>{html.escape(l.descripcion or '')}</small>" if l.descripcion else ""
        )
        fuente = l.estado_precio or ""
        if l.fuente_precio:
            fuente += f" · {html.escape(l.fuente_precio)}"
        filas += (
            f"<tr><td>{l.id_linea}</td><td>{html.escape(desc)}</td><td class='num'>{l.cantidad}</td>"
            f"<td class='num'>{formatear_moneda(l.precio_unitario)}</td><td class='num'>{formatear_moneda(l.total)}</td><td>{html.escape(fuente)}</td></tr>"
        )

    parametros = parametros_del_sistema()
    contexto = {
        "EMPRESA_NOMBRE": parametros.get("EMPRESA", "INTERDOORS S.A.S"),
        "CONSECUTIVO": q.consecutivo,
        "FECHA": q.fecha.replace("T", " "),
        "CLIENTE": html.escape(q.cliente or ""),
        "EMPRESA": html.escape(request.empresa or "-"),
        "NIT": html.escape(request.nit or "-"),
        "CIUDAD": html.escape(q.ciudad or "-"),
        "ZONA": str(q.zona) if q.zona is not None else "-",
        "ASESOR": html.escape(q.asesor or "-"),
        "FORMA_PAGO": html.escape(request.forma_pago or "-"),
        "OBSERVACIONES": html.escape(request.observaciones or "-"),
        "LINEAS": filas,
        "SUBTOTAL": formatear_moneda(q.subtotal),
        "DESCUENTO": formatear_moneda(q.descuento),
        "UTILIDAD": formatear_moneda(q.utilidad),
        "UTILIDAD_PCT": q.utilidad_porcentaje,
        "BASE_IMPOSIBLE": formatear_moneda(q.base_imponible),
        "IVA": formatear_moneda(q.iva),
        "IVA_PCT": q.iva_porcentaje,
        "TOTAL": formatear_moneda(q.total),
    }
    return plantilla.safe_substitute(contexto)


@router.get("/{id_cotizacion}/excel")
async def excel_cotizacion(id_cotizacion: str):
    """Descarga la cotización como archivo Excel (formato .xlsx)."""
    request, q = _respuesta_completa(id_cotizacion)

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill

    wb = Workbook()
    ws = wb.active
    ws.title = "Cotización"

    parametros = parametros_del_sistema()
    empresa = parametros.get("EMPRESA", "INTERDOORS S.A.S")

    ws["A1"] = empresa
    ws["A1"].font = Font(bold=True, size=16, color="2563EB")
    ws["A2"] = q.consecutivo
    ws["A2"].font = Font(bold=True, size=12)
    ws["A3"] = "Fecha: " + q.fecha.replace("T", " ")
    ws["A4"] = f"Cliente: {q.cliente}  |  Empresa: {request.empresa or '-'}  |  NIT: {request.nit or '-'}"
    ws["A5"] = (
        f"Ciudad: {q.ciudad or '-'}  |  Zona: {q.zona if q.zona is not None else '-'}  |  "
        f"Asesor: {q.asesor or '-'}  |  Pago: {request.forma_pago or '-'}"
    )

    encabezados = ["Item", "Producto", "Descripción", "Cant.", "Unitario", "Total", "Fuente"]
    fila_tabla = 7
    for col, texto in enumerate(encabezados, start=1):
        celda = ws.cell(row=fila_tabla, column=col, value=texto)
        celda.font = Font(bold=True, color="FFFFFF")
        celda.fill = PatternFill("solid", fgColor="2563EB")
        celda.alignment = Alignment(horizontal="center")

    for l in q.lineas:
        fila_tabla += 1
        ws.cell(row=fila_tabla, column=1, value=l.id_linea)
        ws.cell(row=fila_tabla, column=2, value=l.producto)
        ws.cell(row=fila_tabla, column=3, value=l.descripcion)
        ws.cell(row=fila_tabla, column=4, value=l.cantidad)
        ws.cell(row=fila_tabla, column=5, value=l.precio_unitario).number_format = "#,##0"
        ws.cell(row=fila_tabla, column=6, value=l.total).number_format = "#,##0"
        ws.cell(row=fila_tabla, column=7, value=f"{l.estado_precio} · {l.fuente_precio or ''}")

    fila_tabla += 2
    for etiqueta, valor in (
        ("Subtotal", q.subtotal),
        ("Descuento", -q.descuento),
        (f"Utilidad ({q.utilidad_porcentaje}%)", q.utilidad),
        ("Base imponible", q.base_imponible),
        (f"IVA ({q.iva_porcentaje}%)", q.iva),
        ("TOTAL", q.total),
    ):
        ws.cell(row=fila_tabla, column=5, value=etiqueta).font = Font(bold=True)
        celda = ws.cell(row=fila_tabla, column=6, value=valor)
        celda.number_format = "#,##0"
        if etiqueta == "TOTAL":
            celda.font = Font(bold=True)
        fila_tabla += 1

    ws.column_dimensions["A"].width = 8
    ws.column_dimensions["B"].width = 45
    ws.column_dimensions["C"].width = 35
    ws.column_dimensions["D"].width = 8
    ws.column_dimensions["E"].width = 14
    ws.column_dimensions["F"].width = 14
    ws.column_dimensions["G"].width = 35

    buf = BytesIO()
    wb.save(buf)
    buf.seek(0)
    nombre = q.consecutivo.replace("/", "-") + ".xlsx"
    return StreamingResponse(
        buf,
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers={"Content-Disposition": f'attachment; filename="{nombre}"'},
    )


@router.post("/{id_cotizacion}/finalize")
async def finalizar_cotizacion(id_cotizacion: str):
    """Finaliza la cotización; el histórico queda inmutable."""
    conn = _conectar()
    try:
        fila = conn.execute(
            "SELECT id, estado FROM cotizaciones WHERE id = ? OR consecutivo = ?",
            (id_cotizacion, id_cotizacion),
        ).fetchone()
        if not fila:
            raise HTTPException(status_code=404, detail="Cotización no encontrada")
        id_real = fila[0]
        estado_actual = fila[1]

        detalle = conn.execute(
            "SELECT COUNT(*) FROM detalle_cotizacion WHERE id = ? "
            "AND estado_precio = 'PRECIO NO ENCONTRADO'",
            (id_real,),
        ).fetchone()
        if detalle and detalle[0] > 0:
            raise HTTPException(
                status_code=400,
                detail="NO SE PUEDE FINALIZAR LA COTIZACIÓN: existen líneas "
                       "sin precio. Ingrese un precio manual autorizado.",
            )
        if estado_actual == "BORRADOR":
            conn.execute(
                "UPDATE cotizaciones SET estado = 'ENVIADA' WHERE id = ?",
                (id_real,),
            )
            conn.commit()
            return {"ok": True, "id": id_real, "estado": "ENVIADA"}
        return {"ok": True, "id": id_real, "estado": estado_actual}
    finally:
        conn.close()


@router.post("/{id_cotizacion}/estado")
async def cambiar_estado(id_cotizacion: str, estado: dict):
    nuevo_estado = (estado.get("estado") or "").upper()
    if nuevo_estado not in ESTADOS:
        raise HTTPException(status_code=400, detail=f"Estado inválido. Válidos: {ESTADOS}")
    conn = _conectar()
    try:
        fila = conn.execute(
            "SELECT id FROM cotizaciones WHERE id = ? OR consecutivo = ?",
            (id_cotizacion, id_cotizacion),
        ).fetchone()
        if not fila:
            raise HTTPException(status_code=404, detail="Cotización no encontrada")
        conn.execute(
            "UPDATE cotizaciones SET estado = ? WHERE id = ?",
            (nuevo_estado, fila[0]),
        )
        conn.commit()
        return {"ok": True, "id": fila[0], "estado": nuevo_estado}
    finally:
        conn.close()
