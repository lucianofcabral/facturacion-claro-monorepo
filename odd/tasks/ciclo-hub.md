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
- T8 (frontend): métodos de API para los endpoints del hub en `api.py`:
  `get_cierre`, `post_cierre`, `post_asiento`, `list_documentos`,
  `subir_documento`, `descargar_documento`, `exportar_excel`,
  `list_ciclo_cuotas`, `list_ciclo_consumos_resumen`,
  `list_ciclo_consumos_detalle`. (S1, S3-S7) — 118da1f
- T9 (frontend): estado del hub en `state.py` + layout con pestañas en
  `ciclo_detalle_page` + migrar el resumen existente a la pestaña "Resumen".
  (S8) — 118da1f
- T10 (frontend): pestaña "Cierre" (estado + cerrar con confirmación) y
  acción global "Generar asiento PDF" (la factura ya existe). (S1, S3) — 118da1f
- T11 (frontend): pestañas "Archivos" (listar/subir/descargar) y
  "Exportación" (Excel por condición). (S4, S5) — d54d1d1
- T12 (frontend): pestañas "Consumos" (resumen/detalle) y "Equipos y cuotas"
  (cuotas). (S6, S7) — d54d1d1
- T13 (verificación): levantar el frontend y verificar live contra la app.
  (done: read endpoints verificados contra data real, frontend compilando)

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
- L4: Frontend T8-T10 commiteado en 118da1f (api.py +10 métodos, estado de
  cierre, tabs con Resumen/Cierre + placeholders, botón asiento). Fix
  e374176 (404 de ciclo en factura/asiento con id correcto). Faltan T11/T12
  (Archivos, Exportación, Consumos, Equipos y cuotas) y T13 (live).
- L5: Frontend T11-T12 commiteado en d54d1d1 (6 pestañas reales). T13 live:
  backend hub verificado contra data real (ciclo 34: 6 cuotas, 558 líneas de
  consumo resumen, 8154 filas de detalle, exportar/general = xlsx 40 KB).
  Frontend Reflex compilando en localhost:3000.
