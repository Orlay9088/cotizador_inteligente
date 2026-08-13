/* ==========================================================================
   Sistema de Cotización Inteligente - Lógica del frontend
   ========================================================================== */

"use strict";

const API = "/api";

// Estado global
let catalogo = { productos: [], parametros: {} };
let parametros = {};
let carrito = [];
let productoInfo = null;
let ultimaConfig = null;
let precioActual = null;
let nivelRelajacion = 0;
let idLinea = 0;
let detallePrecioBase = "";
let cotizacionActualId = null;

// Clasificación de categorías
const CATEGORIAS_SERVICIO = ["INSTALACION", "INSTALACION COCINA"];
const CATEGORIAS_COMPONENTE = [
  "BISAGRA", "PIVOTE", "CERRADURA", "OTROS", "TABLERO", "CANTO", "FONDO",
  "BUMPON", "CANTONERA", "CHAZO", "MANIJA", "MINIFIX", "RIEL", "SISTEMA",
  "SOPORTE", "TARUGO", "TORNILLO", "TUBO",
];

// ---------------------------------------------------------------------------
// Utilidades
// ---------------------------------------------------------------------------

function $(id) { return document.getElementById(id); }

async function fetchJSON(ruta, opciones) {
  const resp = await fetch(API + ruta, opciones);
  if (!resp.ok) {
    let detalle = "Error del servidor";
    try {
      const e = await resp.json();
      detalle = e.detail || detalle;
    } catch (_) { /* noop */ }
    throw new Error(detalle);
  }
  return resp.json();
}

function formatoMoneda(n) {
  if (n === null || n === undefined || isNaN(n)) return "$0";
  return "$" + Number(n).toLocaleString("es-CO", { maximumFractionDigits: 2 });
}

function textoMedidas(cfg) {
  const partes = [];
  if (cfg.ancho) partes.push("ANCHO " + cfg.ancho);
  if (cfg.alto) partes.push("ALTO " + cfg.alto);
  if (cfg.profundidad) partes.push("PROF " + cfg.profundidad);
  return partes.length ? partes.join(" x ") : "";
}

// ---------------------------------------------------------------------------
// Inicialización
// ---------------------------------------------------------------------------

async function init() {
  try {
    const [cat, par] = await Promise.all([
      fetchJSON("/products/catalog"),
      fetchJSON("/parametros"),
    ]);
    catalogo = cat;
    parametros = par;
    const prods = cat.productos || [];

    $("nombre-empresa").textContent = parametros.EMPRESA || "EMPRESA";

    // Categorías
    const selCategoria = $("categoria");
    (cat.categorias || []).forEach((c) => {
      const op = document.createElement("option");
      op.value = c;
      op.textContent = c;
      selCategoria.appendChild(op);
    });

    // Ciudades y zonas
    const ciudades = cat.ciudades || [];
    const zonasPorCiudad = cat.zonas_por_ciudad || {};
    const selCiudad = $("ciudad");
    ciudades.forEach((c) => {
      const op = document.createElement("option");
      op.value = c;
      op.textContent = c.charAt(0) + c.slice(1).toLowerCase();
      selCiudad.appendChild(op);
    });
    if (parametros.CIUDAD_DEFAULT && ciudades.includes(parametros.CIUDAD_DEFAULT)) {
      selCiudad.value = parametros.CIUDAD_DEFAULT;
    }
    selCiudad.addEventListener("change", llenarZonas);
    llenarZonas();

    // Año por defecto
    if (parametros.ANO_DEFAULT) $("ano").value = String(parametros.ANO_DEFAULT);
    $("utilidad").value = (Number(parametros.MARGEN_DEFAULT) * 100).toFixed(1);
    $("etiqueta-iva").textContent = (Number(parametros.IVA) * 100).toFixed(0);

    // Filtros dependientes
    selCategoria.addEventListener("change", cargarProductos);
    $("producto").addEventListener("change", cargarDetalleProducto);
    $("referencia").addEventListener("change", ocultarPrecio);
    $("modelo").addEventListener("change", ocultarPrecio);
    $("material").addEventListener("change", ocultarPrecio);
    $("acabado").addEventListener("change", ocultarPrecio);
    $("categoria").addEventListener("change", ocultarPrecio);
    $("cantidad").addEventListener("change", recalcularPrecioLinea);

    // Detectar cambios en el configurador para invalidar el precio consultado
    const panelConfig = document.querySelector(".panel");
    panelConfig.addEventListener("input", (e) => {
      if (e.target.id && e.target.id.startsWith("dim")) {
        ocultarPrecio();
        nivelRelajacion = 0;
      }
    });
    panelConfig.addEventListener("change", (e) => {
      if (e.target.closest(".panel") && e.target.id && e.target.id !== "cliente" &&
          e.target.id !== "empresa" && e.target.id !== "nit" && e.target.id !== "asesor" &&
          e.target.id !== "forma-pago") {
        ocultarPrecio();
        nivelRelajacion = 0;
      }
    });

    cargarHistorico();
  } catch (e) {
    mostrarAlertaGenerar("No se pudo cargar el sistema: " + e.message, "peligro");
  }
}

