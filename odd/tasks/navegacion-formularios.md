# Navegación entre formularios (form→form)

Mecanismo genérico para navegar de un formulario a otro con contexto, con piloto Cobranza→Línea. Frontend Reflex, sin cambios de backend.

## Specs

- S1: "desde un formulario se pueda acceder a otros"
- S2: "desde el de Cobranzas, que desde la tabla de lineas se pueda acceder a cada linea"
- S3: "se podrñia reutilizar la tabla de lineas de su page pero filtrada, no?"
- S4: "Ojo que voy a implementar esto para otras entidades." (mecanismo genérico, no hard-codeado al piloto)
- S5: "Comitea si falta y prueba" (base limpia y verificada antes de arrancar)

- S6: "Ok ahora implementalo para el formulario de cobranzas pero para equipos" (desde la vista Equipos del detalle de Cobranzas, acceder a cada equipo)
- S7: el vínculo form→form debe abrir el formulario de edición del equipo en su página (análogo al piloto Línea)

- S8: "ensacha un poco los formularios para que entre bien las acciones, si comviene mostrar elipsis en los campos de texto alrgos está bien pero creo que es mejor ensanchar un poco los formularios"

- S9: "Bien, en edicion solo mostrar datos de la línea como el nro, peopietario, cod cobranza + noombre de la cobranza de la linea y condición. En nuevo equipo el combo para elegir la linea debe ser similar al de cobranza que se va filtrando mientras se tipea y que se vea nro, propietario y cod cobranza. Cómo lp ves?"

## Tasks

- T1 (S4): Convención genérica de apertura: helper de query param (`?<clave>=<valor>`) reutilizable por entidad; verificar soporte de query params en Reflex 0.11 (fallback: path param). Commit: a pedido del usuario.
- T2 (S3): Extraer `tabla_lineas` parametrizada en `components/tablas.py` (variantes página/detalle, handlers de acción por fila), patrón `tabla_equipos`.
- T3 (S3): Reemplazar la tabla de la página de Líneas por el componente compartido, sin cambio de comportamiento.
- T4 (S1,S2): Acción por fila en el detalle de Cobranza que navega a `/catalogos/lineas?nro_linea=X`.
- T5 (S1,S2): `LineasState` abre la línea desde el param: resetea filtros, filtra la tabla y abre el diálogo de edición; borde "línea no encontrada".
- T6 (S5): Verificación: frontend compila + smoke headless (Cobranza → click → línea abierta y filtrada); suite backend intacta.
- T7: Cerrar doc ODD y reportar. Commit: a pedido del usuario.
- T8 (S6): Identificar el equipo en el detalle de cobranza (verificar si el DTO `EquipoDetalle` trae id/nro_serie; si no, exponerlo backend de forma aditiva + tests).
- T9 (S6): Acción "Abrir" por fila en la tabla de equipos del detalle de Cobranza (parametrizar `tabla_equipos` con `href_abrir`, como `tabla_lineas`) → navega a `/equipos?<clave>=<valor>`.
- T10 (S6,S7): `EquiposState` abre el equipo desde el param en `on_load`: resetea filtros, filtra y abre el diálogo de edición; borde "no encontrado".
- T11 (S5): Verificación: `reflex export` EXIT=0 + smoke headless del flujo completo + tests backend si T8 tocó backend + ruff.
- T12: Cierre del slice (log/doc). Commit: a pedido del usuario.

- T13 (S8): Ensanchar los diálogos con tablas de detalle (edición de cobranza/línea/equipo) para que las columnas de acción entren cómodas; elipsis en celdas de texto largo si conviene. Commit: a pedido del usuario.

- T14 (S9): Componente reutilizable `buscador_select` (selección única con popover + input que filtra mientras se tipea) en components/filtros.py.
- T15 (S9): Alta de equipo: reemplazar el combo de línea por `buscador_select` con opciones "nro · propietario · cod cobranza"; al elegir línea, autocompletar la cobranza del equipo (editable).
- T16 (S9): Edición de equipo: panel read-only "Línea" (nro, propietario, cod + nombre de cobranza, condición) resuelto contra las líneas cargadas; borde "línea no encontrada".
- T17 (S5): Verificación: reflex export + smokes previos + smoke nuevo del combo y del panel. Commit: a pedido del usuario.

## Log

