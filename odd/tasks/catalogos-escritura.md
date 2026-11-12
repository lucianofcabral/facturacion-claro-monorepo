# Escritura de catálogos (conceptos, planes, líneas, cobranzas)

Exponer por HTTP la escritura (create/edit/delete) de los catálogos, reusando
los use cases ya existentes en `application/`. La capa `presentation` traduce
rutas + schemas de request; el core queda intacto salvo lo explícito en S2.

## Specs

- **S1** — "vamos con el 1" — wirear endpoints de escritura de catálogos
  (conceptos, planes, cobranzas, líneas); los use cases ya existen en
  application/, falta exponerlos por HTTP.
- **S2** — Cobranza: solo create + edit. No se expone delete porque
  `EliminarCobranzaUseCase` no fue porteado del original (el repo
  `delete_x_keys` existe, el use case no).
- **S3** — Convenciones HTTP: POST → 201 + entidad (body = DTO create del
  dominio, ya validado); PUT `/{id}` → 200 + entidad (body = request schema
  sin `id`, la ruta construye el `*Edit`); DELETE `/{clave_negocio}` → 204.
  Todas las rutas Bearer (get_current_user).
- **S4** — Tests con `FakeUnitOfWork` (sin DB), RED primero, y verificación
  de que cada error de dominio mapea al status correcto (409/404/422).

## Tasks

- **T1** — Schemas de request `*UpdateRequest` (sin id) en
  `presentation/schemas/catalogos.py` (S1, S3) ✅
- **T2** — Rutas escritura conceptos: POST/PUT/DELETE (S1, S3) ✅
- **T3** — Rutas escritura planes: POST/PUT/DELETE (S1, S3) ✅
- **T4** — Rutas escritura líneas: POST/PUT/DELETE (S1, S3) ✅
- **T5** — Rutas escritura cobranzas: POST/PUT (S1, S2, S3) ✅
- **T6** — Tests RED→GREEN por catálogo en `tests/presentation/test_catalogos.py` (S4) ✅
- **T7** — Cierre: suite completa + commits work-unit + Log (S1–S4) ✅

## Log

- **L1** — Usuario: "vamos con el 1, por dónde arrancamos?"
- **L2** — Decisión de arquitectura: body de POST reusa el DTO create del
  dominio; body de PUT usa `*UpdateRequest` sin id (la ruta arma el `*Edit`
  con el id de path); DELETE por clave de negocio (id_concepto/id_plan/nro_linea).
- **L3** — Decisión: cobranza sin delete (S2); agregable a pedido.
- **L4** — Bug corregido antes de commitear: el PUT armaba el `*Edit` con
  `model_dump()` (incluye campos `None`/defaults) → un PUT parcial nullificaba
  campos omitidos porque los repos iteran `model_fields_set`. Se cambió a
  `model_dump(exclude_unset=True)` y se pineó con
  `test_put_concepto_parcial_no_pisa_otros_campos`.
- **L5** — Verificación: `tests/presentation` 41 passed; suite completa
  320 passed / 4 failed (las 4 fallas son E2E de import preexistentes que
  requieren el fixture `data/files/2024 01/376246_det_fact.gz`, fuera de scope).
- **L6** — Commit `5e233ce` cierra T1–T7 (rutas + schemas + tests + doc en un
  work-unit). Riesgo: none.