function llenarZonas() {
  const ciudad = $("ciudad").value;
  const zonas = (catalogo.zonas_por_ciudad || {})[ciudad] || [];
  const sel = $("zona");
  sel.innerHTML = "";
  zonas.forEach((z) => {
    const op = document.createElement("option");
    op.value = z;
    op.textContent = "Zona " + z;
    sel.appendChild(op);
  });
  if (parametros.ZONA_DEFAULT) sel.value = String(parametros.ZONA_DEFAULT);
}

// ---------------------------------------------------------------------------
// Filtros dependientes
// ---------------------------------------------------------------------------

function cargarProductos() {
  const categoria = $("categoria").value;
  const sel = $("producto");
  sel.innerHTML = "";
  if (!categoria) {
    sel.disabled = true;
    sel.innerHTML = '<option value="">Primero seleccione la categoría</option>';
    limpiarDetalleProducto();
    return;
  }
  const productos = catalogo.productos.filter((p) => p.categoria === categoria);
  productos.sort((a, b) => a.producto.localeCompare(b.producto));
  const op = document.createElement("option");
  op.value = "";
  op.textContent = "Seleccione un producto...";
  sel.appendChild(op);
  productos.forEach((p) => {
    const o = document.createElement("option");
    o.value = p.producto;
    o.textContent = p.producto;
    sel.appendChild(o);
  });
  sel.disabled = false;
  limpiarDetalleProducto();
}

function limpiarDetalleProducto() {
  productoInfo = null;
  ["grupo-referencia", "grupo-modelo", "grupo-material", "grupo-acabado"].forEach(
    (id) => $(id).classList.add("oculto"));
  $("grupo-medidas").innerHTML = "";
}

function cargarDetalleProducto() {
  limpiarDetalleProducto();
  const categoria = $("categoria").value;
  const nombre = $("producto").value;
  if (!nombre) return;

  productoInfo = catalogo.productos.find(
    (p) => p.categoria === categoria && p.producto === nombre);

  if (!productoInfo) return;

  // Referencia
  if (productoInfo.referencias && productoInfo.referencias.length > 1) {
    $("grupo-referencia").classList.remove("oculto");
    llenarSelect($("referencia"), productoInfo.referencias);
  } else if (productoInfo.referencias && productoInfo.referencias.length === 1) {
    $("grupo-referencia").classList.remove("oculto");
    llenarSelect($("referencia"), productoInfo.referencias);
  }

  // Modelo
  if (productoInfo.modelos && productoInfo.modelos.length) {
    $("grupo-modelo").classList.remove("oculto");
    llenarSelect($("modelo"), productoInfo.modelos);
  }

  // Material
  if (productoInfo.materiales && productoInfo.materiales.length) {
    $("grupo-material").classList.remove("oculto");
    llenarSelect($("material"), productoInfo.materiales);
  }

  // Acabado
  if (productoInfo.acabados && productoInfo.acabados.length) {
    $("grupo-acabado").classList.remove("oculto");
    llenarSelect($("acabado"), productoInfo.acabados);
  }

  construirMedidas(productoInfo);
}

function llenarSelect(select, valores) {
  select.innerHTML = "";
  const op = document.createElement("option");
  op.value = "";
  op.textContent = "Seleccione...";
  select.appendChild(op);
  valores.forEach((v) => {
    if (v === 0 || v === "0" || v === "") return;
    const o = document.createElement("option");
    o.value = v;
    o.textContent = v;
    select.appendChild(o);
  });
}

