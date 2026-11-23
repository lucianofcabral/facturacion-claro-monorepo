# Pestaña de cierres del ciclo (historial con tarjetas)

Reemplaza la pestaña "Cierre" actual por una pestaña "Cierres" que muestra el
historial de cierres del ciclo como tarjetas, destacando el oficial (vigente),
con vista de datos del cierre y descarga de sus documentos.

## Specs

- **S1** — "quiero una pestaña de cierres, con tarjetas de los cierres, el
  oficial se debe destacar de los demás": la pestaña "Cierre" actual se
  reemplaza por "Cierres", que lista todos los cierres del ciclo como tarjetas
  (historial). El cierre vigente (`vigente=True`) se destaca visualmente como
  "Oficial"; los demás quedan en segundo plano.
- **S2** — "Vista de datos del cierre": al ver un cierre se muestra metadata +
  planillas y totales (decisión del usuario). Metadata: fecha de cierre y
  estado (oficial / histórico). Planillas: cada una de las planillas del
  snapshot de ese cierre con su nombre/descripción y los totales por columna
  numérica. No se muestra la tabla completa de filas.
- **S3** — "descarga de documentos del cierre": desde la tarjeta del cierre se
  pueden descargar los PDF de factura y asiento de ese cierre, y el Excel de
  cada planilla de ese cierre (decisión del usuario: PDFs + Excel planillas).
  El Excel debe salir del snapshot del cierre (data congelada al cerrar), no
  de la consulta viva.
- **S4** — Las acciones de cerrar/reabrir el ciclo se mantienen, integradas en
  la pestaña "Cierres" (decisión del usuario: unificar).

## Contrato backend ↔ frontend

- `GET /ciclos/{id}/cierres` → lista de cierres del ciclo ordenados del más
  reciente al más viejo. Cada item: `id`, `fecha_cierre`, `vigente`,
  `cant_planillas`, `cant_documentos`.
- `GET /ciclos/{id}/cierres/{cierre_id}` → detalle de un cierre:
  `{ id, fecha_cierre, vigente, planillas: [{nombre, descripcion, totales:
  {columna: total}}], documentos: [{document_hash, nombre, tipo, tamanio,
  mime}] }`. `totales` solo para columnas numéricas del snapshot (sumar las
  filas; ignorar texto). `documentos` son los atados a ese `cierre_id`
  (factura y asiento PDF).
- `GET /ciclos/{id}/cierres/{cierre_id}/exportar/{tipo}` → Excel de una
  planilla del snapshot (misma media type que `exportar/{tipo}` existente).
  `tipo` coincide con el `nombre` de la planilla del snapshot (general,
  cobranza, concejo, empleados, segurometal, productores_y_otros).
- La descarga de documentos reutiliza `GET /ciclos/{id}/documentos/{hash}` ya
  existente.

## Tareas

- **T1** (backend) — repo `get_cierres_x_ciclo(ciclo_id)` + use case de
  listado y detalle + endpoints `GET /cierres`, `GET /cierres/{cierre_id}` y
  `GET /cierres/{cierre_id}/exportar/{tipo}` (Excel desde snapshot) + schemas
  + tests. Route: backend.
- **T2** (frontend) — `api` + estado + pestaña "Cierres" con tarjetas (oficial
  destacado), vista de datos y descargas. Reemplaza la pestaña "Cierre".
  Route: frontend.
- **T3** — Verificación integral: pytest + ruff backend/frontend +
  `reflex export` + smoke headless de la pestaña. Route: verificación.

## Log

- **L1** — "Esto me lleva a que quiero una pestaña de cierres, con tarjetas de
  los cierres, el oficial se debe destacar de los demás pestaña de cierres
  - Vista de datos del cierre
  - descarga de documentos del cierre"
- **L2** — Decisiones de alcance: (1) vista = metadata + planillas y totales;
  (2) descargas = PDFs + Excel planillas; (3) unificar "Cierre" en "Cierres".
- **L3** — Verificación (T3, padre): pytest 521 passed (1 skipped), ruff backend
  All checks passed, ruff frontend 37 RUF012 preexistentes, reflex export
  EXIT 0. Endpoint probado contra API viva (ciclo 18): `GET /cierres` lista,
  `GET /cierres/1` devuelve planillas con `planilla_id` + totales,
  `GET /cierres/1/exportar/1` → 200 + `Planilla_General_-_Linea_202506.xlsx`,
  planilla ausente → 404. Corregido bug del export (antes 422 para todos los
  tipos porque matcheaba por nombre corto; ahora por `planilla_id`).
