"""Componentes y helpers reutilizables para tablas ordenables.

Orden client-side: se ordena la lista ya filtrada/formateada ANTES del slice
de paginación. El orden es por columna, asc/desc, con None siempre al final.
"""

import reflex as rx


def ordenar_filas(filas: list[dict], columna: str, direccion: str) -> list[dict]:
    """Ordena una lista de dicts por ``columna`` (``"asc"`` / ``"desc"``).

    Valores numéricos (int/float, no bool) se ordenan numéricamente; el resto
    como string case-insensitive; las filas con el valor ``None`` quedan
    siempre al final (en ambas direcciones).
    """
    if not filas or not columna:
        return filas
    reverse = direccion == "desc"

    def _clave(fila: dict):
        valor = fila.get(columna) if isinstance(fila, dict) else None
        if valor is None:
            return (1, "")
        if isinstance(valor, (int, float)) and not isinstance(valor, bool):
            return (0, valor)
        return (2, str(valor).lower())

    con_valor = [f for f in filas if f.get(columna) is not None]
    sin_valor = [f for f in filas if f.get(columna) is None]
    con_valor.sort(key=_clave, reverse=reverse)
    return con_valor + sin_valor


def cabecera_ordenable(
    titulo: str,
    columna: str,
    sort_col,
    sort_dir,
    on_sort,
) -> rx.Component:
    """Cabecera de tabla clicable para ordenar por ``columna``.

    ``on_sort`` es el event handler del estado (``State.set_sort``); se lo
    invoca con ``columna`` para fijar la columna a ordenar. Muestra la flecha
    de dirección cuando la columna está activa.
    """
    return rx.table.column_header_cell(
        rx.hstack(
            rx.text(titulo),
            rx.cond(
                sort_col == columna,
                rx.cond(
                    sort_dir == "asc",
                    rx.icon("chevron-up", size=14),
                    rx.icon("chevron-down", size=14),
                ),
                rx.icon("chevrons-up-down", size=14, color=rx.color("gray", 8)),
            ),
            spacing="1",
            align="center",
            on_click=on_sort(columna),
        ),
        cursor="pointer",
    )


def celda_texto_largo(valor, *, max_width: str = "14em") -> rx.Component:
    """Celda de texto libre en un solo renglón, con elipsis si no entra.

    El recorte va en un ``box`` interno (y no en la celda) porque
    ``text-overflow`` no aplica a una celda de tabla con layout automático.
    Pensada para las tablas de detalle dentro de los diálogos
    (propietario/usuario/descripción), no para montos ni códigos: esos no se
    recortan nunca. ``title`` deja el valor completo en el tooltip nativo.
    """
    return rx.table.cell(
        rx.box(
            valor,
            white_space="nowrap",
            overflow="hidden",
            text_overflow="ellipsis",
            max_width=max_width,
            title=valor,
        ),
        max_width=max_width,
    )


def _estado_linea(linea) -> rx.Component:
    """Celda de estado de una línea (badges Suspendida/Activo/Inactivo)."""
    return rx.hstack(
        rx.cond(
            linea["suspendida"],
            rx.badge("Suspendida", color_scheme="amber", variant="soft"),
            rx.fragment(),
        ),
        rx.cond(
            linea["active"],
            rx.badge("Activo", color_scheme="green", variant="soft"),
            rx.badge("Inactivo", color_scheme="gray", variant="soft"),
        ),
        spacing="1",
        wrap="wrap",
    )


def tabla_lineas(
    filas,
    sort_col,
    sort_dir,
    on_sort,
    *,
    variante: str = "pagina",
    href_abrir=None,
    on_editar=None,
    on_toggle=None,
) -> rx.Component:
    """Tabla de líneas reutilizable (patrón ``tabla_equipos``: filas y orden
    por parámetro). La usan la página de Líneas y el detalle de Cobranza.

    Dos variantes de columnas:

    - ``"pagina"``: nro_linea, Cobranza, Condición, Propietario, Usuario,
      Estado y Acciones. Requiere ``on_editar`` y ``on_toggle`` (reciben la
      fila completa, dict).
    - ``"detalle"``: nro_linea, Condición, Propietario, Usuario, Ciclo, Neto,
      Impuestos y Bruto (filas ya formateadas). Con ``href_abrir`` (callable
      ``fila -> href``) agrega la columna de acción como ancla nativa para
      navegar a la línea (form→form).
    """
    cabeceras = [("nro_linea", "nro_linea")]
    if variante == "pagina":
        cabeceras += [
            ("Cobranza", "cobranza_codigo"),
            ("Condición", "condicion"),
            ("Propietario", "propietario"),
            ("Usuario", "usuario"),
            ("Estado", "active"),
        ]
    else:
        cabeceras += [
            ("Condición", "condicion"),
            ("Propietario", "propietario"),
            ("Usuario", "usuario"),
            ("Ciclo", "ciclo"),
            ("Neto", "neto"),
            ("Impuestos", "impuestos"),
            ("Bruto", "bruto"),
        ]

    columnas = [
        cabecera_ordenable(titulo, clave, sort_col, sort_dir, on_sort)
        for titulo, clave in cabeceras
    ]
    if variante == "pagina":
        columnas.append(rx.table.column_header_cell("Acciones"))
    elif href_abrir is not None:
        columnas.append(rx.table.column_header_cell(""))

    if variante == "pagina":
        cuerpo = rx.foreach(
            filas,
            lambda linea: rx.table.row(
                rx.table.row_header_cell(linea["nro_linea"]),
                rx.table.cell(
                    rx.cond(
                        linea["cobranza_codigo"],
                        linea["cobranza_codigo"],
                        "—",
                    )
                ),
                rx.table.cell(rx.cond(linea["condicion"], linea["condicion"], "—")),
                rx.table.cell(
                    rx.cond(linea["propietario"], linea["propietario"], "—")
                ),
                rx.table.cell(rx.cond(linea["usuario"], linea["usuario"], "—")),
                rx.table.cell(_estado_linea(linea)),
                rx.table.cell(
                    rx.hstack(
                        rx.button(
                            rx.icon("pencil", size=14),
                            "Editar",
                            size="1",
                            variant="soft",
                            on_click=on_editar(linea),
                        ),
                        rx.button(
                            rx.icon("power", size=14),
                            rx.cond(linea["active"], "Inactivar", "Activar"),
                            size="1",
                            variant="soft",
                            color_scheme=rx.cond(linea["active"], "red", "green"),
                            on_click=on_toggle(linea),
                        ),
                        spacing="2",
                    )
                ),
            ),
        )
    else:
        cuerpo = rx.foreach(
            filas,
            lambda linea: rx.table.row(
                rx.table.row_header_cell(linea["nro_linea"]),
                rx.table.cell(linea["condicion"]),
                celda_texto_largo(linea["propietario"]),
                celda_texto_largo(linea["usuario"]),
                rx.table.cell(linea["ciclo"]),
                rx.table.cell(linea["neto"]),
                rx.table.cell(linea["impuestos"]),
                rx.table.cell(linea["bruto"]),
                rx.cond(
                    href_abrir is not None,
                    rx.table.cell(
                        rx.link(
                            rx.button(
                                rx.icon("external-link", size=14),
                                "Abrir",
                                size="1",
                                variant="soft",
                            ),
                            href=href_abrir(linea),
                            underline="none",
                        ),
                    ),
                    rx.fragment(),
                ),
            ),
        )

    return rx.table.root(
        rx.table.header(rx.table.row(*columnas)),
        rx.table.body(cuerpo),
        width="100%",
    )