function construirMedidas(p) {
  const cont = $("grupo-medidas");
  cont.innerHTML = "";

  if (p.tiene_rango) {
    // Puertas por rango: ancho (cm) + alto (cm)
    cont.appendChild(crearGrupoSelect(
      "dim-ancho", "Ancho (cm)", p.rangos.map((r) => "HASTA " + r)));
    if (p.altos && p.altos.length) {
      cont.appendChild(crearGrupoSelect("dim-alto", "Alto (cm)", p.altos));
    }
    return;
  }

  const anchos = (p.anchos || []).filter((v) => v > 0);
  const altos = (p.altos || []).filter((v) => v > 0);
  const profs = (p.profundidades || []).filter((v) => v > 0);
  const pocaVariacion = anchos.length <= 30 && altos.length <= 30 && profs.length <= 30;

  if (p.flexible || (!anchos.length && !altos.length && !profs.length) || !pocaVariacion) {
    // Entrada numérica libre
    cont.appendChild(crearGrupoInput("dim-ancho", "Ancho (mm)"));
    cont.appendChild(crearGrupoInput("dim-alto", "Alto (mm)"));
    cont.appendChild(crearGrupoInput("dim-prof", "Prof. (mm)"));
    return;
  }

  if (anchos.length) cont.appendChild(crearGrupoSelect("dim-ancho", "Ancho", anchos));
  if (altos.length) cont.appendChild(crearGrupoSelect("dim-alto", "Alto", altos));
  if (profs.length) cont.appendChild(crearGrupoSelect("dim-prof", "Profundidad", profs));
}

function crearGrupoSelect(id, etiqueta, valores) {
  const div = document.createElement("div");
  div.className = "grupo";
  const label = document.createElement("label");
  label.setAttribute("for", id);
  label.textContent = etiqueta;
  const sel = document.createElement("select");
  sel.id = id;
  const op = document.createElement("option");
  op.value = "";
  op.textContent = "Seleccione...";
  sel.appendChild(op);
  valores.forEach((v) => {
    const o = document.createElement("option");
    o.value = v;
    o.textContent = v;
    sel.appendChild(o);
  });
  div.appendChild(label);
  div.appendChild(sel);
  return div;
}

function crearGrupoInput(id, etiqueta) {
  const div = document.createElement("div");
  div.className = "grupo";
  const label = document.createElement("label");
  label.setAttribute("for", id);
  label.textContent = etiqueta;
  const inp = document.createElement("input");
  inp.type = "number";
  inp.id = id;
  inp.min = "0";
  inp.placeholder = "0";
  div.appendChild(label);
  div.appendChild(inp);
  return div;
}

// ---------------------------------------------------------------------------
// Configuración y consulta de precio
// ---------------------------------------------------------------------------

function armarConfiguracionBase() {
  const categoria = $("categoria").value;
  let tipo = "PRODUCTO";
  if (CATEGORIAS_SERVICIO.includes(categoria)) tipo = "SERVICIO";
  else if (CATEGORIAS_COMPONENTE.includes(categoria)) tipo = "ACCESORIO";

  const cfg = {
    producto: productoInfo ? productoInfo.producto : "",
    categoria: categoria,
    tipo: tipo,
    cantidad: Number($("cantidad").value) || 1,
    ciudad: $("ciudad").value,
    zona: Number($("zona").value),
    ano: $("ano").value,
  };

  const ref = $("referencia").value;
  if (ref) cfg.referencia = ref;

  const modelo = $("modelo").value;
  if (modelo) cfg.modelo = modelo;

  const material = $("material").value;
  if (material) cfg.material = material;

  const acabado = $("acabado").value;
  if (acabado) cfg.acabado = acabado;

  const ancho = $("dim-ancho") ? $("dim-ancho").value : "";
  const alto = $("dim-alto") ? $("dim-alto").value : "";
  const prof = $("dim-prof") ? $("dim-prof").value : "";

  if (productoInfo && productoInfo.tiene_rango && ancho) {
    // "HASTA 80" -> 80
    const n = parseInt(String(ancho).replace(/\D/g, ""), 10);
    if (!isNaN(n)) cfg.ancho = n;
  } else {
    if (ancho !== "") cfg.ancho = Number(ancho);
  }
  if (alto !== "") cfg.alto = Number(alto);
  if (prof !== "") cfg.profundidad = Number(prof);

  if (tipo === "SERVICIO") cfg.concepto = "INSTALACION";

  return cfg;
}

function ocultarPrecio() {
  $("caja-precio").classList.remove("visible");
  $("panel-precio-manual").classList.remove("visible");
  precioActual = null;
}

async function consultarPrecio() {
  if (!productoInfo) {
    mostrarMensajePrecio("Seleccione un producto.", "alerta-peligro");
    return;
  }
  const cfg = armarConfiguracionBase();
  ultimaConfig = cfg;
  try {
    const resultado = await fetchJSON("/products/price", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cfg),
    });
    renderPrecio(resultado);
  } catch (e) {
    mostrarMensajePrecio(e.message, "alerta-peligro");
  }
}

