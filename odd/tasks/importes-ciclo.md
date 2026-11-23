# Importes del ciclo (tab en el hub)

Nueva pestaña "Importes" en el detalle de un ciclo que muestra los dos
desgloses de importes del ciclo: factura y asiento (los mismos valores que
hoy solo se ven en los PDF).

## Specs

- **S1** — "vamos a la pantalla de ciclos. Me parece bien la distribución de
  los tabs, pero me falta un tab para mostrar los importes del ciclo": agregar
  una pestaña "Importes" al hub del ciclo, además de las existentes (Resumen,
  Cierre, Consumos, Equipos y cuotas, Archivos, Exportación).
- **S2** — "Ambos desgloses" (decisión del usuario): la pestaña muestra dos
  secciones: el desglose de factura (FacturaValores) y el desglose del asiento
  (AsientoValores).
- **S3** — Backend: nuevo endpoint `GET /ciclos/{ciclo_id}/importes` que
  devuelve `{factura: FacturaValores, asiento: AsientoValores}`. Los valores
  se calculan reutilizando `GenerarAsientoPdfUseCase._calcular_valores` y
  `GenerarFacturaPdfUseCase._calcular_valores` (el `no_computable` de la
  factura sale del asiento del mismo ciclo). Lectura pura: no requiere cierre
  vigente ni escribe nada.
- **S4** — Frontend: estado + carga + render de la pestaña, con spinner propio
  y mensaje de error consistente con las otras pestañas del hub.

## Contrato backend ↔ frontend

`GET /ciclos/{id}/importes` → `200` con:

```json
{
  "factura": { ...campos de FacturaValores... },
  "asiento": { ...campos de AsientoValores... }
}
```

Los `Decimal` se serializan como string (igual que `CicloCard`). El frontend
los formatea con `_formatear_monto`.

## Tareas

- **T1** (backend) — use case `ImportesCicloUseCase` + endpoint
  `GET /ciclos/{id}/importes` + schema de respuesta + tests. Route: backend.
- **T2** (frontend) — `api.get_importes` + estado en `CicloDetalleState` +
  pestaña `Importes` con las dos secciones + carga en `load`. Route: frontend.
- **T3** — Verificación integral: pytest + ruff backend/frontend +
  `reflex export` + smoke headless de la pestaña nueva. Route: verificación.

## Log

- **L1** — "Ok, vamos a la pantalla de ciclos. Me parece bien la distribución
  de los tabs, pero me falta un tab para mostrar los importes del ciclo, se
  puede?"
- **L2** — Decisión de alcance: "Ambos desgloses" (factura + asiento).
- **L3** — Verificación integral (T3, padre): pytest 486 passed (1 skipped),
  ruff backend All checks passed, ruff frontend 37 RUF012 preexistentes,
  reflex export EXIT 0. Endpoint probado contra la API viva: `GET
  /ciclos/1/importes` devuelve `factura` (31 keys) + `asiento` (11 keys) con
  Decimal como string. Smoke visual headless no automatizado (sin script
  persistido en el repo; los smokes previos eran ad-hoc).
