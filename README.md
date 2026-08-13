# Sistema de Cotización Inteligente

Sistema web para cotizar puertas, muebles y accesorios de madera a partir de una
**tabla maestra de precios** (`BD_COTIZADOR`). El sistema **nunca inventa un
precio**: cada cotización se calcula consultando esa tabla maestra mediante
reglas de coincidencia por niveles, y cuando no hay coincidencia lo declara de
forma explícita para que el asesor decida (precio manual).

## Características

- **Motor de precios por niveles (NIVEL 1 → 4):** referencia exacta,
  producto + medidas + acabado, producto + acabado, producto + rango de medida.
- **Coincidencia parcial tolerante:** prueba las 4 combinaciones de categoría/
  producto y emite estado *PRECIO POR RANGO* cuando solo hay un rango mayor.
- **Servicios con reglas especiales:** instalación por ciudad/zona/año, unitarios
  de obra, puertas por rango de ancho.
- **Precio manual con motivo obligatorio** para productos sin precio encontrado.
- **Cadena financiera configurable:** subtotal − descuento = base; utilidad por
  MARGEN o MARKUP; IVA (19 %). Todo configurable desde la tabla `parametros`.
- **Histórico de cotizaciones** con números consecutivos (`COT-2026-000001`),
  asignados de forma **atómica y por año** (sin duplicados aunque haya concurrencia).
- **Exportación PDF y Excel** de cualquier cotización del histórico.
- **Interfaz web** con filtros dependientes y resumen en tiempo real.

## Estructura del proyecto

```
cotizador_inteligente/
├── backend/
│   ├── app/
│   │   ├── config.py          # Rutas y parámetros (desde la BD)
│   │   ├── database.py        # Conexión SQLite y helpers
│   │   ├── models.py          # Modelos Pydantic (ProductoConfig, Cotizacion…)
│   │   ├── schema.py          # Esquema único de la tabla maestra e índices
│   │   ├── engine.py          # Motor de precios (niveles 1-4)
│   │   ├── rules.py           # Reglas de coincidencia y servicios
│   │   ├── calculations.py    # Cálculos financieros (MARGEN/MARKUP/IVA)
│   │   ├── main.py            # API FastAPI + frontend estático
│   │   ├── run.py             # Entrada del servidor (puerto 8080 por defecto)
│   │   └── routes/
│   │       ├── products.py    # Catálogo, filtros, consulta de precio
│   │       └── quotes.py      # Crear, consultar, finalizar, PDF y Excel
│   └── requirements.txt
├── data/
│   ├── import_excel.py        # Importa el Excel maestro → SQLite + catálogo
│   ├── cotizador.db           # Base de datos SQLite (generada)
│   └── catalog.json           # Catálogo de filtros dependientes (generado)
├── frontend/
│   ├── index.html             # Página principal
│   ├── plantilla_cotizacion.html  # Plantilla imprimible (PDF)
│   ├── css/style.css          # Estilos
│   ├── js/script.js           # Lógica del cotizador
│   └── favicon.svg
├── tests/                     # Suite pytest (40 casos, no requiere servidor)
├── docs/                      # Documentación (arquitectura, datos, guía)
├── scripts/
│   ├── test_api.py            # Pruebas de la API (requiere servidor)
│   ├── test_frontend.py       # Prueba end-to-end del frontend (Playwright)
│   └── verify_data.py         # Verificación de la base importada
├── pyproject.toml             # Configuración de pytest y ruff
├── requirements.txt
├── requirements-dev.txt       # pytest, ruff, httpx
├── iniciar.bat                # Inicia el servidor en Windows
└── README.md
```

## Requisitos

- Python 3.10+
- Dependencias: `pip install -r requirements.txt`
  (`fastapi`, `uvicorn`, `pydantic`, `pandas`, `openpyxl`)
- Opcional, para la prueba end-to-end del frontend:
  `pip install playwright` (usa Edge/Chrome del sistema)

## Puesta en marcha

```bash
# 1. Instalar dependencias
pip install -r requirements.txt

# 2. (Opcional) Regenerar la base y el catálogo desde el Excel maestro
python data/import_excel.py "ruta/al/Cotizador_Base_Datos_PRINCIPAL_CORREGIDO.xlsx"

# 3. Iniciar el servidor
cd backend
python run.py            # usa el puerto 8080 (o defina PORT para cambiarlo)
```

O simplemente haga doble clic en `iniciar.bat`.

Abrir el navegador en: **http://127.0.0.1:8080**

- Documentación de la API (Swagger): http://127.0.0.1:8080/docs
- Estado del sistema: http://127.0.0.1:8080/api/health

## Uso rápido

1. Seleccione **categoría → producto → referencia/medidas/acabado**.
2. Haga clic en **Consultar precio** para ver el precio de venta y la fuente.
3. **Agregar al carrito** las líneas necesarias.
4. Complete **cliente, ciudad, zona y año**, aplique descuento si aplica.
5. **Generar cotización** → se muestra el documento y queda guardada en el
   histórico para consultarla o finalizarla.
6. **Ver PDF** abre una vista imprimible (guardar como PDF desde el navegador);
   **Descargar Excel** genera un archivo `.xlsx` con la cotización.

## API de exportación

- `GET /api/quotes/{id}/imprimir` → documento imprimible (HTML, para PDF).
- `GET /api/quotes/{id}/excel` → archivo `.xlsx`.

## Pruebas

```bash
# Suite completa (40 casos, no requiere servidor)
python -m pytest

# Estilo y calidad de código
python -m ruff check .

# API (requiere el servidor corriendo en el puerto 8080)
python scripts/test_api.py

# Frontend end-to-end (requiere servidor y Playwright)
python scripts/test_frontend.py
```

## Documentación detallada

- [Arquitectura](docs/ARQUITECTURA.md)
- [Estructura de datos](docs/ESTRUCTURA_DATOS.md)
- [Guía de usuario](docs/GUIA_USUARIO.md)