function renderPrecio(resultado) {
  precioActual = resultado;
  const caja = $("caja-precio");
  caja.classList.add("visible");
  $("panel-precio-manual").classList.remove("visible");

  const estadoEl = $("estado-precio");
  estadoEl.textContent = resultado.estado_precio;
  estadoEl.className = "estado-precio estado-" + estadoClase(resultado.estado_precio);

  $("precio-grande").textContent = resultado.precio_unitario != null
    ? formatoMoneda(resultado.precio_unitario)
    : "—";

  const d = resultado.detalles || {};
  const lineaDetalle = [
    "Fuente: " + (resultado.fuente_precio || "N/A"),
    "Tipo: " + (resultado.tipo_precio || "N/A"),
    "Regla: " + (resultado.nivel || "N/A"),
    "ID registro: " + (d.id_registro || "N/A"),
  ];
  if (d.rango) lineaDetalle.push("Rango: " + d.rango);
  if (d.acabado) lineaDetalle.push("Acabado: " + d.acabado);
  detallePrecioBase = lineaDetalle.join(" | ");
  $("detalle-precio").textContent = detallePrecioBase;

  $("mensaje-precio").innerHTML = "";
  $("acciones-precio-no-encontrado").classList.toggle(
    "oculto", resultado.estado_precio !== "PRECIO NO ENCONTRADO");
  if (resultado.estado_precio === "PRECIO NO ENCONTRADO") {
    mostrarMensajePrecio(resultado.mensaje || "No existe una configuración exacta.", "alerta-peligro");
  } else if (resultado.estado_precio === "PRECIO MANUAL") {
    mostrarMensajePrecio("Precio manual autorizado. Se registrará el motivo en la trazabilidad.", "alerta-exito");
  }
  recalcularPrecioLinea();
}

function estadoClase(estado) {
  switch (estado) {
    case "PRECIO ENCONTRADO": return "encontrado";
    case "PRECIO POR RANGO": return "rango";
    case "PRECIO MANUAL": return "manual";
    default: return "no-encontrado";
  }
}

function mostrarMensajePrecio(texto, clase) {
  const el = $("mensaje-precio");
  el.innerHTML = '<div class="alerta ' + clase + '">' + texto + "</div>";
}

function mostrarAlertaGenerar(texto, clase) {
  const el = $("alerta-generar");
  el.className = "alerta alerta-" + clase;
  el.textContent = texto;
  el.classList.remove("oculto");
}

function ocultarAlertaGenerar() {
  $("alerta-generar").classList.add("oculto");
}

async function buscarPrecioSimilar() {
  if (!ultimaConfig) return;
  const pasos = [
    "Sin acabado",
    "Sin medidas",
    "Sin material",
  ];
  if (nivelRelajacion >= pasos.length) {
    mostrarMensajePrecio("No se encontró ningún precio similar. Ingrese un precio manual autorizado.", "alerta-peligro");
    return;
  }
  const cfg = JSON.parse(JSON.stringify(ultimaConfig));
  if (nivelRelajacion >= 0) delete cfg.acabado;
  if (nivelRelajacion >= 1) { delete cfg.ancho; delete cfg.alto; delete cfg.profundidad; }
  if (nivelRelajacion >= 2) delete cfg.material;
  nivelRelajacion += 1;
  try {
    const resultado = await fetchJSON("/products/price", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(cfg),
    });
    if (resultado.estado_precio === "PRECIO NO ENCONTRADO") {
      renderPrecio(resultado);
      return;
    }
    mostrarMensajePrecio("Precio similar encontrado (" + pasos[nivelRelajacion - 1] + "). Verifique la configuración.", "alerta-advertencia");
    renderPrecio(resultado);
  } catch (e) {
    mostrarMensajePrecio(e.message, "alerta-peligro");
  }
}

function mostrarPrecioManual(mostrar) {
  $("panel-precio-manual").classList.toggle("visible", mostrar);
}

function usarPrecioManual() {
  const precio = Number($("precio-manual").value);
  const motivo = $("motivo-precio-manual").value.trim();
  if (!precio || precio <= 0) {
    alert("Ingrese un precio manual válido mayor que cero.");
    return;
  }
  if (!motivo) {
    alert("Es obligatorio registrar el motivo del precio manual (trazabilidad).");
    return;
  }
  const cfg = ultimaConfig ? JSON.parse(JSON.stringify(ultimaConfig)) : armarConfiguracionBase();
  cfg.precio_manual = precio;
  cfg.motivo_precio_manual = motivo;
  ultimaConfig = cfg;
  renderPrecio({
    precio_unitario: precio,
    estado_precio: "PRECIO MANUAL",
    tipo_precio: "MANUAL",
    fuente_precio: "PRECIO MANUAL AUTORIZADO",
    unidad: "UND",
    nivel: "NIVEL 4",
    detalles: { motivo: motivo },
  });
}

