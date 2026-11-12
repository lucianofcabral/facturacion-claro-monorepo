# Frontend Reflex — Fase 3b (pantallas de catálogos)

Dar contenido real a las pantallas de catálogos del frontend Reflex: listar,
crear, editar y borrar conceptos, planes, líneas y cobranzas, consumiendo los
endpoints de escritura ya expuestos por la API. Se avanza de a poco: un slice
chico y verificable por vez, con su commit.

## Specs

- **S1** — "Vamos con 3 b pero de a poco" — pantallas reales de catálogos
  (listar + crear/editar/borrar) consumiendo los endpoints ya cableados.
- **S2** — Patrón por catálogo: tabla (listar) + formulario (alta/edición) +
  borrar, con un estado Reflex por catálogo y llamadas autenticadas (Bearer).
- **S3** — Orden: conceptos primero (el más simple), después planes, cobranzas
  y líneas.
- **S4** — Cada slice se verifica con `reflex export` y contra el backend
  corriendo (localhost:8000, stack docker).

## Tasks

- **T1** — Listado de conceptos: tabla con `id_concepto`, `concepto`,
  `tipo_concepto`, `extra_factura` (S1, S2, S3) — 3b-1 ✅
- **T2** — Filtro "Sólo Extra Factura" (checkbox) + botones Editar/Borrar
  cableados (S1, S2) — 3b-2 ✅
- **T3** — Alta de concepto: formulario + POST (S1, S2) — 3b-3 ✅
- **T4** — Replicar a planes: listar + alta + editar + inactivar/activar
  (toggle `active`) (S2) — 3b-4 ✅
- **T5** — Replicar a cobranzas: listar + alta + editar (sin borrar) (S2) — 3b-5 ✅
- **T6** — Replicar a líneas: listar + alta + editar + inactivar/activar
  (toggle `active`), FK cobranza + condición (S2) — 3b-6 ✅
- **T7** — Cierre: verificación integral + commits (S1–S4) ✅

## Log

- **L1** — Usuario: "Vamos con 3 b pero de a poco, ¿qué harías primero?"
- **L2** — Decisión: arrancar por el listado de conceptos (tabla) porque es el
  slice más chico que prueba el flujo auth → API → render de punta a punta.
- **L3** — 3b-1 verificado: `reflex export` EXIT=0; 8/8 checks ad-hoc
  (MockTransport + backend real localhost:8000 con 8 conceptos del seed);
  `on_load=[check_auth, load]` confirmado con `get_load_events`.
- **L4** — Usuario: "Para concetos agrega como filtro 'Sólo Extra Factura'
  como check" (y antes: botones de editar/borrar al costado; "inactivar no
  tiene" → para conceptos es borrar, no inactivar).
- **L5** — 3b-2 verificado: 12 checks ad-hoc OK (MockTransport + State) y
  `reflex export` EXIT=0. Hallazgo: la imagen Docker del app era anterior a los
  endpoints de escritura (openapi solo tenía GET /conceptos) → se reconstruyó
  (`docker compose up -d --build app`) y se verificó en vivo el ciclo
  POST→PUT→DELETE contra un concepto temporal (201/200/204, cleanup OK).
- **L6** — 3b-3 verificado: 13 checks ad-hoc OK (MockTransport + State) y
  `reflex export` EXIT=0. Ciclo live: POST `ZZZ_TMP2` → 201, duplicado → 409,
  DELETE → 204; seed limpio de vuelta en 8 conceptos.
- **L7** — 3b-4 verificado: 21 checks ad-hoc OK y `reflex export` EXIT=0;
  ciclo live POST/PUT(false)/PUT(true)/DELETE OK. Hallazgo: `POST /planes`
  devuelve `active: null` (PlanCreate no manda `active` y la DB `plan.active`
  no tiene default) → un plan nuevo se ve "Inactivo" hasta activarlo. Es un
  fix de backend (core), a decidir más adelante.
- **L8** — 3b-5 verificado: 19 checks ad-hoc OK y `reflex export` EXIT=0;
  ciclo live POST/PUT/409 + limpieza por SQL. El buscador de cobranzas filtra
  en el cliente (substring case-insensitive) sobre la lista cargada.
- **L9** — 3b-6 verificado: 23 checks ad-hoc OK y `reflex export` EXIT=0;
  ciclo live POST/PUT(toggle)/PUT(edición) + limpieza por SQL. Hubo un RED
  real de compilación (UntypedVarError al indexar la cobranza anidada) que se
  corrigió aplanando `cobranza_codigo` en `lineas_filtradas`.
- **L10** — Cierre 3b: los 4 catálogos completos (conceptos, planes, cobranzas,
  líneas), cada uno con su commit. Backend `tests/presentation` 41 passed (intacto).
  Pendiente de core (decisión del usuario, más adelante): `plan.active` por
  defecto en alta.