- L1: "Tengo un requerimniento para esta sesion. Quiero que desde un formulario se pueda acceder a otros. Por ejemplo, el primero que se me ocurre es que desde el de Cobranzas, que desde la tabla de lineas se pueda acceder a cada linea, esto me lleva a pensar que se podrñia reutilizar la tabla de lineas de su page pero filtrada, no? Presupuesta y recomienda, no hagas nada por ahora."
- L2: "Ojo que voy a implementar esto para otras entidades. Comitea si falta y prueba"
- L3: "dale"
- L4: Presupuesto/recomendación entregados: opción A (deep-link con query param) + B (tabla compartida), ~150-220 LOC frontend, sin backend. Base verificada antes de arrancar: working tree limpio, 432 passed + ruff OK.
- L5: Implementado T1-T5 en un slice frontend: `tabla_lineas` en components/tablas.py (variantes pagina/detalle), wrappers en catalogos.py, `abrir_desde_url`/`_nro_linea_de_url`/`_reset_filtros` en LineasState, `abrir_desde_url` en on_load de fact_claro_frontend.py. Mecanismo genérico (S4): ancla nativa `rx.link` con `href_abrir` (callable fila→href) + convención `?<clave>=<valor>` + apertura en on_load por entidad. Se descartó `CobranzasState.abrir_linea` con `rx.redirect` a favor del ancla (navegación sin roundtrip de evento).
- L6: Verificación (worker + parent): smoke headless CDP completo SMOKE_OK (login→Cobranzas→buscar SMM→Editar→Abrir→`?nro_linea=0000906331`→diálogo "Editar línea" abierto + búsqueda con el nro_linea + 1 fila); deep-link directo OK; `reflex export` EXIT=0; ruff frontend sin errores nuevos (37 RUF012 preexistentes en state.py, fuera de alcance); sin cambios backend; suite backend intacta (432 passed de la base). Hallazgo: `rx.redirect` desde el click SÍ navegaba — el primer fallo era un bug del script de smoke (esperar() devolvía el primer valor truthy). Sin commit (a pedido del usuario).
- L7: "Ok ahora implementalo para el formulario de cobranzas pero para equipos" (segundo consumidor del mecanismo: vista Equipos del detalle de Cobranzas → página /equipos).
- L8: Slice Equipos (S6-S7, T8-T11) implementado y verificado (worker + parent). Decisiones: clave de URL `equipo_id` (nro_serie es opcional y está vacío en 32/35 equipos de la data real); `EquipoDetalle` expone `equipo_id` de forma aditiva (cubre ambos endpoints de equipos del detalle); `tabla_equipos` parametrizada con `href_abrir` (el uso en el detalle de Línea queda intacto, sin columna de acción); `EquiposState` con `filtro_equipo_id` técnico (se suelta al tocar cualquier filtro visible) + `abrir_desde_url` async con `await self.abrir_edicion(fila)` (en Equipos `abrir_edicion` es async; el `yield` del patrón de Líneas tira TypeError). Verificación: smoke headless SMOKE_OK (Cobranza SMM → vista Equipos → Abrir fila → `/equipos?equipo_id=1` → diálogo "Editar equipo" + tabla de 1 fila + borde `?equipo_id=99999999` → "No se encontró el equipo 99999999"); `reflex export` EXIT=0; `pytest tests/` 434 passed, 1 skipped (2 tests nuevos del DTO); ruff src/tests limpio; smoke del piloto Líneas sigue SMOKE_OK (sin regresión). Sin commit (a pedido del usuario).
- L9: "Genial, ahora ensacha un poco los formularios para que entre bien las acciones, si comviene mostrar elipsis en los campos de texto alrgos está bien pero creo que es mejor ensanchar un poco los formularios"
- L10: T13 implementado y verificado (worker + parent): `max_width` 76em en edición de cobranza (1216px @1440), 72em en línea (1152px), 48em en equipo (768px); helper `celda_texto_largo` (elipsis + title, max_width por defecto 14em) aplicado solo a texto libre (propietario/usuario del detalle de líneas, descripcion de equipos, plan/concepto de consumos); montos e identificadores sin elipsis; variante "pagina" intacta. Verificación: `reflex export` EXIT=0; smokes Líneas y Equipos siguen SMOKE_OK; chequeo de ancho ANCHO_OK (sin scroll horizontal interno en las 4 tablas medidas, elipsis sin recortar datos reales, responsive a 600px sin desborde). Sin commit (a pedido del usuario).
- L12: "Bien, en edicion solo mostrar datos de la línea como el nro, peopietario, cod cobranza + noombre de la cobranza de la linea y condición. En nuevo equipo el combo para elegir la linea debe ser similar al de cobranza que se va filtrando mientras se tipea y que se vea nro, propietario y cod cobranza. Cómo lp ves?"
- L13: "dale" — acepta la propuesta: sin backend (reusar las líneas ya cargadas en EquiposState), `buscador_select` reutilizable, autocompletar la cobranza del equipo al elegir línea (editable), y borde "línea no encontrada" en edición.
- L14: T14-T16 (S9) implementados en un slice frontend: `buscador_select` reutilizable en components/filtros.py (selección única con popover + input que filtra, tilde en la opción vigente, contador, "Sin resultados"); alta de equipo con opciones "nro · propietario · cod cobranza" (`_etiqueta_linea`) y autocompletado editable de la cobranza al elegir línea (`elegir_linea_nueva`); panel read-only "Línea" en la edición (nro, propietario, "cod — nombre" de cobranza, condición) resuelto en `abrir_edicion` contra `lineas_opciones` (fetch solo si vacías) con borde "Línea no encontrada". Sin backend. Verificación: `reflex export` EXIT=0; smokes previos (Líneas SMOKE_OK, Equipos SMOKE_OK, ANCHO_OK) sin regresión; smoke nuevo `LINEA_EQUIPO_OK` (611 opciones → 1 al tipear "906331"; trigger "0000906331 · Servicio De Internet De Amas · SMM"; Cobranza autocompletada "SMM — Segurometal" y editable; panel de edición coincide con GET /lineas: nro 3416534986 / Chacon Lisandro / SMM — Segurometal / SM); ruff src/tests limpio; frontend sin errores nuevos (37 RUF012 preexistentes). Notas: el borde "no encontrada" no se pudo ejercitar con data real (toda línea de equipo está en GET /lineas) — cubierto por lectura de código; `set_nuevo_linea` quedó sin uso en UI pero se conservó como evento público. Sin commit (a pedido del usuario).