function recalcularPrecioLinea() {
  if (!precioActual || !ultimaConfig) return;
  const cantidad = Number($("cantidad").value) || 1;
  const total = (precioActual.precio_unitario || 0) * cantidad;
  $("detalle-precio").textContent = detallePrecioBase +
    " | Total: " + formatoMoneda(total);
}

// ---------------------------------------------------------------------------
// Carrito
// ---------------------------------------------------------------------------

function agregarAlCarrito() {
  if (!precioActual || precioActual.precio_unitario == null) {
    alert("Primero consulte el precio o ingrese un precio manual.");
    return;
  }
  if (!ultimaConfig) ultimaConfig = armarConfiguracionBase();

  idLinea += 1;
  const linea = {
    id: idLinea,
    producto: ultimaConfig.producto,
    categoria: ultimaConfig.categoria,
    tipo: ultimaConfig.tipo,
    referencia: ultimaConfig.referencia || "",
    acabado: ultimaConfig.acabado || "",
    descripcion: textoMedidas(ultimaConfig),
    cantidad: Number($("cantidad").value) || 1,
    precio_unitario: precioActual.precio_unitario,
    total: precioActual.precio_unitario * (Number($("cantidad").value) || 1),
    estado_precio: precioActual.estado_precio,
    fuente_precio: precioActual.fuente_precio,
    tipo_precio: precioActual.tipo_precio,
    nivel: precioActual.nivel,
    unidad: precioActual.unidad,
    config: JSON.parse(JSON.stringify(ultimaConfig)),
  };
  carrito.push(linea);
  renderCarrito();
  recalcularResumen();
  ocultarPrecio();
}

function renderCarrito() {
  const cuerpo = $("cuerpo-carrito");
  cuerpo.innerHTML = "";
  $("carrito-vacio").style.display = carrito.length ? "none" : "block";

  carrito.forEach((l, idx) => {
    const fila = document.createElement("tr");

    const tdProducto = document.createElement("td");
    const nombre = document.createElement("div");
    nombre.textContent = l.producto;
    nombre.style.fontWeight = "600";
    tdProducto.appendChild(nombre);
    const detalle = document.createElement("div");
    detalle.className = "mini-detalle";
    detalle.textContent = [l.descripcion, l.referencia, l.acabado || ""]
      .filter(Boolean).join(" | ");
    tdProducto.appendChild(detalle);

    const tdCant = document.createElement("td");
    tdCant.className = "num";
    const inpCant = document.createElement("input");
    inpCant.type = "number";
    inpCant.min = "1";
    inpCant.value = l.cantidad;
    inpCant.className = "cantidad-input";
    inpCant.addEventListener("change", () => {
      l.cantidad = Number(inpCant.value) || 1;
      l.total = l.precio_unitario * l.cantidad;
      renderCarrito();
      recalcularResumen();
    });
    tdCant.appendChild(inpCant);

    const tdUnit = document.createElement("td");
    tdUnit.className = "num";
    tdUnit.textContent = formatoMoneda(l.precio_unitario);

    const tdTotal = document.createElement("td");
    tdTotal.className = "num";
    tdTotal.textContent = formatoMoneda(l.total);

    const tdEstado = document.createElement("td");
    const sp = document.createElement("span");
    sp.className = "estado-precio estado-" + estadoClase(l.estado_precio);
    sp.textContent = l.estado_precio;
    tdEstado.appendChild(sp);

    const tdAcc = document.createElement("td");
    tdAcc.className = "acciones-celda";
    const btnDup = document.createElement("button");
    btnDup.className = "btn btn-suave btn-chico";
    btnDup.textContent = "⧉";
    btnDup.title = "Duplicar";
    btnDup.addEventListener("click", () => {
      const copia = JSON.parse(JSON.stringify(l));
      idLinea += 1;
      copia.id = idLinea;
      carrito.splice(idx + 1, 0, copia);
      renderCarrito();
      recalcularResumen();
    });
    const btnDel = document.createElement("button");
    btnDel.className = "btn btn-peligro btn-chico";
    btnDel.textContent = "✕";
    btnDel.title = "Eliminar";
    btnDel.addEventListener("click", () => {
      carrito.splice(idx, 1);
      renderCarrito();
      recalcularResumen();
    });
    tdAcc.appendChild(btnDup);
    tdAcc.appendChild(document.createTextNode(" "));
    tdAcc.appendChild(btnDel);

    fila.appendChild(tdProducto);
    fila.appendChild(tdCant);
    fila.appendChild(tdUnit);
    fila.appendChild(tdTotal);
    fila.appendChild(tdEstado);
    fila.appendChild(tdAcc);
    cuerpo.appendChild(fila);
  });
}

