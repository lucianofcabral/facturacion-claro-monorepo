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
