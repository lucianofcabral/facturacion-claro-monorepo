# Cobranza — detalle de líneas, equipos y cuotas (formulario Cobranza)

Formulario Cobranza (muy importante): debajo de lo que ya hay (cod_cobranza +
descripción), un combo "Líneas"/"Equipos" que despliega tablas de detalle de
la cobranza seleccionada.

## Specs
- S1: Un combo con dos opciones "Líneas" y "Equipos".
- S2: "Líneas" habilita otro combo con los periodos; por defecto aparece
  seleccionado el último; debajo, la tabla con las líneas que corresponden al
  código de cobranza y la combinación de los combos. Columnas: nro_linea,
  condición, propietario, usuario, ciclo (ej. 202610), neto, impuestos, bruto.
- S3: "Equipos" habilita otro combo con "Equipos", "Cuotas".
- S4: "Equipos" muestra la tabla de equipos de la cobranza. Columnas:
  nro_linea, descripción, condición, cant_cuotas, primera_cuota (ciclo),
  valor bruto (sin nro_serie).
- S5: "Cuotas" muestra la tabla de cuotas de la cobranza. Columnas:
  nro_cuota de tantas cuotas (nro_cuota/cant_cuotas), ciclo, descripción del
  equipo, nro_linea, condición, bruto.
- S6: Filtro de periodo de Líneas = "Líneas con consumo en ese ciclo (vía
  consumo_linea → factura)". neto/impuestos/bruto = suma de consumos de la
  línea en ese ciclo.
- S7: Las tablas del detalle (líneas/equipos/cuotas) deben estar paginadas.
- S8: Formulario Línea: debajo de lo que ya hay, una tabla de equipos igual a
  la del formulario Cobranza (reutilizable).
- S9: Formulario Línea: un combo "Equipos"/"Consumos". "Equipos" = lo que ya
  hay. "Consumos" = sub-combo "Por línea"/"Por concepto": "Por línea" = lista
  de consumo consolidado por línea (Ciclo, id_plan, plan, neto, impuestos,
  bruto); "Por concepto" = combo de ciclos + "todos" (Ciclo, id_plan, plan,
  id_concepto, concepto, neto, impuestos, bruto).
- S10: Todas las tablas deben poder ordenarse por columna (click en cabecera),
  descendente/ascendente, client-side, antes del slice de paginación.

## Tasks
- T1 (backend): exponer `condicion` en `CuotaEquipoEntity` + mapper. (S5) — b2facbf
- T2 (backend): DTOs de detalle + use case + endpoints GET
  /cobranzas/{cod}/lineas|equipos|cuotas y /lineas/{nro}/equipos|consumos/*.
  (S2, S4, S5, S6, S8, S9) — b2facbf
- T3 (backend): tests de aplicación del use case de detalle. (S2, S4, S5, S6,
  S9) — b2facbf
- T4 (frontend): API + estado + combos + tablas de detalle en los diálogos de
  cobranza y línea. (S1-S5, S8, S9) — 0652721
- T5 (frontend): tablas paginadas y ordenables en detalle y catálogos. (S7,
  S10) — 0652721
- T6 (verificación): levantar y verificar live contra la app. (pendiente: check
  visual de los diálogos en el navegador)

## Log
- L1: "Toquemos los díalgos o formularios: Formulario Cobranza (Muy
  importante) debajo de lo que ya hay - Un combo que tenga dos opciones
  "Líneas" y "Equipos" - Lineas habilita otro combo con los periodos. Por
  defecto aparece seleccionado el último, y debajo la tabla que muestra las
  líneas que corresponden al codigo de cobranza y la combinacion de los combos.
  - Equipo habilita otro combo con "Equipos", "Cuotas": - "Equipos" muestra la
  tabla de equipos de la cobranza - "Cuotas" muestra la tabla de Cuotas de la
  cobranza"
- L2: "1) Lineas: falta ciclo (como 202610 por ejemplo), neto, impuestos y
  bruto. 2) Bien, sin nro de serie y con primera_cuota (ciclo) . 3) nro_cuota
  de tantas cuotas, ciclo, descripcion de equipo, nro_linea, condicion, bruto.
  Sobre el punto 2 va "Líneas con consumo en ese ciclo (vía consumo_linea →
  factura)".
- L3: "la tabla debe estar paginada. Mas delante estableceremos links entre
  entidades, pero después."
- L4: "Formulario Linea (Muy importante) debajo de lo que ya hay Una table de
  equipos igual a la del formulario de Cobranza, por lo que crei que debe ser
  reutilizable"
- L5: "Modifiquemos-> Formulario Linea (Muy importante) Un combo que tenga
  "Equipos", "Consumos" - Equipos: lo que ya hay - Consumos: otro combo que
  tenga "X linea", "X Concepto" - X linea: lista de consumo consilidado x linea:
  "Ciclo","id_plan","plan","neto","impuestos","bruto" - X Concepto: abre otro
  combo con los ciclos + "todos": "Ciclo",,"id_plan", "plan",
  "id_concepto","concepto","neto","impuestos","bruto""
- L6: Commits b2facbf (backend: detalle cobranza/línea + consumos) y 0652721
  (frontend: diálogos + tablas ordenables). Suite 302 passed. Stack live
  levantado; endpoints verificados (SMM: 35 equipos, 160 cuotas). Falta el
  check visual de los diálogos en el navegador.