function limpiarCarrito() {
  if (carrito.length && !confirm("¿Desea limpiar todo el carrito?")) return;
  carrito = [];
  renderCarrito();
  recalcularResumen();
  $("preview-cotizacion").classList.add("oculto");
}

// ---------------------------------------------------------------------------
// Resumen financiero en tiempo real
// ---------------------------------------------------------------------------

function recalcularResumen() {
  const subtotal = carrito.reduce((s, l) => s + l.total, 0);

  const tipoDesc = $("tipo-descuento").value;
  const valorDesc = Number($("descuento").value) || 0;
  let descuento, descPct;
  if (tipoDesc === "VALOR") {
    descuento = Math.min(valorDesc, subtotal);
    descPct = subtotal ? (descuento / subtotal) * 100 : 0;
  } else {
    descPct = valorDesc;
    descuento = subtotal * (valorDesc / 100);
  }
  const baseDescuento = subtotal - descuento;

  const utilPct = Number($("utilidad").value) || 0;
  const modal = $("modalidad-utilidad").value;
  const utilidad = modal === "MARKUP"
    ? baseDescuento * (utilPct / 100)
    : (utilPct < 100 ? baseDescuento * (utilPct / 100) / (1 - utilPct / 100) : 0);
  const baseImponible = baseDescuento + utilidad;

  const ivaPct = Number(parametros.IVA) * 100;
  const iva = baseImponible * (ivaPct / 100);
  const total = baseImponible + iva;

  $("resumen-subtotal").textContent = formatoMoneda(subtotal);
  $("resumen-utilidad-valor").textContent = formatoMoneda(utilidad);
  $("resumen-base").textContent = formatoMoneda(baseImponible);
  $("resumen-iva").textContent = formatoMoneda(iva);
  $("resumen-total").textContent = formatoMoneda(total);

  // Alerta de descuento excesivo
  const maxDesc = Number(parametros.DESCUENTO_MAXIMO) * 100;
  const fila = $("fila-alerta-descuento");
  if (descPct > maxDesc && descPct > 0) {
    fila.innerHTML = '<div class="alerta alerta-advertencia ancho-completo">' +
      "DESCUENTO SUPERIOR AL PERMITIDO (" + maxDesc.toFixed(1) + "%). Requiere autorización.</div>";
  } else {
    fila.innerHTML = "";
  }
}

// ---------------------------------------------------------------------------
// Generación de la cotización
// ---------------------------------------------------------------------------

