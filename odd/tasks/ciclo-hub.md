# Ciclo como hub — ver y acceder a todo lo inherente a un ciclo

La página de detalle de un ciclo (`/ciclos/[ciclo_id]`) pasa a ser un hub:
además del resumen por línea, debe dar acceso a cierres, archivos, consumos,
cuotas de equipos, exportación por condición, y generación de factura y
asiento. El catálogo se accede desde el nav (ya existe).

## Specs
- S1: **Cierre** — ver el estado del cierre vigente del ciclo y poder
  cerrarlo. El cierre persiste el snapshot de las planillas y genera factura +
  asiento.
- S2: **Factura** — generar y descargar la factura (PDF) del ciclo. Endpoint
  ya expuesto: `POST /ciclos/{id}/factura`.
- S3: **Asiento** — generar y descargar el asiento contable (PDF) del ciclo.
- S4: **Archivos** — listar, subir y descargar documentos atados al ciclo.
- S5: **Generación de archivos para las distintas condiciones** — exportar
  Excel de cada planilla del cierre: General, Cobranza, Concejo, Empleados,
  Segurometal, Productores y Otros.
- S6: **Cuotas de equipos** — listar las cuotas de equipos del ciclo.
- S7: **Consumos** — resumen por línea y por concepto del ciclo (tablas vivas,
  no el snapshot).
- S8: **Resúmenes a nivel de línea** — ya expuesto (`GET /ciclos/{id}/resumen`),
  se mantiene.
- S9: **Acceder a entidades de catálogo** — frontend (nav), fuera del alcance
  backend.

## Tasks
- T1 (backend): endpoints de cierre — `GET /ciclos/{id}/cierre` (estado) y
  `POST /ciclos/{id}/cierre` (cerrar). (S1) — 7642142
- T2 (backend): endpoint de asiento — `POST /ciclos/{id}/asiento`. (S3) — 7642142
- T3 (backend): endpoints de documentos — `GET /ciclos/{id}/documentos`,
  `POST /ciclos/{id}/documentos` y `GET /ciclos/{id}/documentos/{document_hash}`
  (descarga). (S4) — 7642142
- T4 (backend): exportación Excel por condición —
  `GET /ciclos/{id}/exportar/{tipo}`. (S5) — 7642142
- T5 (backend): cuotas por ciclo — `GET /ciclos/{id}/cuotas`. (S6) — 7642142
- T6 (backend): consumos por ciclo — `GET /ciclos/{id}/consumos/resumen` y
  `GET /ciclos/{id}/consumos/detalle`. (S7) — 7642142
- T7 (tests): tests de presentación/aplicación de los endpoints nuevos. — 6cec44b
- T8+ (frontend, fase posterior): layout del hub con pestañas + migrar resumen.

## Log
- L1: "Qué propones? Se deben ver y acceder a las cosas que son inherentes a
  un ciclo; cierres, archivos, consumos, resumenes a nivel de linea,
  generacion de archivos para las distintas condiciones, cuotas de equipos. Y
  acceder a entidades de catálogo. Meter todo eso puede ser un desafío,
  además está la generación de la factura y el asiento."
- L2: "El backend pero comitea lo que falta" (decisión: backend primero; antes
  commit de lo pendiente).
- L3: Backend commiteado en 7642142 (todos los endpoints del hub) + fix
  b5859f5 (validar ciclo en cierre y alinear nombre de planilla productores)
  + tests 6cec44b (64 tests: use cases + endpoints). Suite 366 passed. Falta
  el frontend del hub (T8+).
