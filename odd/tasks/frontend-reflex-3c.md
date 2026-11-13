# Frontend Reflex — Fase 3c (ciclos, factura y resumen por línea)

Pantallas de solo lectura de la operación: listado de ciclos con totales,
descarga de la factura PDF y resumen por línea de un cierre. Consumen los
endpoints de lectura ya expuestos por la API.

## Specs

- **S1** — "dale" (3c) — pantallas de ciclos + factura + resumen por línea
  (solo lectura).
- **S2** — Ciclos: listado paginado con métricas (`CicloCard`).
- **S3** — Resumen por línea: tabla genérica (`columnas` + `filas`) con
  selector de cobranzas del snapshot.
- **S4** — Factura: descarga del PDF (`POST /ciclos/{id}/factura` → adjunto).

## Tasks

- **T1** — Ciclos: listado paginado con totales (S1, S2) — 3c-1 ✅
- **T2** — Resumen por línea con selector de cobranzas (S1, S3) — 3c-2 ✅
- **T3** — Factura: descarga del PDF (S1, S4) — 3c-3 ✅
- **T4** — Cierre: verificación integral + commits (S1–S4) ✅

## Log

- **L1** — Usuario: "dale" (arrancar 3c tras completar 3b).
- **L2** — Decisión: 3c son 3 pantallas de solo lectura (ciclos, resumen,
  factura); sin escritura.
- **L3** — 3c-1 verificado: 16 checks ad-hoc OK y `reflex export` EXIT=0;
  live `GET /ciclos` → 4 ciclos con decimales string formateados (es-AR).
  Los helpers `_formatear_monto`/`_formatear_fecha` quedan en state.py (mover a
  utils si 3c-2/3c-3 los reusan).
- **L4** — Core fix (commit 9562135): `CicloCard`/`CicloConCierre` ahora
  exponen `id` (necesario para resumen/factura). 247 tests backend OK.
- **L5** — 3c-2 verificado: 19 checks ad-hoc OK y `reflex export` EXIT=0;
  live `GET /ciclos/4/resumen?cod_cobranzas=COB_01,COB_02` → `{columnas: 7,
  filas: 4}`. Tabla genérica aplanada a `resumen_celdas` (rx.foreach no indexa
  dicts sin tipar).
- **L6** — 3c-3 verificado: 10 checks ad-hoc OK y `reflex export` EXIT=0;
  live `POST /ciclos/4/factura` → 200 PDF (2892 bytes, `%PDF-1.4`). Descarga
  vía `rx.download(data=bytes)` (base64 data URI, sin archivo en disco).
- **L7** — Cierre 3c: ciclos + resumen + factura completos. Backend
  `tests/presentation` 41 passed (intacto). Fase 3c cerrada.
- **L8** — Extensión: página de detalle por ciclo (`/ciclos/[ciclo_id]`) con
  encabezado + PDF + resumen por línea; cards clickeables. Path param leído de
  `rx_router_page.params` (no `router.page`, deprecado). Reusa los componentes
  de resumen parametrizados por State.