async function generarCotizacion() {
  ocultarAlertaGenerar();

  const cliente = $("cliente").value.trim();
  if (!cliente) {
    mostrarAlertaGenerar("Falta el cliente. Complete el dato del cliente para generar la cotización.", "peligro");
    return;
  }
  if (!carrito.length) {
    mostrarAlertaGenerar("El carrito está vacío. Agregue al menos un producto.", "peligro");
    return;
  }
  const sinPrecio = carrito.filter((l) => l.estado_precio === "PRECIO NO ENCONTRADO");
  if (sinPrecio.length) {
    mostrarAlertaGenerar(
      "Hay líneas sin precio (PRECIO NO ENCONTRADO). Ingrese un precio manual antes de generar.", "peligro");
    return;
  }

  const productos = [];
  const servicios = [];
  carrito.forEach((l) => {
    const cfg = JSON.parse(JSON.stringify(l.config));
    cfg.cantidad = l.cantidad;
    if (cfg.precio_manual) {
      cfg.precio_manual = l.precio_unitario;
      cfg.motivo_precio_manual = cfg.motivo_precio_manual || "Precio manual autorizado";
    }
    if (l.tipo === "SERVICIO") servicios.push(cfg);
    else productos.push(cfg);
  });

  const body = {
    cliente: cliente,
    empresa: $("empresa").value,
    nit: $("nit").value,
    asesor: $("asesor").value,
    ciudad: $("ciudad").value,
    zona: Number($("zona").value),
    ano: $("ano").value,
    forma_pago: $("forma-pago").value,
    descuento: Number($("descuento").value) || 0,
    descuento_tipo: $("tipo-descuento").value,
    modalidad_utilidad: $("modalidad-utilidad").value,
    utilidad: Number($("utilidad").value) || 0,
    incluir_iva: true,
    productos: productos,
    servicios: servicios,
  };

  try {
    const resp = await fetchJSON("/quotes/", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    mostrarPreview(resp);
    if (resp.advertencias && resp.advertencias.length) {
      mostrarAlertaGenerar(resp.advertencias.join(" · "), "advertencia");
    }
    cargarHistorico();
  } catch (e) {
    mostrarAlertaGenerar(e.message, "peligro");
  }
}

function mostrarPreview(q) {
  const preview = $("preview-cotizacion");
  preview.classList.remove("oculto");
  cotizacionActualId = q.id;
  $("preview-consecutivo").textContent = "COTIZACIÓN " + q.consecutivo;
  $("preview-fecha").textContent = q.fecha.replace("T", " ");

  let html = "";
  html += "<strong>Cliente:</strong> " + q.cliente + (q.empresa ? " (" + q.empresa + ")" : "") + "<br>";
  html += "<strong>Ciudad:</strong> " + (q.ciudad || "-") + " | <strong>Zona:</strong> " + (q.zona || "-");
  if (q.asesor) html += " | <strong>Asesor:</strong> " + q.asesor;
  html += "<br><strong>Estado:</strong> " + q.estado;
  html += "<hr>";

  html += "<table class='tabla'><thead><tr><th>Producto</th><th class='num'>Cant.</th>" +
    "<th class='num'>Unitario</th><th class='num'>Total</th><th>Fuente</th></tr></thead><tbody>";
  q.lineas.forEach((l) => {
    html += "<tr><td>" + l.producto +
      "<div class='mini-detalle'>" + (l.descripcion || "") + "</div></td>" +
      "<td class='num'>" + l.cantidad + "</td>" +
      "<td class='num'>" + formatoMoneda(l.precio_unitario) + "</td>" +
      "<td class='num'>" + formatoMoneda(l.total) + "</td>" +
      "<td><span class='mini-detalle'>" + l.estado_precio + "<br>" + (l.fuente_precio || "") + "</span></td></tr>";
  });
  html += "</tbody></table><hr>";

  html += "<div class='fila-resumen'><span class='etiqueta'>Subtotal</span><span>" + formatoMoneda(q.subtotal) + "</span></div>";
  html += "<div class='fila-resumen'><span class='etiqueta'>Descuento</span><span>-" + formatoMoneda(q.descuento) + "</span></div>";
  html += "<div class='fila-resumen'><span class='etiqueta'>Utilidad (" + q.utilidad_porcentaje + "%)</span><span>" + formatoMoneda(q.utilidad) + "</span></div>";
  html += "<div class='fila-resumen'><span class='etiqueta'>Base imponible</span><span>" + formatoMoneda(q.base_imponible) + "</span></div>";
  html += "<div class='fila-resumen'><span class='etiqueta'>IVA (" + q.iva_porcentaje + "%)</span><span>" + formatoMoneda(q.iva) + "</span></div>";

  $("preview-contenido").innerHTML = html;
  $("preview-total-valor").textContent = formatoMoneda(q.total);

  preview.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

// ---------------------------------------------------------------------------
// Pestañas e histórico
// ---------------------------------------------------------------------------

function mostrarPestana(nombre) {
  const cotizar = $("pestana-cotizar");
  const historico = $("pestana-historico");
  const bCotizar = $("tab-boton-cotizar");
  const bHistorico = $("tab-boton-historico");
  if (nombre === "cotizar") {
    cotizar.classList.remove("oculto");
    historico.classList.add("oculto");
    bCotizar.classList.add("activa");
    bHistorico.classList.remove("activa");
  } else {
    cotizar.classList.add("oculto");
    historico.classList.remove("oculto");
    bCotizar.classList.remove("activa");
    bHistorico.classList.add("activa");
    cargarHistorico();
  }
}

async function cargarHistorico() {
  const cont = $("lista-historico");
  cont.innerHTML = "<div class='texto-suave'>Cargando histórico...</div>";
  try {
    const lista = await fetchJSON("/quotes/");
    if (!lista.length) {
      cont.innerHTML = "<div class='texto-suave'>Aún no hay cotizaciones guardadas.</div>";
      return;
    }
    cont.innerHTML = "";
    lista.forEach((c) => {
      const tarjeta = document.createElement("div");
      tarjeta.className = "tarjeta-cotizacion";
      tarjeta.innerHTML =
        "<div class='cab'><strong>" + c.consecutivo + "</strong>" +
        "<span class='etiqueta-estado estado-" + c.estado + "'>" + c.estado + "</span></div>" +
        "<div>" + c.cliente + " &middot; " + (c.ciudad || "-") + " (zona " + (c.zona || "-") + ")</div>" +
        "<div class='mini-detalle'>" + c.fecha.replace("T", " ") + "</div>" +
        "<div style='margin-top:6px'><strong>" + formatoMoneda(c.total) + "</strong></div>";
      tarjeta.addEventListener("click", () => verDetalle(c.id));
      cont.appendChild(tarjeta);
    });
  } catch (e) {
    cont.innerHTML = "<div class='alerta alerta-peligro'>" + e.message + "</div>";
  }
}

async function verDetalle(id) {
  const cont = $("detalle-historico-contenido");
  const panel = $("detalle-historico");
  panel.classList.remove("oculto");
  cotizacionActualId = id;
  cont.innerHTML = "<div class='texto-suave'>Cargando detalle...</div>";
  try {
    const q = await fetchJSON("/quotes/" + id);
    let html = "<strong>" + q.consecutivo + "</strong> &middot; " + q.estado +
      "<br><strong>Cliente:</strong> " + q.cliente +
      (q.empresa ? " (" + q.empresa + ")" : "") +
      " | <strong>Ciudad:</strong> " + (q.ciudad || "-") +
      " | <strong>Zona:</strong> " + (q.zona || "-") +
      (q.asesor ? " | <strong>Asesor:</strong> " + q.asesor : "") +
      "<br><strong>Fecha:</strong> " + q.fecha.replace("T", " ") +
      "<hr>";
    html += "<table class='tabla'><thead><tr><th>Producto</th>" +
      "<th class='num'>Cant.</th><th class='num'>Unitario</th>" +
      "<th class='num'>Total</th><th>Fuente</th></tr></thead><tbody>";
    q.lineas.forEach((l) => {
      html += "<tr><td>" + l.producto +
        "<div class='mini-detalle'>" + (l.descripcion || "") + "</div></td>" +
        "<td class='num'>" + l.cantidad + "</td>" +
        "<td class='num'>" + formatoMoneda(l.precio_unitario) + "</td>" +
        "<td class='num'>" + formatoMoneda(l.total) + "</td>" +
        "<td><span class='estado-precio estado-" + estadoClase(l.estado_precio) + "'>" +
        l.estado_precio + "</span><div class='mini-detalle'>" +
        (l.fuente_precio || "") + "</div></td></tr>";
    });
    html += "</tbody></table><hr>";
    html += "<div class='fila-resumen'><span class='etiqueta'>Subtotal</span><span>" +
      formatoMoneda(q.subtotal) + "</span></div>";
    html += "<div class='fila-resumen'><span class='etiqueta'>Descuento</span><span>-" +
      formatoMoneda(q.descuento) + "</span></div>";
    html += "<div class='fila-resumen'><span class='etiqueta'>Utilidad (" +
      q.utilidad_porcentaje + "%)</span><span>" + formatoMoneda(q.utilidad) + "</span></div>";
    html += "<div class='fila-resumen'><span class='etiqueta'>Base imponible</span><span>" +
      formatoMoneda(q.base_imponible) + "</span></div>";
    html += "<div class='fila-resumen'><span class='etiqueta'>IVA (" +
      q.iva_porcentaje + "%)</span><span>" + formatoMoneda(q.iva) + "</span></div>";
    html += "<div class='fila-resumen total'><span>TOTAL</span><span>" +
      formatoMoneda(q.total) + "</span></div>";
    cont.innerHTML = html;
    panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } catch (e) {
    cont.innerHTML = "<div class='alerta alerta-peligro'>" + e.message + "</div>";
  }
}

// ---------------------------------------------------------------------------
// Exportación (PDF imprimible y Excel)
// ---------------------------------------------------------------------------

function descargarPdf() {
  if (!cotizacionActualId) {
    alert("Primero genere o seleccione una cotización.");
    return;
  }
  window.open(API + "/quotes/" + cotizacionActualId + "/imprimir", "_blank");
}

function descargarExcel() {
  if (!cotizacionActualId) {
    alert("Primero genere o seleccione una cotización.");
    return;
  }
  window.location.href = API + "/quotes/" + cotizacionActualId + "/excel";
}

// ---------------------------------------------------------------------------

window.addEventListener("DOMContentLoaded", init);
