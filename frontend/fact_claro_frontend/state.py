"""Estado de autenticación del frontend.

El JWT se persiste en el LocalStorage del navegador (``rx.LocalStorage``) y se
adjunta como ``Authorization: Bearer <token>`` en las llamadas a la API.
"""

import io
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import TypedDict

import reflex as rx

from . import api


def _formatear_monto(valor) -> str:
    """Formatea un monto (str/Decimal/número) como ``14.725,15``.

    La API serializa los ``Decimal`` como string; si el valor no se puede
    interpretar se muestra tal cual para no romper el render.
    """
    if valor is None or valor == "":
        return "—"
    try:
        monto = Decimal(str(valor))
    except (InvalidOperation, ValueError):
        return str(valor)
    texto = f"{monto:,.2f}"
    return texto.replace(",", "\x00").replace(".", ",").replace("\x00", ".")


def _etiqueta_linea(linea: dict) -> str:
    """Etiqueta legible de una línea: ``nro · propietario · cod cobranza``.

    La usan las opciones del buscador de línea del alta de equipo: mostrar los
    tres datos permite buscar por cualquiera de ellos (el filtro del combo
    busca sobre la etiqueta). Los campos que faltan se omiten.
    """
    cobranza = linea.get("cobranza") or {}
    partes = [
        str(linea.get("nro_linea") or ""),
        str(linea.get("propietario") or ""),
        str(cobranza.get("cod_cobranza") or ""),
    ]
    return " · ".join(parte for parte in partes if parte)


def _opciones_ciclos(ciclos: list[dict], *, con_todos: bool = False) -> list[dict]:
    """Opciones de un combo de ciclos, ordenadas DESCENDENTE por anio_mes.

    El orden es intrínseco a las opciones del combo: más reciente primero, con
    "Todos" (value "0") opcional al inicio. Todo combo de ciclos usa esto.
    """
    opciones = [
        {"value": str(ciclo.get("id") or ""), "label": str(ciclo.get("anio_mes") or "")}
        for ciclo in sorted(
            ciclos, key=lambda ciclo: int(ciclo.get("anio_mes") or 0), reverse=True
        )
    ]
    if con_todos:
        opciones = [{"value": "0", "label": "Todos"}, *opciones]
    return opciones


def _formatear_fecha(valor) -> str:
    """Convierte una fecha ISO (``2025-12-05``) a ``05/12/2025``."""
    if not valor:
        return "—"
    try:
        return date.fromisoformat(str(valor)[:10]).strftime("%d/%m/%Y")
    except ValueError:
        return str(valor)


def _formatear_celda(valor) -> str:
    """Convierte un valor de fila del resumen genérico a texto.

    La tabla de resumen no tiene tipos declarados: los valores pueden venir
    como str, int, float o null. Los float enteros se muestran sin el ``.0``.
    """
    if valor is None:
        return "—"
    if isinstance(valor, bool):
        return "Sí" if valor else "No"
    if isinstance(valor, float):
        return f"{valor:g}"
    return str(valor)


def _formatear_tamanio(valor) -> str:
    """Formatea un tamaño en bytes como ``512 B``, ``1,5 KB`` o ``2,3 MB``."""
    try:
        tamanio = float(valor or 0)
    except (TypeError, ValueError):
        return "—"
    if tamanio < 1024:
        return f"{tamanio:.0f} B"
    for unidad in ("KB", "MB", "GB"):
        tamanio /= 1024
        if tamanio < 1024:
            return f"{tamanio:.1f} {unidad}".replace(".", ",")
    return f"{tamanio:.1f} TB".replace(".", ",")


TOKEN_STORAGE_KEY = "fact_claro_token"

# Valor centinela para la opción "—" del select de tipo de concepto. Radix no
# admite items con value vacío, así que se mapea a ``None`` antes de mandarlo a
# la API (alta y edición).
TIPO_VACIO = "__vacio__"

# Porcentaje de impuestos por defecto de la auto-sugerencia de montos del
# equipo (S2): 37,5% del neto, es decir bruto = neto * 1.375. Es un string
# porque es lo que se muestra en el input editable; al tipear neto, impuestos,
# bruto o el porcentaje, el alta y la edición derivan los otros montos para que
# neto + impuestos == bruto.
IMPUESTOS_PCT_DEFAULT = "37.5"

TIPO_CONCEPTO_OPCIONES = [
    "Abonos y Servicios Mensuales",
    "Excedentes",
    "A nivel de Cuenta",
]

TIPO_PLAN_OPCIONES = [
    "Servicios Móviles",
    "Servicios Fijos",
]

# Vistas del detalle de cobranza (diálogo de edición): el combo principal elige
# entre líneas y equipos; dentro de equipos, el sub-combo elige equipos o cuotas.
DETALLE_VISTA_LINEAS = "lineas"
DETALLE_VISTA_EQUIPOS = "equipos"
DETALLE_SUBVISTA_EQUIPOS = "equipos"
DETALLE_SUBVISTA_CUOTAS = "cuotas"

# Vistas del detalle de línea (diálogo de edición): el combo principal elige
# entre equipos (la tabla de siempre) y consumos; dentro de consumos, el
# sub-combo elige la agrupación por línea o por concepto.
LINEA_DETALLE_EQUIPOS = "equipos"
LINEA_DETALLE_CONSUMOS = "consumos"
CONSUMOS_SUBVISTA_POR_LINEA = "por_linea"
CONSUMOS_SUBVISTA_POR_CONCEPTO = "por_concepto"
CONSUMOS_SUBVISTA_POR_COBRANZA = "por_cobranza"

CONDICION_OPCIONES = [
    "No Existe",
    "SM",
    "Productores",
    "Empleados",
    "Concejo",
    "Empleados Solo Excedentes",
    "Otros",
]

# MIME del Excel que devuelve ``GET /ciclos/{id}/exportar/{tipo}``.
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _filtrar_consumos(
    filas: list[dict],
    *,
    texto: str,
    condicion: str,
    cobranzas: list[str],
    plan: str,
    concepto: str,
    vista: str,
) -> list[dict]:
    """Filtra filas raw de consumos por búsqueda y selects de la vista.

    ``texto`` matchea cualquier columna (case-insensitive); los selects
    matchean por igualdad contra el campo crudo de la vista activa. El valor
    centinela ``TIPO_VACIO`` significa "sin filtro" en los selects de valor
    único; ``cobranzas`` es una lista multi-selección de códigos de cobranza.
    """
    resultado = filas
    termino = (texto or "").strip().lower()
    if termino:
        resultado = [
            f
            for f in resultado
            if any(
                termino in str(valor).lower()
                for valor in f.values()
                if valor is not None
            )
        ]
    seleccion = set(cobranzas) if cobranzas else None
    if vista == CONSUMOS_SUBVISTA_POR_LINEA:
        if condicion and condicion != TIPO_VACIO:
            resultado = [f for f in resultado if f.get("condicion") == condicion]
        if seleccion:
            resultado = [
                f for f in resultado if f.get("cod_cobranza") in seleccion
            ]
    elif vista == CONSUMOS_SUBVISTA_POR_CONCEPTO:
        if plan and plan != TIPO_VACIO:
            resultado = [f for f in resultado if f.get("plan") == plan]
        if concepto and concepto != TIPO_VACIO:
            resultado = [
                f
                for f in resultado
                if (f.get("concepto") or f.get("id_concepto")) == concepto
            ]
    elif vista == CONSUMOS_SUBVISTA_POR_COBRANZA and seleccion:
        resultado = [
            f for f in resultado if f.get("cod_cobranza") in seleccion
        ]
    return resultado

# Planillas exportables del cierre: ``tipo`` es el segmento de la URL y
# ``label`` la etiqueta legible del botón.
EXPORTACION_TIPOS = [
    {"tipo": "general", "label": "General"},
    {"tipo": "cobranza", "label": "Cobranza"},
    {"tipo": "concejo", "label": "Concejo"},
    {"tipo": "empleados", "label": "Empleados"},
    {"tipo": "segurometal", "label": "Segurometal"},
    {"tipo": "productores_otros", "label": "Productores y otros"},
]

# Desgloses de la pestaña "Importes" del hub: (etiqueta legible, clave del
# DTO, es_monto). Se listan todos los campos de ``FacturaValores`` y de
# ``AsientoValores``; el nro de factura es el único campo de texto.
IMPORTES_FACTURA_CAMPOS = [
    ("Nro. de factura", "nro_factura", False),
    ("Consumo móvil", "consumo_movil", True),
    ("Consumo fijo", "consumo_fijo", True),
    ("Consumo neto", "consumo_neto", True),
    ("Cargo neto", "cargo_neto", True),
    ("Cargo impuestos", "cargo_imp", True),
    ("Cargo bruto", "cargo_bruto", True),
    ("Total sin impuestos", "total_sin_imp", True),
    ("IVA 27%", "iva27", True),
    ("IVA 21%", "iva21", True),
    ("IVA 10,5%", "iva10_5", True),
    ("IMINT", "imint", True),
    ("Total impuestos", "impuestos", True),
    ("Total factura", "total_factura", True),
    ("Cuotas de equipos", "cuota_equipos", True),
    ("Cuotas de equipos (neto)", "cuota_equipos_neto", True),
    ("Cuotas de equipos (impuestos)", "cuota_equipos_imp", True),
    ("Cuotas SMM", "cuota_smm", True),
    ("Cuotas SMM (neto)", "cuota_smm_neto", True),
    ("Cuotas SMM (impuestos)", "cuota_smm_imp", True),
    ("Cuotas otros", "cuota_otros", True),
    ("Cuotas otros (neto)", "cuota_otros_neto", True),
    ("Cuotas otros (impuestos)", "cuota_otros_imp", True),
    ("Consumo SM (neto)", "consumo_sm_neto", True),
    ("Consumo SM (impuestos)", "consumo_sm_imp", True),
    ("Consumo SM (bruto)", "consumo_sm_bruto", True),
    ("Consumo otro (neto)", "consumo_otro_neto", True),
    ("Consumo otro (impuestos)", "consumo_otro_imp", True),
    ("Consumo otro (bruto)", "consumo_otro_bruto", True),
    ("Total final", "total_final", True),
    ("IVA no computable", "no_computable", True),
]

IMPORTES_ASIENTO_CAMPOS = [
    ("Servicios de teléfonos", "servicios_telefonos", True),
    ("IVA 27%", "iva27", True),
    ("IVA 21%", "iva21", True),
    ("IVA 10,5%", "iva10_5", True),
    ("IIBB", "iibb", True),
    ("Total IVA", "total_iva", True),
    ("SM equipos", "sm_equipos", True),
    ("SM líneas", "sm_lineas", True),
    ("SM total", "sm_total", True),
    ("IVA no computable", "no_computable", True),
    ("Haber", "haber", True),
]


def _filas_importes(campos: list[tuple[str, str, bool]], valores: dict) -> list[dict]:
    """Filas ``label``/``valor`` de un desglose de importes del ciclo.

    ``campos`` fija la etiqueta y el orden de cada fila; los montos se
    formatean con ``_formatear_monto``. Un valor ausente se muestra como
    ``—`` para que el render no rompa si la API devuelve un DTO parcial.
    """
    return [
        {
            "label": etiqueta,
            "valor": (
                _formatear_monto(valores.get(clave))
                if es_monto
                else str(valores.get(clave) or "—")
            ),
        }
        for etiqueta, clave, es_monto in campos
    ]


class TotalColumna(TypedDict):
    """Fila etiqueta/valor de un total por columna del snapshot del cierre."""

    label: str
    valor: str


class PlanillaCierreVista(TypedDict):
    """Planilla de un cierre con sus totales ya formateados.

    ``planilla_id`` es la clave estable de la planilla (el nombre es
    descriptivo: "Planilla General - Linea", ...) y es lo que se pasa al
    handler que descarga su Excel del snapshot.
    """

    planilla_id: int
    nombre: str
    descripcion: str
    totales: list[TotalColumna]


class AuthState(rx.State):
    """Token + usuario autenticado y estado del formulario de login."""

    # Persistido en el navegador: sobrevive al refresh y a nuevas pestañas.
    token: str = rx.LocalStorage("", name=TOKEN_STORAGE_KEY)
    user: dict = {}

    # Feedback de la request de login (las credenciales viajan en el form data).
    error: str = ""
    loading: bool = False

    @rx.var
    def is_authenticated(self) -> bool:
        return bool(self.token)

    @rx.var
    def current_username(self) -> str:
        return str(self.user.get("username", ""))

    @rx.var
    def current_role(self) -> str:
        return str(self.user.get("role", ""))

    @rx.var
    def es_admin(self) -> bool:
        return self.current_role == "admin"

    @rx.event
    async def login(self, form_data: dict):
        """Valida credenciales contra la API y guarda el token."""
        username = (form_data.get("username") or "").strip()
        password = form_data.get("password") or ""
        self.error = ""
        if not username or not password:
            self.error = "Ingresá usuario y contraseña."
            return
        self.loading = True
        yield  # muestra el spinner antes de la llamada HTTP
        try:
            data = await api.login(username, password)
        except api.ApiError as exc:
            self.error = exc.detail
            self.loading = False
            return
        self.token = data["access_token"]
        self.user = data.get("user") or {}
        self.loading = False
        yield rx.redirect("/")

    @rx.event
    def logout(self):
        """Borra el token del estado (y del LocalStorage) y vuelve al login."""
        self.token = ""
        self.user = {}
        self.error = ""
        self.loading = False
        return rx.redirect("/login")

    @rx.event
    async def check_auth(self):
        """Guard de las páginas privadas: sin token, al login."""
        if not self.token:
            self.user = {}
            return rx.redirect("/login")
        if self.user:
            return
        try:
            self.user = await api.get_me(self.token)
        except api.ApiError as exc:
            if exc.status_code in {401, 403}:
                # Token vencido o inválido: se cierra la sesión.
                self.token = ""
                self.user = {}
                return rx.redirect("/login")
            # API caída o error 5xx: no cerramos la sesión del usuario.
            self.error = exc.detail

    @rx.event
    def require_guest(self):
        """El login no se muestra si ya hay una sesión activa."""
        if self.token:
            return rx.redirect("/")


class ConceptosState(rx.State):
    """Listado y edición del catálogo de conceptos."""

    conceptos: list[dict] = []
    cargando: bool = False
    error: str = ""

    # Filtros de la tabla.
    solo_extra_factura: bool = False
    sin_configurar: bool = False
    busqueda: str = ""

    # Orden por columna (click en la cabecera de la tabla).
    sort_col: str = ""
    sort_dir: str = "asc"

    # Paginación.
    pagina: int = 1
    por_pagina: int = 10

    # Diálogo de edición (se prellena desde la fila con ``abrir_edicion``).
    editando: bool = False
    edit_id: int = 0
    edit_descripcion: str = ""
    edit_tipo: str = TIPO_VACIO
    edit_extra: bool = False
    guardando: bool = False

    # Diálogo de alta ("Nuevo concepto").
    nuevo_abierto: bool = False
    nuevo_id_concepto: str = ""
    nuevo_descripcion: str = ""
    nuevo_tipo: str = TIPO_VACIO
    nuevo_extra: bool = False
    nuevo_guardando: bool = False
    nuevo_error: str = ""

    @rx.var
    def conceptos_filtrados(self) -> list[dict]:
        """Aplica los tres filtros: extra_factura, sin_configurar y búsqueda."""
        resultado = self.conceptos
        if self.solo_extra_factura:
            resultado = [c for c in resultado if c.get("extra_factura")]
        if self.sin_configurar:
            resultado = [
                c
                for c in resultado
                if not (c.get("concepto") or "").strip() or not c.get("tipo_concepto")
            ]
        consulta = self.busqueda.strip().lower()
        if consulta:
            resultado = [
                c
                for c in resultado
                if consulta in (str(c.get("id_concepto") or "")).lower()
                or consulta in (str(c.get("concepto") or "")).lower()
                or consulta in (str(c.get("tipo_concepto") or "")).lower()
            ]
        return resultado

    @rx.var
    def conceptos_ordenados(self) -> list[dict]:
        """Conceptos filtrados, ordenados por la columna activa."""
        return ordenar_filas(self.conceptos_filtrados, self.sort_col, self.sort_dir)

    @rx.var
    def total_filtrados(self) -> int:
        return len(self.conceptos_filtrados)

    @rx.var
    def total_paginas(self) -> int:
        if self.por_pagina <= 0:
            return 1
        return max(1, -(-self.total_filtrados // self.por_pagina))

    @rx.var
    def conceptos_pagina(self) -> list[dict]:
        """Slice de la página actual sobre los conceptos filtrados y ordenados."""
        inicio = (self.pagina - 1) * self.por_pagina
        return self.conceptos_ordenados[inicio : inicio + self.por_pagina]

    @rx.event
    async def load(self):
        """Trae los conceptos de la API usando el token de ``AuthState``."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            # Sin sesión no se llama a la API (check_auth ya redirige al login).
            self.conceptos = []
            self.error = ""
            return
        self.cargando = True
        self.error = ""
        yield  # muestra el spinner antes de la llamada HTTP
        try:
            self.conceptos = await api.list_conceptos(auth.token)
        except api.ApiError as exc:
            self.conceptos = []
            self.error = exc.detail
        finally:
            self.cargando = False

    @rx.event
    def set_solo_extra_factura(self, value: bool):
        self.solo_extra_factura = value
        self.pagina = 1

    @rx.event
    def set_sin_configurar(self, value: bool):
        self.sin_configurar = value
        self.pagina = 1

    @rx.event
    def set_busqueda(self, value: str):
        self.busqueda = value
        self.pagina = 1

    # --- Paginación ---------------------------------------------------------

    @rx.event
    def pagina_anterior(self):
        """Va a la página anterior (no baja de 1)."""
        if self.pagina <= 1:
            return
        self.pagina -= 1

    @rx.event
    def pagina_siguiente(self):
        """Va a la página siguiente (no pasa ``total_paginas``)."""
        if self.pagina >= self.total_paginas:
            return
        self.pagina += 1

    # --- Orden por columna -------------------------------------------------

    @rx.event
    def set_sort(self, columna: str):
        """Ordena por ``columna``; repetir la misma columna alterna asc/desc."""
        if self.sort_col == columna:
            self.sort_dir = "desc" if self.sort_dir == "asc" else "asc"
        else:
            self.sort_col = columna
            self.sort_dir = "asc"
        self.pagina = 1

    # --- Edición -----------------------------------------------------------

    def _reset_edicion(self):
        """Helper (no event): deja el formulario de edición vacío y cerrado."""
        self.editando = False
        self.edit_id = 0
        self.edit_descripcion = ""
        self.edit_tipo = TIPO_VACIO
        self.edit_extra = False
        self.guardando = False

    @rx.event
    def abrir_edicion(self, concepto: dict):
        """Prellena el diálogo con la fila clickeada."""
        self.edit_id = int(concepto.get("id") or 0)
        self.edit_descripcion = str(concepto.get("concepto") or "")
        self.edit_tipo = str(concepto.get("tipo_concepto") or TIPO_VACIO)
        self.edit_extra = bool(concepto.get("extra_factura"))
        self.editando = True
        self.error = ""

    @rx.event
    def cerrar_edicion(self):
        self._reset_edicion()

    @rx.event
    def set_editando(self, value: bool):
        """Sincroniza el ``open`` del diálogo (incluye cerrar con Escape)."""
        if value:
            self.editando = True
        else:
            self._reset_edicion()

    @rx.event
    def set_edit_descripcion(self, value: str):
        self.edit_descripcion = value

    @rx.event
    def set_edit_tipo(self, value: str):
        self.edit_tipo = value

    @rx.event
    def set_edit_extra(self, value: bool):
        self.edit_extra = value

    @rx.event
    async def guardar_edicion(self):
        """Guarda los cambios con ``PUT /conceptos/{id}`` y recarga la tabla."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.edit_id:
            self.error = "No hay concepto seleccionado para editar."
            return
        descripcion = self.edit_descripcion.strip()
        if descripcion and len(descripcion) < 3:
            self.error = "La descripción debe tener al menos 3 caracteres."
            return
        data = {
            "descripcion": descripcion or None,
            "tipo_concepto": None if self.edit_tipo == TIPO_VACIO else self.edit_tipo,
            "extra_factura": self.edit_extra,
        }
        self.guardando = True
        self.error = ""
        yield  # spinner en el botón Guardar
        try:
            await api.update_concepto(auth.token, self.edit_id, data)
        except api.ApiError as exc:
            self.error = exc.detail
            self.guardando = False
            return
        self._reset_edicion()
        yield ConceptosState.load

    # --- Alta --------------------------------------------------------------

    def _reset_nuevo(self):
        """Helper (no event): deja el formulario de alta vacío y cerrado."""
        self.nuevo_abierto = False
        self.nuevo_id_concepto = ""
        self.nuevo_descripcion = ""
        self.nuevo_tipo = TIPO_VACIO
        self.nuevo_extra = False
        self.nuevo_guardando = False
        self.nuevo_error = ""

    @rx.event
    def abrir_nuevo(self):
        """Abre el diálogo de alta con el formulario limpio."""
        self._reset_nuevo()
        self.nuevo_abierto = True

    @rx.event
    def cerrar_nuevo(self):
        self._reset_nuevo()

    @rx.event
    def set_nuevo_abierto(self, value: bool):
        """Sincroniza el ``open`` del diálogo de alta."""
        if value:
            self.nuevo_abierto = True
        else:
            self._reset_nuevo()

    @rx.event
    def set_nuevo_id_concepto(self, value: str):
        self.nuevo_id_concepto = value

    @rx.event
    def set_nuevo_descripcion(self, value: str):
        self.nuevo_descripcion = value

    @rx.event
    def set_nuevo_tipo(self, value: str):
        self.nuevo_tipo = value

    @rx.event
    def set_nuevo_extra(self, value: bool):
        self.nuevo_extra = value

    @rx.event
    async def guardar_nuevo(self):
        """Crea el concepto con ``POST /conceptos`` y recarga la tabla."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.nuevo_error = "Sesión no iniciada."
            return
        id_concepto = self.nuevo_id_concepto.strip()
        if not id_concepto:
            self.nuevo_error = "Ingresá el id de concepto."
            return
        if not 3 <= len(id_concepto) <= 10:
            self.nuevo_error = "El id de concepto debe tener entre 3 y 10 caracteres."
            return
        descripcion = self.nuevo_descripcion.strip()
        if descripcion and len(descripcion) < 3:
            self.nuevo_error = "La descripción debe tener al menos 3 caracteres."
            return
        data = {
            "id_concepto": id_concepto,
            "descripcion": descripcion or None,
            "tipo_concepto": None if self.nuevo_tipo == TIPO_VACIO else self.nuevo_tipo,
            "extra_factura": self.nuevo_extra,
        }
        self.nuevo_guardando = True
        self.nuevo_error = ""
        yield  # spinner en el botón Guardar
        try:
            await api.create_concepto(auth.token, data)
        except api.ApiError as exc:
            # 409: el id_concepto ya existe (detalle del backend).
            self.nuevo_error = exc.detail
            self.nuevo_guardando = False
            return
        self._reset_nuevo()
        yield ConceptosState.load


class PlanesState(rx.State):
    """Listado, alta, edición e inactivación del catálogo de planes.

    El borrado no se usa: un plan se inactiva con ``PUT /planes/{id}``.
    """

    planes: list[dict] = []
    cargando: bool = False
    error: str = ""

    # Filtros de la tabla.
    solo_inactivos: bool = False
    filtro_tipo: str = TIPO_VACIO
    sin_configurar: bool = False
    busqueda: str = ""

    # Orden por columna (click en la cabecera de la tabla).
    sort_col: str = ""
    sort_dir: str = "asc"

    # Paginación.
    pagina: int = 1
    por_pagina: int = 10

    # Diálogo de edición.
    editando: bool = False
    edit_id: int = 0
    edit_descripcion: str = ""
    edit_tipo: str = TIPO_VACIO
    edit_activo: bool = True
    guardando: bool = False

    # Diálogo de alta.
    nuevo_abierto: bool = False
    nuevo_id_plan: str = ""
    nuevo_descripcion: str = ""
    nuevo_tipo: str = TIPO_VACIO
    nuevo_guardando: bool = False
    nuevo_error: str = ""

    @rx.var
    def planes_filtrados(self) -> list[dict]:
        """Aplica los filtros: solo_inactivos, tipo, sin_configurar y búsqueda."""
        resultado = self.planes
        if self.solo_inactivos:
            resultado = [p for p in resultado if not p.get("active")]
        if self.filtro_tipo != TIPO_VACIO:
            resultado = [p for p in resultado if p.get("tipo_plan") == self.filtro_tipo]
        if self.sin_configurar:
            resultado = [
                p
                for p in resultado
                if not (p.get("descripcion") or "").strip() or not p.get("tipo_plan")
            ]
        consulta = self.busqueda.strip().lower()
        if consulta:
            resultado = [
                p
                for p in resultado
                if consulta in (str(p.get("id_plan") or "")).lower()
                or consulta in (str(p.get("descripcion") or "")).lower()
                or consulta in (str(p.get("tipo_plan") or "")).lower()
            ]
        return resultado

    @rx.var
    def planes_ordenados(self) -> list[dict]:
        """Planes filtrados, ordenados por la columna activa."""
        return ordenar_filas(self.planes_filtrados, self.sort_col, self.sort_dir)

    @rx.var
    def total_filtrados(self) -> int:
        return len(self.planes_filtrados)

    @rx.var
    def total_paginas(self) -> int:
        if self.por_pagina <= 0:
            return 1
        return max(1, -(-self.total_filtrados // self.por_pagina))

    @rx.var
    def planes_pagina(self) -> list[dict]:
        """Slice de la página actual sobre los planes filtrados y ordenados."""
        inicio = (self.pagina - 1) * self.por_pagina
        return self.planes_ordenados[inicio : inicio + self.por_pagina]

    @rx.event
    async def load(self):
        """Trae los planes de la API usando el token de ``AuthState``."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            # Sin sesión no se llama a la API (check_auth ya redirige al login).
            self.planes = []
            self.error = ""
            return
        self.cargando = True
        self.error = ""
        yield  # muestra el spinner antes de la llamada HTTP
        try:
            self.planes = await api.list_planes(auth.token)
        except api.ApiError as exc:
            self.planes = []
            self.error = exc.detail
        finally:
            self.cargando = False

    @rx.event
    def set_solo_inactivos(self, value: bool):
        self.solo_inactivos = value
        self.pagina = 1

    @rx.event
    def set_filtro_tipo(self, value: str):
        self.filtro_tipo = value
        self.pagina = 1

    @rx.event
    def set_sin_configurar(self, value: bool):
        self.sin_configurar = value
        self.pagina = 1

    @rx.event
    def set_busqueda(self, value: str):
        self.busqueda = value
        self.pagina = 1

    # --- Paginación ---------------------------------------------------------

    @rx.event
    def pagina_anterior(self):
        """Va a la página anterior (no baja de 1)."""
        if self.pagina <= 1:
            return
        self.pagina -= 1

    @rx.event
    def pagina_siguiente(self):
        """Va a la página siguiente (no pasa ``total_paginas``)."""
        if self.pagina >= self.total_paginas:
            return
        self.pagina += 1

    @rx.event
    async def toggle_activo(self, plan: dict):
        """Invierte ``active`` del plan con un PUT y recarga el listado."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        id_plan = int(plan.get("id") or 0)
        if not id_plan:
            self.error = "No hay plan seleccionado."
            return
        self.error = ""
        yield
        try:
            await api.update_plan(
                auth.token,
                id_plan,
                {"active": not bool(plan.get("active"))},
            )
        except api.ApiError as exc:
            self.error = exc.detail
            return
        yield PlanesState.load

    # --- Orden por columna -------------------------------------------------

    @rx.event
    def set_sort(self, columna: str):
        """Ordena por ``columna``; repetir la misma columna alterna asc/desc."""
        if self.sort_col == columna:
            self.sort_dir = "desc" if self.sort_dir == "asc" else "asc"
        else:
            self.sort_col = columna
            self.sort_dir = "asc"
        self.pagina = 1

    # --- Edición -----------------------------------------------------------

    def _reset_edicion(self):
        """Helper (no event): deja el formulario de edición vacío y cerrado."""
        self.editando = False
        self.edit_id = 0
        self.edit_descripcion = ""
        self.edit_tipo = TIPO_VACIO
        self.edit_activo = True
        self.guardando = False

    @rx.event
    def abrir_edicion(self, plan: dict):
        """Prellena el diálogo con la fila clickeada."""
        self.edit_id = int(plan.get("id") or 0)
        self.edit_descripcion = str(plan.get("descripcion") or "")
        self.edit_tipo = str(plan.get("tipo_plan") or TIPO_VACIO)
        self.edit_activo = bool(plan.get("active"))
        self.editando = True
        self.error = ""

    @rx.event
    def cerrar_edicion(self):
        self._reset_edicion()

    @rx.event
    def set_editando(self, value: bool):
        """Sincroniza el ``open`` del diálogo (incluye cerrar con Escape)."""
        if value:
            self.editando = True
        else:
            self._reset_edicion()

    @rx.event
    def set_edit_descripcion(self, value: str):
        self.edit_descripcion = value

    @rx.event
    def set_edit_tipo(self, value: str):
        self.edit_tipo = value

    @rx.event
    def set_edit_activo(self, value: bool):
        self.edit_activo = value

    @rx.event
    async def guardar_edicion(self):
        """Guarda los cambios con ``PUT /planes/{id}`` y recarga la tabla."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.edit_id:
            self.error = "No hay plan seleccionado para editar."
            return
        descripcion = self.edit_descripcion.strip()
        if len(descripcion) > 50:
            self.error = "La descripción no puede superar los 50 caracteres."
            return
        data = {
            "descripcion": descripcion or None,
            "tipo_plan": None if self.edit_tipo == TIPO_VACIO else self.edit_tipo,
            "active": self.edit_activo,
        }
        self.guardando = True
        self.error = ""
        yield  # spinner en el botón Guardar
        try:
            await api.update_plan(auth.token, self.edit_id, data)
        except api.ApiError as exc:
            self.error = exc.detail
            self.guardando = False
            return
        self._reset_edicion()
        yield PlanesState.load

    # --- Alta --------------------------------------------------------------

    def _reset_nuevo(self):
        """Helper (no event): deja el formulario de alta vacío y cerrado."""
        self.nuevo_abierto = False
        self.nuevo_id_plan = ""
        self.nuevo_descripcion = ""
        self.nuevo_tipo = TIPO_VACIO
        self.nuevo_guardando = False
        self.nuevo_error = ""

    @rx.event
    def abrir_nuevo(self):
        """Abre el diálogo de alta con el formulario limpio."""
        self._reset_nuevo()
        self.nuevo_abierto = True

    @rx.event
    def cerrar_nuevo(self):
        self._reset_nuevo()

    @rx.event
    def set_nuevo_abierto(self, value: bool):
        """Sincroniza el ``open`` del diálogo de alta."""
        if value:
            self.nuevo_abierto = True
        else:
            self._reset_nuevo()

    @rx.event
    def set_nuevo_id_plan(self, value: str):
        self.nuevo_id_plan = value

    @rx.event
    def set_nuevo_descripcion(self, value: str):
        self.nuevo_descripcion = value

    @rx.event
    def set_nuevo_tipo(self, value: str):
        self.nuevo_tipo = value

    @rx.event
    async def guardar_nuevo(self):
        """Crea el plan con ``POST /planes`` y recarga la tabla."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.nuevo_error = "Sesión no iniciada."
            return
        id_plan = self.nuevo_id_plan.strip()
        if not id_plan:
            self.nuevo_error = "Ingresá el id del plan."
            return
        if not 3 <= len(id_plan) <= 10:
            self.nuevo_error = "El id del plan debe tener entre 3 y 10 caracteres."
            return
        descripcion = self.nuevo_descripcion.strip()
        if len(descripcion) > 50:
            self.nuevo_error = "La descripción no puede superar los 50 caracteres."
            return
        data = {
            "id_plan": id_plan,
            "descripcion": descripcion or None,
            "tipo_plan": None if self.nuevo_tipo == TIPO_VACIO else self.nuevo_tipo,
        }
        self.nuevo_guardando = True
        self.nuevo_error = ""
        yield  # spinner en el botón Guardar
        try:
            await api.create_plan(auth.token, data)
        except api.ApiError as exc:
            # 409: el id_plan ya existe (detalle del backend).
            self.nuevo_error = exc.detail
            self.nuevo_guardando = False
            return
        self._reset_nuevo()
        yield PlanesState.load


class CobranzasState(rx.State):
    """Listado, alta y edición del catálogo de cobranzas.

    La API no expone DELETE de cobranzas, así que la UI no tiene borrar; el
    filtro es un buscador de texto por código o descripción.
    """

    cobranzas: list[dict] = []
    cargando: bool = False
    error: str = ""

    # Buscador (filtra cod_cobranza y cobranza, case-insensitive).
    busqueda: str = ""

    # Orden por columna (click en la cabecera de la tabla).
    sort_col: str = ""
    sort_dir: str = "asc"

    # Paginación.
    pagina: int = 1
    por_pagina: int = 10

    # Diálogo de edición (solo descripción).
    editando: bool = False
    edit_id: int = 0
    edit_cod_cobranza: str = ""
    edit_descripcion: str = ""
    guardando: bool = False

    # Detalle del diálogo de edición: líneas (por periodo) o equipos/cuotas.
    detalle_vista: str = DETALLE_VISTA_LINEAS
    detalle_subvista: str = DETALLE_SUBVISTA_EQUIPOS
    detalle_ciclos: list[dict] = []
    detalle_periodo_id: int = 0
    detalle_lineas: list[dict] = []
    detalle_equipos: list[dict] = []
    detalle_cuotas: list[dict] = []
    detalle_cargando: bool = False
    detalle_error: str = ""
    detalle_pagina: int = 1
    detalle_por_pagina: int = 10
    # Un solo orden compartido por las 3 tablas del detalle (líneas, equipos y
    # cuotas comparten la paginación).
    detalle_sort_col: str = ""
    detalle_sort_dir: str = "asc"

    # Diálogo de alta.
    nuevo_abierto: bool = False
    nuevo_cod_cobranza: str = ""
    nuevo_descripcion: str = ""
    nuevo_guardando: bool = False
    nuevo_error: str = ""

    @rx.var
    def cobranzas_filtradas(self) -> list[dict]:
        """Filas a mostrar: substring case-insensitive de código o nombre."""
        termino = self.busqueda.strip().lower()
        if not termino:
            return self.cobranzas
        return [
            c
            for c in self.cobranzas
            if termino in str(c.get("cod_cobranza") or "").lower()
            or termino in str(c.get("cobranza") or "").lower()
        ]

    @rx.var
    def cobranzas_ordenadas(self) -> list[dict]:
        """Cobranzas filtradas, ordenadas por la columna activa."""
        return ordenar_filas(self.cobranzas_filtradas, self.sort_col, self.sort_dir)

    @rx.var
    def total_filtradas(self) -> int:
        return len(self.cobranzas_filtradas)

    @rx.var
    def total_paginas(self) -> int:
        if self.por_pagina <= 0:
            return 1
        return max(1, -(-self.total_filtradas // self.por_pagina))

    @rx.var
    def cobranzas_pagina(self) -> list[dict]:
        """Slice de la página actual sobre las cobranzas filtradas y ordenadas."""
        inicio = (self.pagina - 1) * self.por_pagina
        return self.cobranzas_ordenadas[inicio : inicio + self.por_pagina]

    @rx.var
    def detalle_periodo_opciones(self) -> list[dict]:
        """Opciones del combo de periodos (descendente, más reciente primero)."""
        return _opciones_ciclos(self.detalle_ciclos)

    @rx.var
    def detalle_lineas_ordenadas(self) -> list[dict]:
        """Líneas RAW (montos numéricos) ordenadas antes de formatear."""
        return ordenar_filas(
            self.detalle_lineas, self.detalle_sort_col, self.detalle_sort_dir
        )

    @rx.var
    def detalle_lineas_filas(self) -> list[dict]:
        """Filas de la tabla de líneas con los montos ya formateados."""
        return [
            {
                "nro_linea": str(linea.get("nro_linea") or "—"),
                "condicion": str(linea.get("condicion") or "—"),
                "propietario": str(linea.get("propietario") or "—"),
                "usuario": str(linea.get("usuario") or "—"),
                "ciclo": str(linea.get("ciclo") or "—"),
                "neto": _formatear_monto(linea.get("neto")),
                "impuestos": _formatear_monto(linea.get("impuestos")),
                "bruto": _formatear_monto(linea.get("bruto")),
            }
            for linea in self.detalle_lineas_ordenadas
        ]

    @rx.var
    def detalle_equipos_ordenados(self) -> list[dict]:
        """Equipos RAW (valor bruto numérico) ordenados antes de formatear."""
        return ordenar_filas(
            self.detalle_equipos, self.detalle_sort_col, self.detalle_sort_dir
        )

    @rx.var
    def detalle_equipos_filas(self) -> list[dict]:
        """Filas de la tabla de equipos con el valor bruto ya formateado.

        ``equipo_id`` va crudo (no se muestra como columna): es la clave del
        link form→form que abre el equipo en su página.
        """
        return [
            {
                "equipo_id": int(equipo.get("equipo_id") or 0),
                "nro_linea": str(equipo.get("nro_linea") or "—"),
                "descripcion": str(equipo.get("descripcion") or "—"),
                "condicion": str(equipo.get("condicion") or "—"),
                "cant_cuotas": (
                    str(equipo.get("cant_cuotas")) if equipo.get("cant_cuotas") else "—"
                ),
                "primera_cuota": str(equipo.get("primera_cuota") or "—"),
                "valor_bruto": _formatear_monto(equipo.get("valor_bruto")),
            }
            for equipo in self.detalle_equipos_ordenados
        ]

    @rx.var
    def detalle_cuotas_ordenadas(self) -> list[dict]:
        """Cuotas RAW ordenadas por la columna activa (antes de formatear).

        La columna "Cuota" se ordena por ``nro_cuota`` (numérico), no por el
        rótulo formateado ``N de TOTAL``.
        """
        return ordenar_filas(
            self.detalle_cuotas, self.detalle_sort_col, self.detalle_sort_dir
        )

    @rx.var
    def detalle_cuotas_filas(self) -> list[dict]:
        """Filas de cuotas con el rótulo ``nro_cuota de cant_cuotas``."""
        return [
            {
                "cuota": (
                    f"{cuota.get('nro_cuota')} de {cuota.get('cant_cuotas')}"
                    if cuota.get("cant_cuotas")
                    else str(cuota.get("nro_cuota") or "—")
                ),
                "ciclo": str(cuota.get("ciclo") or "—"),
                "descripcion": str(cuota.get("descripcion") or "—"),
                "nro_linea": str(cuota.get("nro_linea") or "—"),
                "condicion": str(cuota.get("condicion") or "—"),
                "bruto": _formatear_monto(cuota.get("bruto")),
            }
            for cuota in self.detalle_cuotas_ordenadas
        ]

    @rx.var
    def detalle_filas_actuales(self) -> list[dict]:
        """Filas formateadas de la vista activa (sin paginar)."""
        if self.detalle_vista == DETALLE_VISTA_LINEAS:
            return self.detalle_lineas_filas
        if self.detalle_subvista == DETALLE_SUBVISTA_EQUIPOS:
            return self.detalle_equipos_filas
        return self.detalle_cuotas_filas

    @rx.var
    def detalle_total_paginas(self) -> int:
        if self.detalle_por_pagina <= 0:
            return 1
        return max(1, -(-len(self.detalle_filas_actuales) // self.detalle_por_pagina))

    @rx.var
    def detalle_filas_pagina(self) -> list[dict]:
        """Slice de la página actual sobre las filas de la vista activa."""
        inicio = (self.detalle_pagina - 1) * self.detalle_por_pagina
        return self.detalle_filas_actuales[inicio : inicio + self.detalle_por_pagina]

    @rx.event
    async def load(self):
        """Trae las cobranzas de la API usando el token de ``AuthState``."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            # Sin sesión no se llama a la API (check_auth ya redirige al login).
            self.cobranzas = []
            self.error = ""
            return
        self.cargando = True
        self.error = ""
        yield  # muestra el spinner antes de la llamada HTTP
        try:
            self.cobranzas = await api.list_cobranzas(auth.token)
        except api.ApiError as exc:
            self.cobranzas = []
            self.error = exc.detail
        finally:
            self.cargando = False

    @rx.event
    def set_busqueda(self, value: str):
        self.busqueda = value
        self.pagina = 1

    # --- Paginación ---------------------------------------------------------

    @rx.event
    def pagina_anterior(self):
        """Va a la página anterior (no baja de 1)."""
        if self.pagina <= 1:
            return
        self.pagina -= 1

    @rx.event
    def pagina_siguiente(self):
        """Va a la página siguiente (no pasa ``total_paginas``)."""
        if self.pagina >= self.total_paginas:
            return
        self.pagina += 1

    @rx.event
    def set_sort(self, columna: str):
        """Ordena por ``columna``; repetir la misma columna alterna asc/desc."""
        if self.sort_col == columna:
            self.sort_dir = "desc" if self.sort_dir == "asc" else "asc"
        else:
            self.sort_col = columna
            self.sort_dir = "asc"
        self.pagina = 1

    # --- Edición -----------------------------------------------------------

    def _reset_detalle(self):
        """Helper (no event): limpia el detalle y vuelve a Líneas/Equipos."""
        self.edit_cod_cobranza = ""
        self.detalle_vista = DETALLE_VISTA_LINEAS
        self.detalle_subvista = DETALLE_SUBVISTA_EQUIPOS
        self.detalle_ciclos = []
        self.detalle_periodo_id = 0
        self.detalle_lineas = []
        self.detalle_equipos = []
        self.detalle_cuotas = []
        self.detalle_error = ""
        self.detalle_pagina = 1
        self.detalle_sort_col = ""
        self.detalle_sort_dir = "asc"

    def _reset_edicion(self):
        """Helper (no event): deja el formulario de edición vacío y cerrado."""
        self.editando = False
        self.edit_id = 0
        self.edit_descripcion = ""
        self.guardando = False
        self._reset_detalle()

    @rx.event
    def abrir_edicion(self, cobranza: dict):
        """Prellena el diálogo con la fila clickeada y carga su detalle."""
        self._reset_detalle()
        self.edit_id = int(cobranza.get("id") or 0)
        self.edit_cod_cobranza = str(cobranza.get("cod_cobranza") or "")
        self.edit_descripcion = str(cobranza.get("cobranza") or "")
        self.editando = True
        self.error = ""
        return CobranzasState.cargar_detalle

    @rx.event
    def cerrar_edicion(self):
        self._reset_edicion()

    @rx.event
    def set_editando(self, value: bool):
        """Sincroniza el ``open`` del diálogo (incluye cerrar con Escape)."""
        if value:
            self.editando = True
        else:
            self._reset_edicion()

    @rx.event
    def set_edit_descripcion(self, value: str):
        self.edit_descripcion = value

    # --- Detalle (líneas / equipos / cuotas) -------------------------------

    async def _cargar_ciclos_detalle(self, token: str):
        """Helper (no event): trae los periodos ordenados y elige el más reciente."""
        try:
            data = await api.list_ciclos(token, 1, 100)
        except api.ApiError as exc:
            self.detalle_ciclos = []
            self.detalle_periodo_id = 0
            self.detalle_error = exc.detail
            return
        ciclos = data.get("items") or []
        self.detalle_ciclos = ciclos
        if ciclos:
            mas_reciente = max(ciclos, key=lambda c: int(c.get("anio_mes") or 0))
            self.detalle_periodo_id = int(mas_reciente.get("id") or 0)
        else:
            self.detalle_periodo_id = 0

    async def _cargar_detalle(self, token: str):
        """Helper (no event): carga la tabla de la vista (y sub-vista) actual."""
        cod_cobranza = self.edit_cod_cobranza
        vista = (
            DETALLE_VISTA_LINEAS
            if self.detalle_vista == DETALLE_VISTA_LINEAS
            else self.detalle_subvista
        )
        self.detalle_lineas = []
        self.detalle_equipos = []
        self.detalle_cuotas = []
        if not cod_cobranza:
            return
        try:
            if vista == DETALLE_VISTA_LINEAS:
                if self.detalle_periodo_id:
                    self.detalle_lineas = await api.list_cobranza_lineas(
                        token, cod_cobranza, self.detalle_periodo_id
                    )
            elif vista == DETALLE_SUBVISTA_EQUIPOS:
                self.detalle_equipos = await api.list_cobranza_equipos(
                    token, cod_cobranza
                )
            else:
                self.detalle_cuotas = await api.list_cobranza_cuotas(
                    token, cod_cobranza
                )
        except api.ApiError as exc:
            self.detalle_lineas = []
            self.detalle_equipos = []
            self.detalle_cuotas = []
            self.detalle_error = exc.detail

    @rx.event
    async def cargar_detalle(self):
        """Carga los periodos (una vez) y la tabla de la vista actual."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            # Sin sesión no se llama a la API (check_auth ya redirige al login).
            self.detalle_ciclos = []
            self.detalle_periodo_id = 0
            self.detalle_lineas = []
            self.detalle_equipos = []
            self.detalle_cuotas = []
            self.detalle_error = ""
            return
        self.detalle_cargando = True
        self.detalle_error = ""
        yield  # muestra el spinner antes de las llamadas HTTP
        try:
            if not self.detalle_ciclos:
                await self._cargar_ciclos_detalle(auth.token)
            await self._cargar_detalle(auth.token)
        finally:
            self.detalle_cargando = False

    @rx.event
    def set_detalle_vista(self, value: str):
        """Cambia Líneas/Equipos y recarga la tabla de esa vista."""
        self.detalle_vista = value
        self.detalle_pagina = 1
        self.detalle_sort_col = ""
        self.detalle_sort_dir = "asc"
        return CobranzasState.cargar_detalle

    @rx.event
    def set_detalle_subvista(self, value: str):
        """Cambia Equipos/Cuotas y recarga la tabla de esa sub-vista."""
        self.detalle_subvista = value
        self.detalle_pagina = 1
        self.detalle_sort_col = ""
        self.detalle_sort_dir = "asc"
        return CobranzasState.cargar_detalle

    @rx.event
    def seleccionar_periodo(self, valor: str):
        """Cambia el periodo de la tabla de líneas y la recarga."""
        self.detalle_periodo_id = int(valor or 0)
        self.detalle_pagina = 1
        self.detalle_sort_col = ""
        self.detalle_sort_dir = "asc"
        return CobranzasState.cargar_detalle

    # --- Orden del detalle -------------------------------------------------

    @rx.event
    def set_detalle_sort(self, columna: str):
        """Ordena el detalle por ``columna``; repetir alterna asc/desc."""
        if self.detalle_sort_col == columna:
            self.detalle_sort_dir = "desc" if self.detalle_sort_dir == "asc" else "asc"
        else:
            self.detalle_sort_col = columna
            self.detalle_sort_dir = "asc"
        self.detalle_pagina = 1

    @rx.event
    def detalle_pagina_anterior(self):
        """Va a la página anterior de la tabla de detalle."""
        if self.detalle_pagina <= 1:
            return
        self.detalle_pagina -= 1

    @rx.event
    def detalle_pagina_siguiente(self):
        """Va a la página siguiente de la tabla de detalle."""
        if self.detalle_pagina >= self.detalle_total_paginas:
            return
        self.detalle_pagina += 1

    @rx.event
    async def guardar_edicion(self):
        """Guarda la descripción con ``PUT /cobranzas/{id}`` y recarga."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.edit_id:
            self.error = "No hay cobranza seleccionada para editar."
            return
        descripcion = self.edit_descripcion.strip()
        if len(descripcion) < 3:
            self.error = "La descripción debe tener al menos 3 caracteres."
            return
        if len(descripcion) > 120:
            self.error = "La descripción no puede superar los 120 caracteres."
            return
        self.guardando = True
        self.error = ""
        yield  # spinner en el botón Guardar
        try:
            await api.update_cobranza(
                auth.token, self.edit_id, {"descripcion": descripcion}
            )
        except api.ApiError as exc:
            self.error = exc.detail
            self.guardando = False
            return
        self._reset_edicion()
        yield CobranzasState.load

    # --- Alta --------------------------------------------------------------

    def _reset_nuevo(self):
        """Helper (no event): deja el formulario de alta vacío y cerrado."""
        self.nuevo_abierto = False
        self.nuevo_cod_cobranza = ""
        self.nuevo_descripcion = ""
        self.nuevo_guardando = False
        self.nuevo_error = ""

    @rx.event
    def abrir_nuevo(self):
        """Abre el diálogo de alta con el formulario limpio."""
        self._reset_nuevo()
        self.nuevo_abierto = True

    @rx.event
    def cerrar_nuevo(self):
        self._reset_nuevo()

    @rx.event
    def set_nuevo_abierto(self, value: bool):
        """Sincroniza el ``open`` del diálogo de alta."""
        if value:
            self.nuevo_abierto = True
        else:
            self._reset_nuevo()

    @rx.event
    def set_nuevo_cod_cobranza(self, value: str):
        self.nuevo_cod_cobranza = value

    @rx.event
    def set_nuevo_descripcion(self, value: str):
        self.nuevo_descripcion = value

    @rx.event
    async def guardar_nuevo(self):
        """Crea la cobranza con ``POST /cobranzas`` y recarga la tabla."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.nuevo_error = "Sesión no iniciada."
            return
        cod_cobranza = self.nuevo_cod_cobranza.strip()
        if not cod_cobranza:
            self.nuevo_error = "Ingresá el código de cobranza."
            return
        if not 3 <= len(cod_cobranza) <= 12:
            self.nuevo_error = (
                "El código de cobranza debe tener entre 3 y 12 caracteres."
            )
            return
        descripcion = self.nuevo_descripcion.strip()
        if len(descripcion) < 3:
            self.nuevo_error = "La descripción debe tener al menos 3 caracteres."
            return
        if len(descripcion) > 120:
            self.nuevo_error = "La descripción no puede superar los 120 caracteres."
            return
        data = {"cod_cobranza": cod_cobranza, "descripcion": descripcion}
        self.nuevo_guardando = True
        self.nuevo_error = ""
        yield  # spinner en el botón Guardar
        try:
            await api.create_cobranza(auth.token, data)
        except api.ApiError as exc:
            # 409: el cod_cobranza ya existe (detalle del backend).
            self.nuevo_error = exc.detail
            self.nuevo_guardando = False
            return
        self._reset_nuevo()
        yield CobranzasState.load


class LineasState(rx.State):
    """Listado, alta, edición e inactivación del catálogo de líneas.

    El borrado no se usa (se inactiva con ``PUT /lineas/{id}``). La edición no
    toca ``nro_linea`` ni ``suspendida``, que no están en ``LineaEdit``.
    """

    lineas: list[dict] = []
    cargando: bool = False
    error: str = ""

    # Cobranzas para el select del formulario (si falla, queda vacío).
    cobranzas_opciones: list[dict] = []

    # Filtros de la tabla.
    solo_inactivas: bool = False
    busqueda: str = ""
    filtro_condicion: str = TIPO_VACIO
    cobranzas_filtro: list[str] = []
    cobranza_busqueda: str = ""

    # Orden por columna (click en la cabecera de la tabla).
    sort_col: str = ""
    sort_dir: str = "asc"

    # Paginación.
    pagina: int = 1
    por_pagina: int = 10

    # Diálogo de edición (sin nro_linea ni suspendida).
    editando: bool = False
    edit_id: int = 0
    edit_cobranza: str = TIPO_VACIO
    # Buscador de cobranza de la edición (popover + filtro al tipear; única opción).
    edit_cobranza_busqueda: str = ""
    edit_cobranza_combo_abierto: bool = False
    edit_condicion: str = TIPO_VACIO
    edit_propietario: str = ""
    edit_usuario: str = ""
    edit_obs: str = ""
    edit_active: bool = True
    guardando: bool = False

    # Equipos de la línea en el diálogo de edición (tabla de detalle).
    edit_nro_linea: str = ""
    equipos: list[dict] = []
    equipos_pagina: int = 1
    equipos_por_pagina: int = 10
    equipos_cargando: bool = False
    equipos_error: str = ""
    equipos_sort_col: str = ""
    equipos_sort_dir: str = "asc"

    # Detalle del diálogo de edición: vista equipos/consumos y, dentro de
    # consumos, agrupación por línea (resumen) o por concepto (detalle).
    detalle_vista: str = LINEA_DETALLE_EQUIPOS
    consumos_subvista: str = CONSUMOS_SUBVISTA_POR_LINEA
    consumos_ciclos: list[dict] = []
    consumos_ciclo_id: int = 0
    consumos_resumen: list[dict] = []
    consumos_detalle: list[dict] = []
    consumos_pagina: int = 1
    consumos_por_pagina: int = 10
    consumos_cargando: bool = False
    consumos_error: str = ""
    consumos_sort_col: str = ""
    consumos_sort_dir: str = "asc"

    # Diálogo de alta.
    nuevo_abierto: bool = False
    nuevo_nro_linea: str = ""
    nuevo_cobranza: str = TIPO_VACIO
    # Buscador de cobranza del alta (popover + filtro al tipear; única opción).
    nuevo_cobranza_busqueda: str = ""
    nuevo_cobranza_combo_abierto: bool = False
    nuevo_condicion: str = TIPO_VACIO
    nuevo_propietario: str = ""
    nuevo_usuario: str = ""
    nuevo_obs: str = ""
    nuevo_suspendida: bool = False
    nuevo_active: bool = True
    nuevo_guardando: bool = False
    nuevo_error: str = ""

    @rx.var
    def lineas_filtradas(self) -> list[dict]:
        """Aplica los filtros y aplana el código de cobranza para la tabla."""
        filas = self.lineas
        if self.solo_inactivas:
            filas = [linea for linea in filas if not linea.get("active")]
        if self.filtro_condicion != TIPO_VACIO:
            filas = [
                linea
                for linea in filas
                if linea.get("condicion") == self.filtro_condicion
            ]
        if self.cobranzas_filtro:
            seleccion = set(self.cobranzas_filtro)
            filas = [
                linea
                for linea in filas
                if str((linea.get("cobranza") or {}).get("id") or "") in seleccion
            ]
        consulta = self.busqueda.strip().lower()
        if consulta:
            filas = [
                linea
                for linea in filas
                if consulta in str(linea.get("nro_linea") or "").lower()
                or consulta
                in str((linea.get("cobranza") or {}).get("cod_cobranza") or "").lower()
                or consulta
                in str((linea.get("cobranza") or {}).get("cobranza") or "").lower()
                or consulta in str(linea.get("condicion") or "").lower()
                or consulta in str(linea.get("propietario") or "").lower()
                or consulta in str(linea.get("usuario") or "").lower()
            ]
        return [
            {
                **linea,
                "cobranza_codigo": (linea.get("cobranza") or {}).get("cod_cobranza")
                or "",
            }
            for linea in filas
        ]

    @rx.var
    def lineas_ordenadas(self) -> list[dict]:
        """Líneas filtradas, ordenadas por la columna activa."""
        return ordenar_filas(self.lineas_filtradas, self.sort_col, self.sort_dir)

    @rx.var
    def cobranza_filtro_opciones(self) -> list[dict]:
        """Opciones del combo de cobranza, acotadas por la búsqueda interna."""
        termino = self.cobranza_busqueda.strip().lower()
        if not termino:
            return self.cobranza_opciones_select
        return [
            c for c in self.cobranza_opciones_select if termino in c["label"].lower()
        ]

    @rx.var
    def cobranza_filtro_resumen(self) -> str:
        """Texto del trigger del combo: cuántas cobranzas hay seleccionadas."""
        if not self.cobranzas_filtro:
            return "Cobranzas (todas)"
        return f"Cobranzas ({len(self.cobranzas_filtro)})"

    @rx.var
    def total_filtradas(self) -> int:
        return len(self.lineas_filtradas)

    @rx.var
    def total_paginas(self) -> int:
        if self.por_pagina <= 0:
            return 1
        return max(1, -(-self.total_filtradas // self.por_pagina))

    @rx.var
    def lineas_pagina(self) -> list[dict]:
        """Slice de la página actual sobre las líneas filtradas y ordenadas."""
        inicio = (self.pagina - 1) * self.por_pagina
        return self.lineas_ordenadas[inicio : inicio + self.por_pagina]

    @rx.var
    def equipos_ordenados(self) -> list[dict]:
        """Equipos RAW (valor bruto numérico) ordenados antes de formatear."""
        return ordenar_filas(self.equipos, self.equipos_sort_col, self.equipos_sort_dir)

    @rx.var
    def equipos_filas(self) -> list[dict]:
        """Filas de la tabla de equipos con el valor bruto ya formateado."""
        return [
            {
                "nro_linea": str(equipo.get("nro_linea") or "—"),
                "descripcion": str(equipo.get("descripcion") or "—"),
                "condicion": str(equipo.get("condicion") or "—"),
                "cant_cuotas": (
                    str(equipo.get("cant_cuotas")) if equipo.get("cant_cuotas") else "—"
                ),
                "primera_cuota": str(equipo.get("primera_cuota") or "—"),
                "valor_bruto": _formatear_monto(equipo.get("valor_bruto")),
            }
            for equipo in self.equipos_ordenados
        ]

    @rx.var
    def equipos_total_paginas(self) -> int:
        if self.equipos_por_pagina <= 0:
            return 1
        return max(1, -(-len(self.equipos_filas) // self.equipos_por_pagina))

    @rx.var
    def equipos_filas_pagina(self) -> list[dict]:
        """Slice de la página actual sobre las filas de equipos."""
        inicio = (self.equipos_pagina - 1) * self.equipos_por_pagina
        return self.equipos_filas[inicio : inicio + self.equipos_por_pagina]

    @rx.var
    def consumos_ciclo_opciones(self) -> list[dict]:
        """Opciones del combo de ciclos: "Todos" + ciclos descendentes."""
        return _opciones_ciclos(self.consumos_ciclos, con_todos=True)

    @rx.var
    def consumos_resumen_ordenados(self) -> list[dict]:
        """Consumo consolidado RAW ordenado antes de formatear los montos."""
        return ordenar_filas(
            self.consumos_resumen, self.consumos_sort_col, self.consumos_sort_dir
        )

    @rx.var
    def consumos_resumen_filas(self) -> list[dict]:
        """Filas del consumo consolidado por línea, con montos formateados."""
        return [
            {
                "ciclo": str(consumo.get("ciclo") or "—"),
                "id_plan": str(consumo.get("id_plan") or "—"),
                "plan": str(consumo.get("plan") or "—"),
                "neto": _formatear_monto(consumo.get("neto")),
                "impuestos": _formatear_monto(consumo.get("impuestos")),
                "bruto": _formatear_monto(consumo.get("bruto")),
            }
            for consumo in self.consumos_resumen_ordenados
        ]

    @rx.var
    def consumos_detalle_ordenados(self) -> list[dict]:
        """Consumo por concepto RAW ordenado antes de formatear los montos."""
        return ordenar_filas(
            self.consumos_detalle, self.consumos_sort_col, self.consumos_sort_dir
        )

    @rx.var
    def consumos_detalle_filas(self) -> list[dict]:
        """Filas del consumo desglosado por concepto, con montos formateados."""
        return [
            {
                "ciclo": str(consumo.get("ciclo") or "—"),
                "id_plan": str(consumo.get("id_plan") or "—"),
                "plan": str(consumo.get("plan") or "—"),
                "id_concepto": str(consumo.get("id_concepto") or "—"),
                "concepto": str(consumo.get("concepto") or "—"),
                "neto": _formatear_monto(consumo.get("neto")),
                "impuestos": _formatear_monto(consumo.get("impuestos")),
                "bruto": _formatear_monto(consumo.get("bruto")),
            }
            for consumo in self.consumos_detalle_ordenados
        ]

    @rx.var
    def consumos_filas_actuales(self) -> list[dict]:
        """Filas formateadas de la sub-vista activa (sin paginar)."""
        if self.consumos_subvista == CONSUMOS_SUBVISTA_POR_CONCEPTO:
            return self.consumos_detalle_filas
        return self.consumos_resumen_filas

    @rx.var
    def consumos_total_paginas(self) -> int:
        if self.consumos_por_pagina <= 0:
            return 1
        return max(1, -(-len(self.consumos_filas_actuales) // self.consumos_por_pagina))

    @rx.var
    def consumos_filas_pagina(self) -> list[dict]:
        """Slice de la página actual sobre las filas de la sub-vista activa."""
        inicio = (self.consumos_pagina - 1) * self.consumos_por_pagina
        return self.consumos_filas_actuales[inicio : inicio + self.consumos_por_pagina]

    @rx.var
    def cobranza_opciones_select(self) -> list[dict]:
        """Opciones del select de cobranza: value = id (str), label legible."""
        return [
            {
                "value": str(c.get("id")),
                "label": f"{c.get('cod_cobranza') or ''} — {c.get('cobranza') or ''}",
            }
            for c in self.cobranzas_opciones
        ]

    @rx.var
    def nuevo_cobranza_opciones(self) -> list[dict]:
        """Opciones del buscador de cobranza del alta, filtradas al tipear."""
        termino = self.nuevo_cobranza_busqueda.strip().lower()
        if not termino:
            return self.cobranza_opciones_select
        return [
            c for c in self.cobranza_opciones_select if termino in c["label"].lower()
        ]

    @rx.var
    def edit_cobranza_opciones(self) -> list[dict]:
        """Opciones del buscador de cobranza de la edición, filtradas al tipear."""
        termino = self.edit_cobranza_busqueda.strip().lower()
        if not termino:
            return self.cobranza_opciones_select
        return [
            c for c in self.cobranza_opciones_select if termino in c["label"].lower()
        ]

    @rx.var
    def nuevo_cobranza_etiqueta(self) -> str:
        """Label de la cobranza elegida en el alta (texto del trigger)."""
        return self._etiqueta_cobranza(self.nuevo_cobranza)

    @rx.var
    def edit_cobranza_etiqueta(self) -> str:
        """Label de la cobranza elegida en la edición (texto del trigger)."""
        return self._etiqueta_cobranza(self.edit_cobranza)

    def _etiqueta_cobranza(self, valor: str) -> str:
        """Label legible de un id de cobranza, o "" si no hay selección."""
        if valor == TIPO_VACIO:
            return ""
        for opcion in self.cobranza_opciones_select:
            if opcion["value"] == valor:
                return opcion["label"]
        return ""

    def _nro_linea_de_url(self) -> str:
        """Helper (no event): nro_linea pedido por query param de la URL.

        Igual que ``CicloDetalleState._ciclo_id_de_url``: el cliente manda los
        params en ``router_data.query``, que Reflex deja en
        ``rx_router_page.params``. Devuelve ``""`` si no viene el param.
        """
        params = getattr(self.rx_router_page, "params", None) or {}
        return str(params.get("nro_linea", "")).strip()

    def _reset_filtros(self):
        """Helper (no event): deja los filtros de la tabla en sus valores
        iniciales para que la línea pedida por URL quede visible."""
        self.solo_inactivas = False
        self.busqueda = ""
        self.filtro_condicion = TIPO_VACIO
        self.cobranzas_filtro = []
        self.cobranza_busqueda = ""

    @rx.event
    def abrir_desde_url(self):
        """Apertura form→form: lee ``?nro_linea=`` de la URL, deja la tabla
        filtrada a esa línea y abre su diálogo de edición.

        Va registrado como ``on_load`` (después de ``load``), así corre una
        sola vez por navegación y no se re-dispara cuando ``load`` se
        re-invoca desde otros handlers (p. ej. ``toggle_activo``).
        """
        nro_linea = self._nro_linea_de_url()
        if not nro_linea:
            return
        fila = next(
            (
                linea
                for linea in self.lineas
                if str(linea.get("nro_linea") or "") == nro_linea
            ),
            None,
        )
        if fila is None:
            # Sin error si no hay datos: pudo ser un load sin sesión.
            if self.lineas:
                self.error = f"No se encontró la línea {nro_linea}."
            return
        self._reset_filtros()
        self.busqueda = nro_linea
        self.pagina = 1
        yield self.abrir_edicion(fila)

    @rx.event
    async def load(self):
        """Trae líneas y (para el select) cobranzas usando el token de AuthState."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            # Sin sesión no se llama a la API (check_auth ya redirige al login).
            self.lineas = []
            self.cobranzas_opciones = []
            self.error = ""
            return
        self.cargando = True
        self.error = ""
        yield  # muestra el spinner antes de la llamada HTTP
        try:
            self.lineas = await api.list_lineas(auth.token)
        except api.ApiError as exc:
            self.lineas = []
            self.error = exc.detail
        try:
            self.cobranzas_opciones = await api.list_cobranzas(auth.token)
        except api.ApiError:
            # El select queda vacío, pero el listado de líneas se mantiene.
            self.cobranzas_opciones = []
        self.cargando = False

    @rx.event
    def set_solo_inactivas(self, value: bool):
        self.solo_inactivas = value
        self.pagina = 1

    @rx.event
    def set_busqueda(self, value: str):
        self.busqueda = value
        self.pagina = 1

    @rx.event
    def set_filtro_condicion(self, value: str):
        self.filtro_condicion = value
        self.pagina = 1

    @rx.event
    def set_cobranza_busqueda(self, value: str):
        self.cobranza_busqueda = value

    @rx.event
    def toggle_cobranza_filtro(self, value: str, checked: bool):
        """Agrega o quita una cobranza de la selección múltiple."""
        if checked:
            if value not in self.cobranzas_filtro:
                self.cobranzas_filtro = [*self.cobranzas_filtro, value]
        else:
            self.cobranzas_filtro = [v for v in self.cobranzas_filtro if v != value]
        self.pagina = 1

    @rx.event
    def limpiar_cobranzas_filtro(self):
        self.cobranzas_filtro = []
        self.cobranza_busqueda = ""
        self.pagina = 1

    @rx.event
    def set_sort(self, columna: str):
        """Ordena por ``columna``; repetir la misma columna alterna asc/desc."""
        if self.sort_col == columna:
            self.sort_dir = "desc" if self.sort_dir == "asc" else "asc"
        else:
            self.sort_col = columna
            self.sort_dir = "asc"
        self.pagina = 1

    # --- Paginación ---------------------------------------------------------

    @rx.event
    def pagina_anterior(self):
        """Va a la página anterior (no baja de 1)."""
        if self.pagina <= 1:
            return
        self.pagina -= 1

    @rx.event
    def pagina_siguiente(self):
        """Va a la página siguiente (no pasa ``total_paginas``)."""
        if self.pagina >= self.total_paginas:
            return
        self.pagina += 1

    @rx.event
    async def toggle_activo(self, linea: dict):
        """Invierte ``active`` de la línea con un PUT y recarga el listado."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        id_linea = int(linea.get("id") or 0)
        if not id_linea:
            self.error = "No hay línea seleccionada."
            return
        self.error = ""
        yield
        try:
            await api.update_linea(
                auth.token,
                id_linea,
                {"active": not bool(linea.get("active"))},
            )
        except api.ApiError as exc:
            self.error = exc.detail
            return
        yield LineasState.load

    # --- Edición -----------------------------------------------------------

    def _reset_consumos(self):
        """Helper (no event): vuelve a Equipos y limpia el detalle de consumos."""
        self.detalle_vista = LINEA_DETALLE_EQUIPOS
        self.consumos_subvista = CONSUMOS_SUBVISTA_POR_LINEA
        self.consumos_ciclos = []
        self.consumos_ciclo_id = 0
        self.consumos_resumen = []
        self.consumos_detalle = []
        self.consumos_pagina = 1
        self.consumos_sort_col = ""
        self.consumos_sort_dir = "asc"
        self.consumos_cargando = False
        self.consumos_error = ""

    def _reset_edicion(self):
        """Helper (no event): deja el formulario de edición vacío y cerrado."""
        self.editando = False
        self.edit_id = 0
        self.edit_cobranza = TIPO_VACIO
        self.edit_cobranza_busqueda = ""
        self.edit_cobranza_combo_abierto = False
        self.edit_condicion = TIPO_VACIO
        self.edit_propietario = ""
        self.edit_usuario = ""
        self.edit_obs = ""
        self.edit_active = True
        self.guardando = False
        self.edit_nro_linea = ""
        self.equipos = []
        self.equipos_pagina = 1
        self.equipos_sort_col = ""
        self.equipos_sort_dir = "asc"
        self.equipos_cargando = False
        self.equipos_error = ""
        self._reset_consumos()

    @rx.event
    def abrir_edicion(self, linea: dict):
        """Prellena el diálogo con la fila clickeada y carga sus equipos."""
        self._reset_consumos()
        self.edit_id = int(linea.get("id") or 0)
        cobranza = linea.get("cobranza") or {}
        self.edit_cobranza = (
            str(cobranza.get("id")) if cobranza.get("id") else TIPO_VACIO
        )
        self.edit_condicion = str(linea.get("condicion") or TIPO_VACIO)
        self.edit_propietario = str(linea.get("propietario") or "")
        self.edit_usuario = str(linea.get("usuario") or "")
        self.edit_obs = str(linea.get("obs") or "")
        self.edit_active = bool(linea.get("active"))
        self.editando = True
        self.error = ""
        self.edit_nro_linea = str(linea.get("nro_linea") or "")
        self.equipos = []
        self.equipos_pagina = 1
        self.equipos_error = ""
        return LineasState.cargar_equipos

    @rx.event
    def cerrar_edicion(self):
        self._reset_edicion()

    @rx.event
    def set_editando(self, value: bool):
        """Sincroniza el ``open`` del diálogo (incluye cerrar con Escape)."""
        if value:
            self.editando = True
        else:
            self._reset_edicion()

    @rx.event
    def set_edit_cobranza(self, value: str):
        self.edit_cobranza = value

    @rx.event
    def set_edit_cobranza_busqueda(self, value: str):
        self.edit_cobranza_busqueda = value

    @rx.event
    def set_edit_cobranza_combo_abierto(self, value: bool):
        self.edit_cobranza_combo_abierto = value
        if not value:
            self.edit_cobranza_busqueda = ""

    @rx.event
    def elegir_edit_cobranza(self, value: str):
        self.edit_cobranza = value
        self.edit_cobranza_busqueda = ""
        self.edit_cobranza_combo_abierto = False

    @rx.event
    def set_edit_condicion(self, value: str):
        self.edit_condicion = value

    @rx.event
    def set_edit_propietario(self, value: str):
        self.edit_propietario = value

    @rx.event
    def set_edit_usuario(self, value: str):
        self.edit_usuario = value

    @rx.event
    def set_edit_obs(self, value: str):
        self.edit_obs = value

    @rx.event
    def set_edit_active(self, value: bool):
        self.edit_active = value

    # --- Orden de la tabla de equipos --------------------------------------

    @rx.event
    def set_equipos_sort(self, columna: str):
        """Ordena la tabla de equipos; repetir la columna alterna asc/desc."""
        if self.equipos_sort_col == columna:
            self.equipos_sort_dir = "desc" if self.equipos_sort_dir == "asc" else "asc"
        else:
            self.equipos_sort_col = columna
            self.equipos_sort_dir = "asc"
        self.equipos_pagina = 1

    # --- Equipos de la línea (detalle del diálogo) -------------------------

    @rx.event
    async def cargar_equipos(self):
        """Trae los equipos de la línea seleccionada para la tabla de detalle."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            # Sin sesión no se llama a la API (check_auth ya redirige al login).
            self.equipos = []
            self.equipos_error = ""
            return
        if not self.edit_nro_linea:
            self.equipos = []
            self.equipos_error = ""
            return
        self.equipos_cargando = True
        self.equipos_error = ""
        self.equipos_pagina = 1
        yield  # muestra el spinner antes de la llamada HTTP
        try:
            self.equipos = await api.list_linea_equipos(auth.token, self.edit_nro_linea)
        except api.ApiError as exc:
            self.equipos = []
            self.equipos_error = exc.detail
        finally:
            self.equipos_cargando = False

    @rx.event
    def equipos_pagina_anterior(self):
        """Va a la página anterior de la tabla de equipos."""
        if self.equipos_pagina <= 1:
            return
        self.equipos_pagina -= 1

    @rx.event
    def equipos_pagina_siguiente(self):
        """Va a la página siguiente de la tabla de equipos."""
        if self.equipos_pagina >= self.equipos_total_paginas:
            return
        self.equipos_pagina += 1

    # --- Orden de la tabla de consumos -------------------------------------

    @rx.event
    def set_consumos_sort(self, columna: str):
        """Ordena la tabla de consumos; repetir la columna alterna asc/desc."""
        if self.consumos_sort_col == columna:
            self.consumos_sort_dir = (
                "desc" if self.consumos_sort_dir == "asc" else "asc"
            )
        else:
            self.consumos_sort_col = columna
            self.consumos_sort_dir = "asc"
        self.consumos_pagina = 1

    # --- Consumos de la línea (detalle del diálogo) ------------------------

    async def _cargar_ciclos_consumos(self, token: str):
        """Helper (no event): trae los ciclos (el combo los ordena)."""
        data = await api.list_ciclos(token, 1, 100)
        self.consumos_ciclos = data.get("items") or []

    async def _cargar_consumos_tabla(self, token: str):
        """Helper (no event): carga la tabla de la sub-vista de consumos."""
        nro_linea = self.edit_nro_linea
        self.consumos_resumen = []
        self.consumos_detalle = []
        if not nro_linea:
            return
        if self.consumos_subvista == CONSUMOS_SUBVISTA_POR_CONCEPTO:
            self.consumos_detalle = await api.list_linea_consumos_detalle(
                token, nro_linea, ciclo_id=(self.consumos_ciclo_id or None)
            )
        else:
            self.consumos_resumen = await api.list_linea_consumos_resumen(
                token, nro_linea
            )

    @rx.event
    async def cargar_consumos(self):
        """Carga los ciclos (una vez) y la tabla de consumos de la línea."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            # Sin sesión no se llama a la API (check_auth ya redirige al login).
            self.consumos_ciclos = []
            self.consumos_ciclo_id = 0
            self.consumos_resumen = []
            self.consumos_detalle = []
            self.consumos_error = ""
            return
        self.consumos_cargando = True
        self.consumos_error = ""
        yield  # muestra el spinner antes de las llamadas HTTP
        try:
            if not self.consumos_ciclos:
                await self._cargar_ciclos_consumos(auth.token)
            await self._cargar_consumos_tabla(auth.token)
        except api.ApiError as exc:
            self.consumos_resumen = []
            self.consumos_detalle = []
            self.consumos_error = exc.detail
        finally:
            self.consumos_cargando = False

    @rx.event
    def set_detalle_vista(self, value: str):
        """Cambia Equipos/Consumos; al entrar a consumos carga la tabla."""
        self.detalle_vista = value
        if value != LINEA_DETALLE_CONSUMOS:
            return
        self.consumos_pagina = 1
        self.consumos_sort_col = ""
        self.consumos_sort_dir = "asc"
        return LineasState.cargar_consumos

    @rx.event
    def set_consumos_subvista(self, value: str):
        """Cambia Por línea/Por concepto y recarga la tabla de consumos."""
        self.consumos_subvista = value
        self.consumos_pagina = 1
        self.consumos_sort_col = ""
        self.consumos_sort_dir = "asc"
        return LineasState.cargar_consumos

    @rx.event
    def seleccionar_consumos_ciclo(self, value: str):
        """Cambia el ciclo del detalle por concepto (0 = todos) y recarga."""
        self.consumos_ciclo_id = int(value or 0)
        self.consumos_pagina = 1
        self.consumos_sort_col = ""
        self.consumos_sort_dir = "asc"
        return LineasState.cargar_consumos

    @rx.event
    def consumos_pagina_anterior(self):
        """Va a la página anterior de la tabla de consumos."""
        if self.consumos_pagina <= 1:
            return
        self.consumos_pagina -= 1

    @rx.event
    def consumos_pagina_siguiente(self):
        """Va a la página siguiente de la tabla de consumos."""
        if self.consumos_pagina >= self.consumos_total_paginas:
            return
        self.consumos_pagina += 1

    def _validar_textos(self, propietario: str, usuario: str, obs: str) -> str:
        """Helper (no event): valida los campos de texto libres."""
        if propietario and not 3 <= len(propietario) <= 120:
            return "El propietario debe tener entre 3 y 120 caracteres."
        if usuario and not 3 <= len(usuario) <= 120:
            return "El usuario debe tener entre 3 y 120 caracteres."
        if len(obs) > 255:
            return "La observación no puede superar los 255 caracteres."
        return ""

    def _cobranza_id(self, valor: str) -> int | None:
        """Helper (no event): traduce el valor del select al id o None."""
        if valor == TIPO_VACIO or not valor:
            return None
        return int(valor)

    @rx.event
    async def guardar_edicion(self):
        """Guarda los cambios con ``PUT /lineas/{id}`` y recarga la tabla."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.edit_id:
            self.error = "No hay línea seleccionada para editar."
            return
        propietario = self.edit_propietario.strip()
        usuario = self.edit_usuario.strip()
        obs = self.edit_obs.strip()
        error_validacion = self._validar_textos(propietario, usuario, obs)
        if error_validacion:
            self.error = error_validacion
            return
        data = {
            "cobranza_id": self._cobranza_id(self.edit_cobranza),
            "condicion": (
                None if self.edit_condicion == TIPO_VACIO else self.edit_condicion
            ),
            "propietario": propietario or None,
            "usuario": usuario or None,
            "obs": obs or None,
            "active": self.edit_active,
        }
        self.guardando = True
        self.error = ""
        yield  # spinner en el botón Guardar
        try:
            await api.update_linea(auth.token, self.edit_id, data)
        except api.ApiError as exc:
            self.error = exc.detail
            self.guardando = False
            return
        self._reset_edicion()
        yield LineasState.load

    # --- Alta --------------------------------------------------------------

    def _reset_nuevo(self):
        """Helper (no event): deja el formulario de alta vacío y cerrado."""
        self.nuevo_abierto = False
        self.nuevo_nro_linea = ""
        self.nuevo_cobranza = TIPO_VACIO
        self.nuevo_cobranza_busqueda = ""
        self.nuevo_cobranza_combo_abierto = False
        self.nuevo_condicion = TIPO_VACIO
        self.nuevo_propietario = ""
        self.nuevo_usuario = ""
        self.nuevo_obs = ""
        self.nuevo_suspendida = False
        self.nuevo_active = True
        self.nuevo_guardando = False
        self.nuevo_error = ""

    @rx.event
    def abrir_nuevo(self):
        """Abre el diálogo de alta con el formulario limpio."""
        self._reset_nuevo()
        self.nuevo_abierto = True

    @rx.event
    def cerrar_nuevo(self):
        self._reset_nuevo()

    @rx.event
    def set_nuevo_abierto(self, value: bool):
        """Sincroniza el ``open`` del diálogo de alta."""
        if value:
            self.nuevo_abierto = True
        else:
            self._reset_nuevo()

    @rx.event
    def set_nuevo_nro_linea(self, value: str):
        self.nuevo_nro_linea = value

    @rx.event
    def set_nuevo_cobranza(self, value: str):
        self.nuevo_cobranza = value

    @rx.event
    def set_nuevo_cobranza_busqueda(self, value: str):
        self.nuevo_cobranza_busqueda = value

    @rx.event
    def set_nuevo_cobranza_combo_abierto(self, value: bool):
        self.nuevo_cobranza_combo_abierto = value
        if not value:
            self.nuevo_cobranza_busqueda = ""

    @rx.event
    def elegir_nuevo_cobranza(self, value: str):
        self.nuevo_cobranza = value
        self.nuevo_cobranza_busqueda = ""
        self.nuevo_cobranza_combo_abierto = False

    @rx.event
    def set_nuevo_condicion(self, value: str):
        self.nuevo_condicion = value

    @rx.event
    def set_nuevo_propietario(self, value: str):
        self.nuevo_propietario = value

    @rx.event
    def set_nuevo_usuario(self, value: str):
        self.nuevo_usuario = value

    @rx.event
    def set_nuevo_obs(self, value: str):
        self.nuevo_obs = value

    @rx.event
    def set_nuevo_suspendida(self, value: bool):
        self.nuevo_suspendida = value

    @rx.event
    def set_nuevo_active(self, value: bool):
        self.nuevo_active = value

    @rx.event
    async def guardar_nuevo(self):
        """Crea la línea con ``POST /lineas`` y recarga la tabla."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.nuevo_error = "Sesión no iniciada."
            return
        nro_linea = self.nuevo_nro_linea.strip()
        if not nro_linea:
            self.nuevo_error = "Ingresá el número de línea."
            return
        if not nro_linea.isdigit():
            self.nuevo_error = "El número de línea debe contener solo dígitos."
            return
        if not 4 <= len(nro_linea) <= 25:
            self.nuevo_error = (
                "El número de línea debe tener entre 4 y 25 dígitos."
            )
            return
        propietario = self.nuevo_propietario.strip()
        usuario = self.nuevo_usuario.strip()
        obs = self.nuevo_obs.strip()
        error_validacion = self._validar_textos(propietario, usuario, obs)
        if error_validacion:
            self.nuevo_error = error_validacion
            return
        data = {
            "nro_linea": nro_linea,
            "cobranza_id": self._cobranza_id(self.nuevo_cobranza),
            "condicion": (
                None if self.nuevo_condicion == TIPO_VACIO else self.nuevo_condicion
            ),
            "propietario": propietario or None,
            "usuario": usuario or None,
            "obs": obs or None,
            "suspendida": self.nuevo_suspendida,
            "active": self.nuevo_active,
        }
        self.nuevo_guardando = True
        self.nuevo_error = ""
        yield  # spinner en el botón Guardar
        try:
            await api.create_linea(auth.token, data)
        except api.ApiError as exc:
            # 409: el nro_linea ya existe (detalle del backend).
            self.nuevo_error = exc.detail
            self.nuevo_guardando = False
            return
        self._reset_nuevo()
        yield LineasState.load


class CiclosState(rx.State):
    """Listado paginado de ciclos con sus totales (solo lectura)."""

    ciclos: list[dict] = []
    total: int = 0
    pagina: int = 1
    por_pagina: int = 4
    cargando: bool = False
    error: str = ""

    def _total_paginas(self) -> int:
        """Helper (no event): cantidad de páginas (mínimo 1)."""
        if self.por_pagina <= 0:
            return 1
        return max(1, -(-self.total // self.por_pagina))

    @rx.var
    def total_paginas(self) -> int:
        return self._total_paginas()

    @rx.var
    def ciclos_tabla(self) -> list[dict]:
        """Filas con periodo, cierre y totales ya formateados para las cards."""
        return [
            {
                **ciclo,
                "periodo": f"{ciclo.get('anio')}-{int(ciclo.get('mes') or 0):02d}",
                "cierre": _formatear_fecha(ciclo.get("fecha_cierre")),
                "iva27_fmt": _formatear_monto(ciclo.get("iva27")),
                "iva21_fmt": _formatear_monto(ciclo.get("iva21")),
                "iva10_5_fmt": _formatear_monto(ciclo.get("iva10_5")),
                "total_factura_fmt": _formatear_monto(ciclo.get("total_factura")),
            }
            for ciclo in self.ciclos
        ]

    @rx.event
    async def load(self, pagina: int = 1):
        """Trae una página de ciclos usando el token de ``AuthState``."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            # Sin sesión no se llama a la API (check_auth ya redirige al login).
            self.ciclos = []
            self.total = 0
            self.pagina = 1
            self.error = ""
            return
        self.pagina = max(1, int(pagina or 1))
        self.cargando = True
        self.error = ""
        yield  # muestra el spinner antes de la llamada HTTP
        try:
            data = await api.list_ciclos(auth.token, self.pagina, self.por_pagina)
        except api.ApiError as exc:
            self.ciclos = []
            self.total = 0
            self.error = exc.detail
        else:
            self.ciclos = data.get("items") or []
            self.total = int(data.get("total") or 0)
        self.cargando = False

    @rx.event
    def pagina_anterior(self):
        """Va a la página anterior (no baja de 1)."""
        if self.pagina <= 1:
            return
        return CiclosState.load(self.pagina - 1)

    @rx.event
    def pagina_siguiente(self):
        """Va a la página siguiente (no pasa ``total_paginas``)."""
        if self.pagina >= self._total_paginas():
            return
        return CiclosState.load(self.pagina + 1)


class CicloDetalleState(rx.State):
    """Detalle de un ciclo como hub: encabezado, factura y asiento PDF,
    resumen por línea, estado/cierre, importes y cuotas del ciclo.

    El ``ciclo_id`` de la URL llega como var de ruta (``self.ciclo_id``, str);
    se parsea a ``id_ciclo`` (int) para hablar con la API.
    """

    id_ciclo: int = 0
    periodo: str = ""
    nombre: str = ""
    cierre: str = ""
    cobranzas: list[dict] = []
    seleccionadas: list[str] = []
    columnas: list[str] = []
    filas: list[dict] = []
    cargando: bool = False
    error: str = ""
    descargando: bool = False

    # Cierre del ciclo (pestaña "Cierres"): el cierre vigente llega como
    # ``None`` cuando el ciclo todavía no fue cerrado.
    cierre_estado: dict | None = None
    cerrando: bool = False
    reabriendo: bool = False
    cierre_cargando: bool = False
    descargando_asiento: bool = False

    # Historial de cierres del ciclo (pestaña "Cierres"): una tarjeta por
    # cierre, con el vigente destacado como "Oficial". El detalle de cada
    # tarjeta se carga on-demand (`GET /ciclos/{id}/cierres/{cierre_id}`).
    cierres: list[dict] = rx.field(default_factory=list)
    cierres_cargando: bool = False
    cierre_detalle: dict | None = None
    cierre_detalle_abierto: int = 0
    cierre_detalle_cargando: bool = False
    descargando_planilla: str = ""

    # Archivos del ciclo (pestaña "Archivos"): metadatos, sin el contenido.
    documentos: list[dict] = []
    documentos_cargando: bool = False
    documentos_pagina: int = 1
    documentos_por_pagina: int = 10
    documentos_sort_col: str = ""
    documentos_sort_dir: str = "asc"
    subiendo: bool = False
    subiendo_archivo: str = ""
    descripcion_documento: str = ""
    descargando_documento: str = ""

    # Exportación Excel por condición (pestaña "Exportación"): ``exportando``
    # guarda el tipo en curso para mostrar el spinner en ese botón.
    exportando: str = ""

    # Consumos del ciclo (pestaña "Consumos"): dos vistas conmutables (por
    # línea y por concepto), cada una con su propio orden y paginación
    # client-side. Ambas listas se cargan juntas.
    consumos_resumen: list[dict] = []
    consumos_detalle: list[dict] = []
    consumos_cobranza: list[dict] = []
    consumos_cargando: bool = False
    consumos_vista: str = CONSUMOS_SUBVISTA_POR_LINEA
    consumos_pagina: int = 1
    consumos_por_pagina: int = 10
    consumos_resumen_sort_col: str = ""
    consumos_resumen_sort_dir: str = "asc"
    consumos_detalle_sort_col: str = ""
    consumos_detalle_sort_dir: str = "asc"
    consumos_cobranza_sort_col: str = ""
    consumos_cobranza_sort_dir: str = "asc"
    # Filtros client-side de la pestaña Consumos: búsqueda de texto global +
    # selects por vista (condición y cobranza en "Por línea", plan y concepto
    # en "Por concepto", cobranza en "Por cobranza"). La cobranza es un combo
    # multi-selección reutilizable (mismo patrón que Equipos y Líneas).
    consumos_busqueda: str = ""
    consumos_filtro_condicion: str = TIPO_VACIO
    consumos_filtro_cobranzas: list[str] = []
    consumos_cobranza_busqueda: str = ""
    consumos_filtro_plan: str = TIPO_VACIO
    consumos_filtro_concepto: str = TIPO_VACIO

    # Cuotas de equipos del ciclo (pestaña "Equipos y cuotas").
    cuotas: list[dict] = []
    cuotas_cargando: bool = False
    cuotas_pagina: int = 1
    cuotas_por_pagina: int = 10
    cuotas_sort_col: str = ""
    cuotas_sort_dir: str = "asc"

    # Importes del ciclo (pestaña "Importes"): desglose de la factura y del
    # asiento, tal como los devuelve ``GET /ciclos/{id}/importes``.
    # ``rx.field`` clona el default por instancia de estado.
    importes_factura: dict = rx.field(default_factory=dict)
    importes_asiento: dict = rx.field(default_factory=dict)
    importes_cargando: bool = False

    # Orden por columna: la clave es el nombre de la columna clickeada.
    sort_col: str = ""
    sort_dir: str = "asc"

    @rx.var
    def cobranzas_opciones(self) -> list[dict]:
        """Checkboxes de cobranza: código + etiqueta legible."""
        return [
            {
                "cod_cobranza": str(c.get("cod_cobranza") or ""),
                "label": (
                    f"{c.get('cod_cobranza') or ''} — {c.get('cobranza') or ''}"
                ),
            }
            for c in self.cobranzas
        ]

    @rx.var
    def filas_ordenadas(self) -> list[dict]:
        """Filas del resumen ordenadas por la columna activa."""
        return ordenar_filas(self.filas, self.sort_col, self.sort_dir)

    @rx.var
    def resumen_celdas(self) -> list[list[str]]:
        """Filas del resumen ya convertidas a texto, en el orden de ``columnas``."""
        return [
            [_formatear_celda(fila.get(columna)) for columna in self.columnas]
            for fila in self.filas_ordenadas
        ]

    @rx.event
    def set_sort(self, columna: str):
        """Ordena por ``columna``; repetir la misma columna alterna asc/desc."""
        if self.sort_col == columna:
            self.sort_dir = "desc" if self.sort_dir == "asc" else "asc"
        else:
            self.sort_col = columna
            self.sort_dir = "asc"

    @rx.var
    def hay_cierre(self) -> bool:
        """True si el ciclo tiene un cierre vigente."""
        return bool(self.cierre_estado)

    @rx.var
    def cierre_fecha(self) -> str:
        """Fecha del cierre vigente (``—`` si el ciclo no tiene cierre)."""
        if not self.cierre_estado:
            return "—"
        return _formatear_fecha(self.cierre_estado.get("fecha_cierre"))

    @rx.var
    def cierre_estado_texto(self) -> str:
        """Estado legible del cierre del ciclo."""
        if not self.cierre_estado:
            return "No hay cierre"
        return "Vigente" if self.cierre_estado.get("vigente") else "No vigente"

    @rx.var
    def hay_cierres(self) -> bool:
        """True si el ciclo tiene algún cierre en el historial."""
        return bool(self.cierres)

    @rx.var
    def cierres_tarjetas(self) -> list[dict]:
        """Tarjetas del historial: fecha, estado y conteos ya formateados.

        El cierre vigente se rotula "Oficial"; los demás, "Histórico".
        """
        return [
            {
                "id": int(cierre.get("id") or 0),
                "fecha": _formatear_fecha(cierre.get("fecha_cierre")),
                "vigente": bool(cierre.get("vigente")),
                "estado": "Oficial" if cierre.get("vigente") else "Histórico",
                "cant_planillas": int(cierre.get("cant_planillas") or 0),
                "cant_documentos": int(cierre.get("cant_documentos") or 0),
            }
            for cierre in self.cierres
        ]

    @rx.var
    def cierre_detalle_titulo(self) -> str:
        """Fecha del cierre cuyo detalle está abierto."""
        detalle = self.cierre_detalle or {}
        return _formatear_fecha(detalle.get("fecha_cierre"))

    @rx.var
    def cierre_detalle_estado_texto(self) -> str:
        """Estado legible del cierre abierto (oficial / histórico)."""
        detalle = self.cierre_detalle or {}
        return "Oficial" if detalle.get("vigente") else "Histórico"

    @rx.var
    def cierre_detalle_planillas(self) -> list[PlanillaCierreVista]:
        """Planillas del cierre abierto con sus totales como filas de tabla.

        Cada planilla trae su ``planilla_id`` (clave para descargar su Excel),
        el ``nombre`` del snapshot, su descripción y los totales por columna ya
        formateados como ``label``/``valor``.
        """
        detalle = self.cierre_detalle or {}
        return [
            {
                "planilla_id": int(planilla.get("planilla_id") or 0),
                "nombre": str(planilla.get("nombre") or "—"),
                "descripcion": str(planilla.get("descripcion") or ""),
                "totales": [
                    {
                        "label": str(columna),
                        "valor": _formatear_monto(valor),
                    }
                    for columna, valor in (planilla.get("totales") or {}).items()
                ],
            }
            for planilla in detalle.get("planillas") or []
        ]

    @rx.var
    def cierre_detalle_documentos(self) -> list[dict]:
        """Documentos del cierre abierto (factura y asiento) para descargar."""
        detalle = self.cierre_detalle or {}
        return [
            {
                "document_hash": str(documento.get("document_hash") or ""),
                "nombre": str(documento.get("nombre") or "—"),
                "tipo": str(documento.get("tipo") or "—"),
                "tamanio": _formatear_tamanio(documento.get("tamanio")),
                "mime": str(documento.get("mime") or "application/octet-stream"),
            }
            for documento in detalle.get("documentos") or []
        ]

    # --- Archivos -----------------------------------------------------------

    @rx.var
    def documentos_ordenados(self) -> list[dict]:
        """Documentos ordenados por la columna activa (antes de formatear)."""
        return ordenar_filas(
            self.documentos, self.documentos_sort_col, self.documentos_sort_dir
        )

    @rx.var
    def documentos_filas(self) -> list[dict]:
        """Filas de la tabla de archivos: tamaño y fecha ya formateados."""
        return [
            {
                "document_hash": str(documento.get("document_hash") or ""),
                "nombre": str(documento.get("nombre") or "—"),
                "tipo": str(documento.get("tipo") or "—"),
                "tamanio": _formatear_tamanio(documento.get("tamanio")),
                "descripcion": str(documento.get("descripcion") or "—"),
                "creado": _formatear_fecha(documento.get("creado")),
                "mime": str(documento.get("mime") or "application/octet-stream"),
            }
            for documento in self.documentos_ordenados
        ]

    @rx.var
    def documentos_total_paginas(self) -> int:
        if self.documentos_por_pagina <= 0:
            return 1
        return max(1, -(-len(self.documentos_filas) // self.documentos_por_pagina))

    @rx.var
    def documentos_filas_pagina(self) -> list[dict]:
        """Slice de la página actual sobre los archivos ordenados."""
        inicio = (self.documentos_pagina - 1) * self.documentos_por_pagina
        return self.documentos_filas[inicio : inicio + self.documentos_por_pagina]

    # --- Exportación --------------------------------------------------------

    @rx.var
    def exportacion_opciones(self) -> list[dict]:
        """Botones de exportación: tipo de planilla + etiqueta legible."""
        return EXPORTACION_TIPOS

    # --- Consumos -----------------------------------------------------------

    @rx.var
    def consumos_opciones_condicion(self) -> list[dict]:
        """Condiciones presentes en el resumen por línea, para el select."""
        valores = sorted(
            {str(c.get("condicion")) for c in self.consumos_resumen if c.get("condicion")}
        )
        return [{"value": v, "label": v} for v in valores]

    @rx.var
    def consumos_opciones_cobranza(self) -> list[dict]:
        """Cobranzas (código + nombre) de las vistas por línea y por cobranza."""
        pares: dict[str, str | None] = {}
        for c in self.consumos_resumen:
            cod = c.get("cod_cobranza")
            if cod:
                pares.setdefault(str(cod), c.get("cobranza"))
        for c in self.consumos_cobranza:
            cod = c.get("cod_cobranza")
            if cod:
                pares.setdefault(str(cod), c.get("cobranza"))
        return [
            {"value": cod, "label": f"{cod} — {nombre or ''}".strip()}
            for cod, nombre in sorted(pares.items())
        ]

    @rx.var
    def consumos_cobranza_filtro_opciones(self) -> list[dict]:
        """Opciones del combo multi-cobranza, acotadas por su búsqueda interna."""
        termino = self.consumos_cobranza_busqueda.strip().lower()
        if not termino:
            return self.consumos_opciones_cobranza
        return [
            c
            for c in self.consumos_opciones_cobranza
            if termino in c["label"].lower()
        ]

    @rx.var
    def consumos_cobranza_filtro_resumen(self) -> str:
        """Texto del trigger del combo multi-cobranza (ej. "Cobranzas (3)")."""
        if not self.consumos_filtro_cobranzas:
            return "Cobranzas (todas)"
        return f"Cobranzas ({len(self.consumos_filtro_cobranzas)})"

    @rx.var
    def consumos_opciones_plan(self) -> list[dict]:
        """Planes presentes en el detalle por concepto, para el select."""
        valores = sorted(
            {str(c.get("plan")) for c in self.consumos_detalle if c.get("plan")}
        )
        return [{"value": v, "label": v} for v in valores]

    @rx.var
    def consumos_opciones_concepto(self) -> list[dict]:
        """Conceptos presentes en el detalle, para el select."""
        valores = sorted(
            {str(c.get("concepto")) for c in self.consumos_detalle if c.get("concepto")}
        )
        return [{"value": v, "label": v} for v in valores]

    @rx.var
    def consumos_resumen_filas(self) -> list[dict]:
        """Consumos por línea filtrados y ordenados, montos ya formateados."""
        filtradas = _filtrar_consumos(
            self.consumos_resumen,
            texto=self.consumos_busqueda,
            condicion=self.consumos_filtro_condicion,
            cobranzas=self.consumos_filtro_cobranzas,
            plan=TIPO_VACIO,
            concepto=TIPO_VACIO,
            vista=CONSUMOS_SUBVISTA_POR_LINEA,
        )
        ordenadas = ordenar_filas(
            filtradas,
            self.consumos_resumen_sort_col,
            self.consumos_resumen_sort_dir,
        )
        return [
            {
                "nro_linea": str(consumo.get("nro_linea") or "—"),
                "cod_cobranza": str(consumo.get("cod_cobranza") or "—"),
                "cobranza": str(consumo.get("cobranza") or "—"),
                "condicion": str(consumo.get("condicion") or "—"),
                "propietario": str(consumo.get("propietario") or "—"),
                "usuario": str(consumo.get("usuario") or "—"),
                "neto": _formatear_monto(consumo.get("neto")),
                "impuestos": _formatear_monto(consumo.get("impuestos")),
                "bruto": _formatear_monto(consumo.get("bruto")),
            }
            for consumo in ordenadas
        ]

    @rx.var
    def consumos_detalle_filas(self) -> list[dict]:
        """Consumos por concepto filtrados y ordenados, montos formateados."""
        filtradas = _filtrar_consumos(
            self.consumos_detalle,
            texto=self.consumos_busqueda,
            condicion=TIPO_VACIO,
            cobranzas=[],
            plan=self.consumos_filtro_plan,
            concepto=self.consumos_filtro_concepto,
            vista=CONSUMOS_SUBVISTA_POR_CONCEPTO,
        )
        ordenadas = ordenar_filas(
            filtradas,
            self.consumos_detalle_sort_col,
            self.consumos_detalle_sort_dir,
        )
        return [
            {
                "nro_linea": str(consumo.get("nro_linea") or "—"),
                "plan": str(consumo.get("plan") or consumo.get("id_plan") or "—"),
                "concepto": str(
                    consumo.get("concepto") or consumo.get("id_concepto") or "—"
                ),
                "neto": _formatear_monto(consumo.get("neto")),
                "impuestos": _formatear_monto(consumo.get("impuestos")),
                "bruto": _formatear_monto(consumo.get("bruto")),
            }
            for consumo in ordenadas
        ]

    @rx.var
    def consumos_cobranza_filas(self) -> list[dict]:
        """Consumos por cobranza filtrados y ordenados, montos formateados."""
        filtradas = _filtrar_consumos(
            self.consumos_cobranza,
            texto=self.consumos_busqueda,
            condicion=TIPO_VACIO,
            cobranzas=self.consumos_filtro_cobranzas,
            plan=TIPO_VACIO,
            concepto=TIPO_VACIO,
            vista=CONSUMOS_SUBVISTA_POR_COBRANZA,
        )
        ordenadas = ordenar_filas(
            filtradas,
            self.consumos_cobranza_sort_col,
            self.consumos_cobranza_sort_dir,
        )
        return [
            {
                "cod_cobranza": str(consumo.get("cod_cobranza") or "—"),
                "cobranza": str(consumo.get("cobranza") or "—"),
                "lineas": int(consumo.get("lineas") or 0),
                "equipos": int(consumo.get("equipos") or 0),
                "consumos_neto": _formatear_monto(consumo.get("consumos_neto")),
                "consumos_impuestos": _formatear_monto(
                    consumo.get("consumos_impuestos")
                ),
                "consumos_bruto": _formatear_monto(consumo.get("consumos_bruto")),
                "cuotas_neto": _formatear_monto(consumo.get("cuotas_neto")),
                "cuotas_impuestos": _formatear_monto(consumo.get("cuotas_impuestos")),
                "cuotas_bruto": _formatear_monto(consumo.get("cuotas_bruto")),
            }
            for consumo in ordenadas
        ]

    @rx.var
    def consumos_filas_actuales(self) -> list[dict]:
        """Filas formateadas de la vista de consumos activa (sin paginar)."""
        if self.consumos_vista == CONSUMOS_SUBVISTA_POR_CONCEPTO:
            return self.consumos_detalle_filas
        if self.consumos_vista == CONSUMOS_SUBVISTA_POR_COBRANZA:
            return self.consumos_cobranza_filas
        return self.consumos_resumen_filas

    @rx.var
    def consumos_total_paginas(self) -> int:
        if self.consumos_por_pagina <= 0:
            return 1
        return max(1, -(-len(self.consumos_filas_actuales) // self.consumos_por_pagina))

    @rx.var
    def consumos_filas_pagina(self) -> list[dict]:
        """Slice de la página actual sobre las filas de la vista activa."""
        inicio = (self.consumos_pagina - 1) * self.consumos_por_pagina
        return self.consumos_filas_actuales[inicio : inicio + self.consumos_por_pagina]

    # --- Cuotas de equipos --------------------------------------------------

    @rx.var
    def cuotas_ordenadas(self) -> list[dict]:
        """Cuotas RAW ordenadas por la columna activa (antes de formatear).

        La columna "Cuota" se ordena por ``nro_cuota`` (numérico), no por el
        rótulo formateado ``N de TOTAL``.
        """
        return ordenar_filas(self.cuotas, self.cuotas_sort_col, self.cuotas_sort_dir)

    @rx.var
    def cuotas_filas(self) -> list[dict]:
        """Filas de cuotas del ciclo con el rótulo ``nro_cuota de cant_cuotas``."""
        return [
            {
                "nro_cuota": (
                    f"{cuota.get('nro_cuota')} de {cuota.get('cant_cuotas')}"
                    if cuota.get("cant_cuotas")
                    else str(cuota.get("nro_cuota") or "—")
                ),
                "ciclo": str(cuota.get("ciclo") or "—"),
                "equipo": str(cuota.get("descripcion") or "—"),
                "nro_linea": str(cuota.get("nro_linea") or "—"),
                "condicion": str(cuota.get("condicion") or "—"),
                "bruto": _formatear_monto(cuota.get("bruto")),
                "equipo_id": int(cuota.get("equipo_id") or 0),
            }
            for cuota in self.cuotas_ordenadas
        ]

    @rx.var
    def cuotas_total_paginas(self) -> int:
        if self.cuotas_por_pagina <= 0:
            return 1
        return max(1, -(-len(self.cuotas_filas) // self.cuotas_por_pagina))

    @rx.var
    def cuotas_filas_pagina(self) -> list[dict]:
        """Slice de la página actual sobre las cuotas ordenadas."""
        inicio = (self.cuotas_pagina - 1) * self.cuotas_por_pagina
        return self.cuotas_filas[inicio : inicio + self.cuotas_por_pagina]

    # --- Importes -----------------------------------------------------------

    @rx.var
    def importes_factura_filas(self) -> list[dict]:
        """Desglose de la factura como filas etiqueta/valor formateadas."""
        return _filas_importes(IMPORTES_FACTURA_CAMPOS, self.importes_factura)

    @rx.var
    def importes_asiento_filas(self) -> list[dict]:
        """Desglose del asiento como filas etiqueta/valor formateadas."""
        return _filas_importes(IMPORTES_ASIENTO_CAMPOS, self.importes_asiento)

    @rx.var
    def hay_importes(self) -> bool:
        """True si la API ya devolvió los importes del ciclo."""
        return bool(self.importes_factura) or bool(self.importes_asiento)

    def _reset(self):
        """Helper (no event): limpia el detalle antes de cargar otro ciclo."""
        self.id_ciclo = 0
        self.periodo = ""
        self.nombre = ""
        self.cierre = ""
        self.cobranzas = []
        self.seleccionadas = []
        self.columnas = []
        self.filas = []
        self.error = ""
        self.descargando = False
        self.cierre_estado = None
        self.cerrando = False
        self.reabriendo = False
        self.cierre_cargando = False
        self.descargando_asiento = False
        self.cierres = []
        self._limpiar_detalle_cierre()
        self.documentos = []
        self.documentos_pagina = 1
        self.documentos_sort_col = ""
        self.documentos_sort_dir = "asc"
        self.subiendo = False
        self.subiendo_archivo = ""
        self.descripcion_documento = ""
        self.descargando_documento = ""
        self.exportando = ""
        self.consumos_resumen = []
        self.consumos_detalle = []
        self.consumos_cobranza = []
        self.consumos_vista = CONSUMOS_SUBVISTA_POR_LINEA
        self.consumos_pagina = 1
        self.consumos_resumen_sort_col = ""
        self.consumos_resumen_sort_dir = "asc"
        self.consumos_detalle_sort_col = ""
        self.consumos_detalle_sort_dir = "asc"
        self.consumos_cobranza_sort_col = ""
        self.consumos_cobranza_sort_dir = "asc"
        self.consumos_busqueda = ""
        self.consumos_filtro_condicion = TIPO_VACIO
        self.consumos_filtro_cobranzas = []
        self.consumos_cobranza_busqueda = ""
        self.consumos_filtro_plan = TIPO_VACIO
        self.consumos_filtro_concepto = TIPO_VACIO
        self.cuotas = []
        self.cuotas_pagina = 1
        self.cuotas_sort_col = ""
        self.cuotas_sort_dir = "asc"
        self.importes_factura = {}
        self.importes_asiento = {}

    async def _cargar_cierre(self, token: str):
        """Helper (no event): trae el cierre vigente del ciclo (puede ser None)."""
        if not self.id_ciclo:
            self.cierre_estado = None
            return
        try:
            self.cierre_estado = await api.get_cierre(token, self.id_ciclo)
        except api.ApiError as exc:
            self.cierre_estado = None
            self.error = exc.detail

    async def _cargar_cierres(self, token: str):
        """Helper (no event): trae el historial de cierres del ciclo."""
        if not self.id_ciclo:
            self.cierres = []
            return
        try:
            self.cierres = await api.list_cierres(token, self.id_ciclo)
        except api.ApiError as exc:
            self.cierres = []
            self.error = exc.detail

    def _limpiar_detalle_cierre(self):
        """Helper (no event): cierra el detalle de cierre y limpia su estado."""
        self.cierre_detalle = None
        self.cierre_detalle_abierto = 0
        self.cierre_detalle_cargando = False
        self.descargando_planilla = ""

    async def _cargar_cobranzas(self, token: str):
        """Helper (no event): trae las cobranzas del snapshot del ciclo."""
        if not self.id_ciclo:
            self.cobranzas = []
            return
        try:
            self.cobranzas = await api.list_resumen_cobranzas(token, self.id_ciclo)
        except api.ApiError as exc:
            self.cobranzas = []
            self.error = exc.detail

    async def _recargar_resumen(self, token: str):
        """Helper (no event): pide el resumen con las cobranzas elegidas."""
        if not self.id_ciclo or not self.seleccionadas:
            self.columnas = []
            self.filas = []
            return
        try:
            data = await api.get_resumen(
                token, self.id_ciclo, list(self.seleccionadas)
            )
        except api.ApiError as exc:
            self.columnas = []
            self.filas = []
            self.error = exc.detail
            return
        self.columnas = data.get("columnas") or []
        self.filas = data.get("filas") or []

    async def _resolver_encabezado(self, token: str):
        """Helper (no event): busca periodo/nombre/cierre del ciclo en /ciclos."""
        try:
            pagina = await api.list_ciclos(token, 1, 100)
        except api.ApiError:
            # El encabezado cae al id; no rompe el resto del detalle.
            return
        for ciclo in pagina.get("items") or []:
            if int(ciclo.get("id") or 0) != self.id_ciclo:
                continue
            self.periodo = (
                f"{ciclo.get('anio')}-{int(ciclo.get('mes') or 0):02d}"
            )
            self.nombre = str(ciclo.get("nombre_largo") or "")
            self.cierre = _formatear_fecha(ciclo.get("fecha_cierre"))
            return

    def _ciclo_id_de_url(self) -> str:
        """Helper (no event): id del ciclo tomado del path param de la URL.

        El cliente manda los params de la ruta en ``router_data.query``, que
        Reflex guarda en ``rx_router_page.params`` (mismo dato que alimenta la
        var dinámica ``ciclo_id`` de la ruta).
        """
        params = getattr(self.rx_router_page, "params", None) or {}
        return str(params.get("ciclo_id", "")).strip()

    @rx.event
    async def load(self, ciclo_id: str = ""):
        """Carga el ciclo pedido (URL o argumento) y los datos de sus pestañas.

        Primero el encabezado, las cobranzas y el cierre (pestaña Resumen);
        después los archivos, los consumos, las cuotas, los importes y el
        historial de cierres, cada uno con su propio spinner porque tienen su
        propia pestaña.
        """
        auth = await self.get_state(AuthState)
        if not auth.token:
            # Sin sesión no se llama a la API (check_auth ya redirige al login).
            self._reset()
            return
        crudo = str(ciclo_id or "").strip() or self._ciclo_id_de_url()
        try:
            id_ciclo = int(crudo)
        except ValueError:
            id_ciclo = 0
        self._reset()
        self.id_ciclo = id_ciclo
        if not id_ciclo:
            self.error = "Ciclo inválido."
            return
        self.cargando = True
        yield  # muestra el spinner antes de las llamadas HTTP
        await self._resolver_encabezado(auth.token)
        if not self.periodo:
            self.periodo = str(id_ciclo)
        await self._cargar_cobranzas(auth.token)
        await self._cargar_cierre(auth.token)
        self.cargando = False
        self.documentos_cargando = True
        self.consumos_cargando = True
        self.cuotas_cargando = True
        self.importes_cargando = True
        self.cierres_cargando = True
        yield
        # El resto de las pestañas tiene su propio spinner: se cargan después
        # de liberar el de la pestaña Resumen (la que se muestra por defecto).
        await self._cargar_documentos(auth.token)
        await self._cargar_consumos(auth.token)
        await self._cargar_cuotas(auth.token)
        await self._cargar_importes(auth.token)
        await self._cargar_cierres(auth.token)
        self.documentos_cargando = False
        self.consumos_cargando = False
        self.cuotas_cargando = False
        self.importes_cargando = False
        self.cierres_cargando = False

    @rx.event
    async def toggle_cobranza(self, cod_cobranza: str, value: bool):
        """Agrega/quita una cobranza de la selección y recarga el resumen."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        seleccion = [c for c in self.seleccionadas if c != cod_cobranza]
        if value:
            seleccion.append(cod_cobranza)
        self.seleccionadas = seleccion
        self.error = ""
        self.cargando = True
        yield
        await self._recargar_resumen(auth.token)
        self.cargando = False

    @rx.event
    async def descargar_factura(self):
        """Pide el PDF del ciclo y dispara la descarga en el navegador.

        ``rx.download`` arma un data URI base64 en el backend (no se escribe
        ningún archivo en el servidor).
        """
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo:
            self.error = "No hay ciclo seleccionado."
            return
        self.descargando = True
        self.error = ""
        yield  # spinner en el botón
        try:
            pdf = await api.get_factura_pdf(auth.token, self.id_ciclo)
        except api.ApiError as exc:
            self.error = exc.detail
            self.descargando = False
            return
        self.descargando = False
        await self._cargar_documentos(auth.token)
        nombre = f"factura_{self.periodo or self.id_ciclo}.pdf"
        yield rx.download(data=pdf, filename=nombre, mime_type="application/pdf")

    @rx.event
    async def cargar_cierre(self):
        """Refresca el estado del cierre (``GET /ciclos/{id}/cierre``)."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo:
            self.error = "No hay ciclo seleccionado."
            return
        self.cierre_cargando = True
        self.error = ""
        yield  # muestra el spinner antes de la llamada HTTP
        try:
            await self._cargar_cierre(auth.token)
        finally:
            self.cierre_cargando = False

    @rx.event
    async def cargar_cierres(self):
        """Refresca el historial de cierres (``GET /ciclos/{id}/cierres``)."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo:
            self.error = "No hay ciclo seleccionado."
            return
        self.cierres_cargando = True
        self.error = ""
        yield  # muestra el spinner antes de la llamada HTTP
        try:
            await self._cargar_cierres(auth.token)
        finally:
            self.cierres_cargando = False

    @rx.event
    async def ver_cierre(self, cierre_id: int):
        """Abre el detalle de un cierre (o lo cierra si ya estaba abierto).

        El detalle se pide on-demand: ``GET /ciclos/{id}/cierres/{cierre_id}``
        devuelve las planillas del snapshot con sus totales y los documentos
        del cierre.
        """
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo:
            self.error = "No hay ciclo seleccionado."
            return
        id_cierre = int(cierre_id or 0)
        if not id_cierre:
            self.error = "No hay cierre seleccionado."
            return
        if self.cierre_detalle_abierto == id_cierre:
            self._limpiar_detalle_cierre()
            return
        self.cierre_detalle_abierto = id_cierre
        self.cierre_detalle = None
        self.descargando_planilla = ""
        self.cierre_detalle_cargando = True
        self.error = ""
        yield  # spinner en el diálogo
        try:
            self.cierre_detalle = await api.get_cierre_detalle(
                auth.token, self.id_ciclo, id_cierre
            )
        except api.ApiError as exc:
            self.cierre_detalle = None
            self.error = exc.detail
        finally:
            self.cierre_detalle_cargando = False

    @rx.event
    def cerrar_detalle_cierre(self):
        """Cierra el detalle del cierre abierto."""
        self._limpiar_detalle_cierre()

    @rx.event
    def set_cierre_detalle_abierto(self, abierto: bool):
        """Handler de ``on_open_change`` del diálogo del cierre.

        Radix avisa también al abrir, pero el detalle lo abre
        ``ver_cierre``: acá solo se cierra si el diálogo se cerró.
        """
        if not abierto:
            self._limpiar_detalle_cierre()

    @rx.event
    async def descargar_planilla_cierre(self, planilla_id: int):
        """Baja el Excel de una planilla del cierre desde su snapshot.

        La planilla se pide por ``id`` (los nombres son descriptivos y no son
        una clave estable). El archivo lo arma el backend con la data
        congelada al cerrar
        (``GET /ciclos/{id}/cierres/{cierre_id}/exportar/{planilla_id}``).
        """
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo or not self.cierre_detalle_abierto:
            self.error = "No hay cierre seleccionado."
            return
        id_planilla = int(planilla_id or 0)
        if not id_planilla:
            self.error = "No hay planilla seleccionada."
            return
        self.descargando_planilla = str(id_planilla)
        self.error = ""
        yield  # spinner en el botón de la planilla
        try:
            excel = await api.exportar_cierre_excel(
                auth.token, self.id_ciclo, self.cierre_detalle_abierto, id_planilla
            )
        except api.ApiError as exc:
            self.error = exc.detail
            self.descargando_planilla = ""
            return
        self.descargando_planilla = ""
        nombre = f"planilla_{id_planilla}_{self.periodo or self.id_ciclo}.xlsx"
        yield rx.download(data=excel, filename=nombre, mime_type=XLSX_MIME)

    @rx.event
    async def cerrar_ciclo(self):
        """Cierra el ciclo (``POST /ciclos/{id}/cierre``) y refresca el hub.

        El cierre guarda el snapshot de las planillas y genera la factura y el
        asiento, así que después se recargan encabezado, cobranzas y resumen.
        """
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo:
            self.error = "No hay ciclo seleccionado."
            return
        self.cerrando = True
        self.error = ""
        yield  # spinner en el botón
        try:
            self.cierre_estado = await api.post_cierre(auth.token, self.id_ciclo)
        except api.ApiError as exc:
            self.error = exc.detail
            self.cerrando = False
            return
        self.cerrando = False
        await self._resolver_encabezado(auth.token)
        await self._cargar_cobranzas(auth.token)
        await self._recargar_resumen(auth.token)
        # El cierre genera la factura y el asiento: se persisten como
        # documentos del ciclo y la pestaña "Archivos" debe mostrarlos.
        await self._cargar_documentos(auth.token)
        # El cierre nuevo entra al historial como oficial (y desmarca el previo).
        self._limpiar_detalle_cierre()
        await self._cargar_cierres(auth.token)

    @rx.event
    async def reabrir_ciclo(self):
        """Reabre el ciclo (``DELETE /ciclos/{id}/cierre``) y refresca el hub.

        Desmarca el cierre vigente para poder corregir cuotas; el cierre
        anterior y sus snapshots quedan como historial.
        """
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo:
            self.error = "No hay ciclo seleccionado."
            return
        self.reabriendo = True
        self.error = ""
        yield
        try:
            await api.delete_cierre(auth.token, self.id_ciclo)
        except api.ApiError as exc:
            self.error = exc.detail
            self.reabriendo = False
            return
        self.reabriendo = False
        await self._cargar_cierre(auth.token)
        await self._resolver_encabezado(auth.token)
        # Reabrir solo desmarca el vigente: el cierre queda en el historial.
        self._limpiar_detalle_cierre()
        await self._cargar_cierres(auth.token)

    @rx.event
    async def descargar_asiento(self):
        """Genera el asiento contable (PDF) y dispara la descarga.

        Mismo mecanismo que ``descargar_factura``: ``rx.download`` arma un data
        URI base64, sin escribir archivos en el servidor.
        """
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo:
            self.error = "No hay ciclo seleccionado."
            return
        self.descargando_asiento = True
        self.error = ""
        yield  # spinner en el botón
        try:
            pdf = await api.post_asiento(auth.token, self.id_ciclo)
        except api.ApiError as exc:
            self.error = exc.detail
            self.descargando_asiento = False
            return
        self.descargando_asiento = False
        await self._cargar_documentos(auth.token)
        nombre = f"asiento_{self.periodo or self.id_ciclo}.pdf"
        yield rx.download(data=pdf, filename=nombre, mime_type="application/pdf")

    # --- Archivos -----------------------------------------------------------

    async def _cargar_documentos(self, token: str):
        """Helper (no event): trae los metadatos de los documentos del ciclo."""
        if not self.id_ciclo:
            self.documentos = []
            return
        try:
            self.documentos = await api.list_documentos(token, self.id_ciclo)
        except api.ApiError as exc:
            self.documentos = []
            self.error = exc.detail

    @rx.event
    async def cargar_documentos(self):
        """Refresca la lista de archivos (``GET /ciclos/{id}/documentos``)."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo:
            self.error = "No hay ciclo seleccionado."
            return
        self.documentos_cargando = True
        self.error = ""
        yield  # muestra el spinner antes de la llamada HTTP
        try:
            await self._cargar_documentos(auth.token)
        finally:
            self.documentos_cargando = False

    @rx.event
    def set_documentos_sort(self, columna: str):
        """Ordena los archivos por ``columna``; repetir alterna asc/desc."""
        if self.documentos_sort_col == columna:
            self.documentos_sort_dir = (
                "desc" if self.documentos_sort_dir == "asc" else "asc"
            )
        else:
            self.documentos_sort_col = columna
            self.documentos_sort_dir = "asc"
        self.documentos_pagina = 1

    @rx.event
    def documentos_pagina_anterior(self):
        """Va a la página anterior de la tabla de archivos."""
        if self.documentos_pagina <= 1:
            return
        self.documentos_pagina -= 1

    @rx.event
    def documentos_pagina_siguiente(self):
        """Va a la página siguiente de la tabla de archivos."""
        if self.documentos_pagina >= self.documentos_total_paginas:
            return
        self.documentos_pagina += 1

    @rx.event
    async def handle_upload(self, files: list[rx.UploadFile]):
        """Guarda el nombre del archivo elegido (drag & drop o selector)."""
        archivo = files[0] if files else None
        self.error = ""
        self.subiendo_archivo = (archivo.name or "") if archivo is not None else ""

    @rx.event
    def set_descripcion_documento(self, value: str):
        self.descripcion_documento = value

    @rx.event
    async def subir_documento(self, files: list[rx.UploadFile]):
        """Sube el archivo elegido (``POST /ciclos/{id}/documentos``).

        Los bytes viajan en el multipart que arma ``api.subir_documento``; al
        terminar se refresca la tabla de archivos.
        """
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo:
            self.error = "No hay ciclo seleccionado."
            return
        archivo = files[0] if files else None
        if archivo is None:
            self.error = "Elegí un archivo para subir."
            return
        nombre = archivo.name or "documento"
        self.subiendo = True
        self.error = ""
        yield  # spinner en el botón
        try:
            contenido = await archivo.read()
        except Exception:  # archivo ilegible/borrado
            self.error = "No se pudo leer el archivo."
            self.subiendo = False
            return
        if not contenido:
            self.error = "El archivo está vacío."
            self.subiendo = False
            return
        try:
            await api.subir_documento(
                auth.token,
                self.id_ciclo,
                contenido,
                nombre,
                self.descripcion_documento.strip(),
            )
        except api.ApiError as exc:
            self.error = exc.detail
            self.subiendo = False
            return
        self.subiendo = False
        self.subiendo_archivo = ""
        self.descripcion_documento = ""
        await self._cargar_documentos(auth.token)

    @rx.event
    async def descargar_documento(self, documento: dict):
        """Baja un documento (``GET .../documentos/{hash}``) al navegador.

        Mismo mecanismo que ``descargar_factura``: ``rx.download`` arma un data
        URI base64, sin escribir archivos en el servidor.
        """
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo:
            self.error = "No hay ciclo seleccionado."
            return
        document_hash = str(documento.get("document_hash") or "")
        if not document_hash:
            self.error = "No hay documento seleccionado."
            return
        self.descargando_documento = document_hash
        self.error = ""
        yield  # spinner en la fila
        try:
            contenido = await api.descargar_documento(
                auth.token, self.id_ciclo, document_hash
            )
        except api.ApiError as exc:
            self.error = exc.detail
            self.descargando_documento = ""
            return
        self.descargando_documento = ""
        nombre = str(documento.get("nombre") or "documento")
        mime = str(documento.get("mime") or "application/octet-stream")
        yield rx.download(data=contenido, filename=nombre, mime_type=mime)

    # --- Exportación --------------------------------------------------------

    @rx.event
    async def exportar(self, tipo: str):
        """Genera el Excel de la planilla ``tipo`` y lo baja al navegador."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo:
            self.error = "No hay ciclo seleccionado."
            return
        if tipo not in {opcion["tipo"] for opcion in EXPORTACION_TIPOS}:
            self.error = f"Tipo de exportación desconocido: {tipo}."
            return
        self.exportando = tipo
        self.error = ""
        yield  # spinner en el botón
        try:
            excel = await api.exportar_excel(auth.token, self.id_ciclo, tipo)
        except api.ApiError as exc:
            self.error = exc.detail
            self.exportando = ""
            return
        self.exportando = ""
        nombre = f"{tipo}_{self.periodo or self.id_ciclo}.xlsx"
        yield rx.download(data=excel, filename=nombre, mime_type=XLSX_MIME)

    # --- Consumos -----------------------------------------------------------

    async def _cargar_consumos(self, token: str):
        """Helper (no event): trae las tres tablas de consumos del ciclo."""
        if not self.id_ciclo:
            self.consumos_resumen = []
            self.consumos_detalle = []
            self.consumos_cobranza = []
            return
        try:
            self.consumos_resumen = await api.list_ciclo_consumos_resumen(
                token, self.id_ciclo
            )
        except api.ApiError as exc:
            self.consumos_resumen = []
            self.error = exc.detail
        try:
            self.consumos_detalle = await api.list_ciclo_consumos_detalle(
                token, self.id_ciclo
            )
        except api.ApiError as exc:
            self.consumos_detalle = []
            self.error = exc.detail
        try:
            self.consumos_cobranza = await api.list_ciclo_consumos_cobranza(
                token, self.id_ciclo
            )
        except api.ApiError as exc:
            self.consumos_cobranza = []
            self.error = exc.detail

    @rx.event
    async def cargar_consumos(self):
        """Refresca el resumen por línea y el detalle por concepto."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo:
            self.error = "No hay ciclo seleccionado."
            return
        self.consumos_cargando = True
        self.error = ""
        yield  # muestra el spinner antes de las llamadas HTTP
        try:
            await self._cargar_consumos(auth.token)
        finally:
            self.consumos_cargando = False

    @rx.event
    def set_sort_consumos_resumen(self, columna: str):
        """Ordena la tabla por línea; repetir la misma columna alterna asc/desc."""
        if self.consumos_resumen_sort_col == columna:
            self.consumos_resumen_sort_dir = (
                "desc" if self.consumos_resumen_sort_dir == "asc" else "asc"
            )
        else:
            self.consumos_resumen_sort_col = columna
            self.consumos_resumen_sort_dir = "asc"
        self.consumos_pagina = 1

    @rx.event
    def set_sort_consumos_detalle(self, columna: str):
        """Ordena la tabla por concepto; repetir la misma columna alterna asc/desc."""
        if self.consumos_detalle_sort_col == columna:
            self.consumos_detalle_sort_dir = (
                "desc" if self.consumos_detalle_sort_dir == "asc" else "asc"
            )
        else:
            self.consumos_detalle_sort_col = columna
            self.consumos_detalle_sort_dir = "asc"
        self.consumos_pagina = 1

    @rx.event
    def set_sort_consumos_cobranza(self, columna: str):
        """Ordena la tabla por cobranza; repetir la misma columna alterna asc/desc."""
        if self.consumos_cobranza_sort_col == columna:
            self.consumos_cobranza_sort_dir = (
                "desc" if self.consumos_cobranza_sort_dir == "asc" else "asc"
            )
        else:
            self.consumos_cobranza_sort_col = columna
            self.consumos_cobranza_sort_dir = "asc"
        self.consumos_pagina = 1

    @rx.event
    def set_vista_consumos(self, value: str | list[str]):
        """Cambia la vista de consumos (por línea / por concepto / por cobranza).

        El ``on_change`` de ``rx.segmented_control`` puede entregar un valor
        suelto (``type="single"``) o una lista (``type="multiple"``). Al
        cambiar de vista se limpian los selects (la búsqueda de texto se
        conserva) y se vuelve a la primera página.
        """
        if isinstance(value, list):
            value = value[0] if value else CONSUMOS_SUBVISTA_POR_LINEA
        self.consumos_vista = value or CONSUMOS_SUBVISTA_POR_LINEA
        self.consumos_filtro_condicion = TIPO_VACIO
        self.consumos_filtro_cobranzas = []
        self.consumos_cobranza_busqueda = ""
        self.consumos_filtro_plan = TIPO_VACIO
        self.consumos_filtro_concepto = TIPO_VACIO
        self.consumos_pagina = 1

    @rx.event
    def set_consumos_busqueda(self, value: str):
        """Fija el texto de búsqueda global de la pestaña Consumos."""
        self.consumos_busqueda = value or ""
        self.consumos_pagina = 1

    @rx.event
    def set_consumos_filtro_condicion(self, value: str):
        self.consumos_filtro_condicion = value or TIPO_VACIO
        self.consumos_pagina = 1

    @rx.event
    def set_consumos_cobranza_busqueda(self, value: str):
        """Búsqueda interna del combo multi-cobranza de Consumos."""
        self.consumos_cobranza_busqueda = value

    @rx.event
    def toggle_consumos_cobranza(self, value: str, checked: bool):
        """Agrega/quita una cobranza del filtro multi-selección de Consumos."""
        if checked:
            if value not in self.consumos_filtro_cobranzas:
                self.consumos_filtro_cobranzas = [
                    *self.consumos_filtro_cobranzas,
                    value,
                ]
        else:
            self.consumos_filtro_cobranzas = [
                v for v in self.consumos_filtro_cobranzas if v != value
            ]
        self.consumos_pagina = 1

    @rx.event
    def limpiar_consumos_cobranzas(self):
        """Vacía el filtro multi-cobranza y su búsqueda interna."""
        self.consumos_filtro_cobranzas = []
        self.consumos_cobranza_busqueda = ""
        self.consumos_pagina = 1

    @rx.event
    def set_consumos_filtro_plan(self, value: str):
        self.consumos_filtro_plan = value or TIPO_VACIO
        self.consumos_pagina = 1

    @rx.event
    def set_consumos_filtro_concepto(self, value: str):
        self.consumos_filtro_concepto = value or TIPO_VACIO
        self.consumos_pagina = 1

    @rx.event
    async def descargar_consumos_excel(self):
        """Baja la vista activa de consumos (con el filtro aplicado) a Excel.

        El xlsx se arma en el cliente con ``openpyxl`` a partir de las filas
        raw ya filtradas, así el archivo refleja exactamente lo que se ve.
        """
        from openpyxl import Workbook

        vista = self.consumos_vista
        if vista == CONSUMOS_SUBVISTA_POR_CONCEPTO:
            filas = _filtrar_consumos(
                self.consumos_detalle,
                texto=self.consumos_busqueda,
                condicion=TIPO_VACIO,
                cobranzas=[],
                plan=self.consumos_filtro_plan,
                concepto=self.consumos_filtro_concepto,
                vista=vista,
            )
            filas = ordenar_filas(
                filas, self.consumos_detalle_sort_col, self.consumos_detalle_sort_dir
            )
            encabezados = ["Línea", "Plan", "Concepto", "Neto", "Impuestos", "Bruto"]
            fila_export = lambda f: [  # noqa: E731
                f.get("nro_linea"),
                f.get("plan") or f.get("id_plan"),
                f.get("concepto") or f.get("id_concepto"),
                f.get("neto"),
                f.get("impuestos"),
                f.get("bruto"),
            ]
        elif vista == CONSUMOS_SUBVISTA_POR_COBRANZA:
            filas = _filtrar_consumos(
                self.consumos_cobranza,
                texto=self.consumos_busqueda,
                condicion=TIPO_VACIO,
                cobranzas=self.consumos_filtro_cobranzas,
                plan=TIPO_VACIO,
                concepto=TIPO_VACIO,
                vista=vista,
            )
            filas = ordenar_filas(
                filas, self.consumos_cobranza_sort_col, self.consumos_cobranza_sort_dir
            )
            encabezados = [
                "Código", "Cobranza", "Líneas", "Equipos",
                "Consumos Neto", "Consumos Imp.", "Consumos Total",
                "Cuotas Neto", "Cuotas Imp.", "Cuotas Total",
            ]
            fila_export = lambda f: [  # noqa: E731
                f.get("cod_cobranza"),
                f.get("cobranza"),
                f.get("lineas"),
                f.get("equipos"),
                f.get("consumos_neto"),
                f.get("consumos_impuestos"),
                f.get("consumos_bruto"),
                f.get("cuotas_neto"),
                f.get("cuotas_impuestos"),
                f.get("cuotas_bruto"),
            ]
        else:
            filas = _filtrar_consumos(
                self.consumos_resumen,
                texto=self.consumos_busqueda,
                condicion=self.consumos_filtro_condicion,
                cobranzas=self.consumos_filtro_cobranzas,
                plan=TIPO_VACIO,
                concepto=TIPO_VACIO,
                vista=CONSUMOS_SUBVISTA_POR_LINEA,
            )
            filas = ordenar_filas(
                filas, self.consumos_resumen_sort_col, self.consumos_resumen_sort_dir
            )
            encabezados = [
                "Línea", "Código", "Cobranza", "Condición",
                "Propietario", "Usuario", "Neto", "Impuestos", "Bruto",
            ]
            fila_export = lambda f: [  # noqa: E731
                f.get("nro_linea"),
                f.get("cod_cobranza"),
                f.get("cobranza"),
                f.get("condicion"),
                f.get("propietario"),
                f.get("usuario"),
                f.get("neto"),
                f.get("impuestos"),
                f.get("bruto"),
            ]

        libro = Workbook()
        hoja = libro.active
        hoja.title = "Consumos"
        hoja.append(encabezados)
        for f in filas:
            hoja.append(fila_export(f))
        buffer = io.BytesIO()
        libro.save(buffer)
        nombre = f"consumos_{vista}_{self.periodo or self.id_ciclo}.xlsx"
        yield rx.download(data=buffer.getvalue(), filename=nombre, mime_type=XLSX_MIME)

    @rx.event
    def consumos_pagina_anterior(self):
        """Va a la página anterior de la tabla de consumos."""
        if self.consumos_pagina <= 1:
            return
        self.consumos_pagina -= 1

    @rx.event
    def consumos_pagina_siguiente(self):
        """Va a la página siguiente de la tabla de consumos."""
        if self.consumos_pagina >= self.consumos_total_paginas:
            return
        self.consumos_pagina += 1

    # --- Cuotas de equipos --------------------------------------------------

    async def _cargar_cuotas(self, token: str):
        """Helper (no event): trae las cuotas de equipos del ciclo."""
        if not self.id_ciclo:
            self.cuotas = []
            return
        try:
            self.cuotas = await api.list_ciclo_cuotas(token, self.id_ciclo)
        except api.ApiError as exc:
            self.cuotas = []
            self.error = exc.detail

    @rx.event
    async def cargar_cuotas(self):
        """Refresca las cuotas de equipos (``GET /ciclos/{id}/cuotas``)."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo:
            self.error = "No hay ciclo seleccionado."
            return
        self.cuotas_cargando = True
        self.error = ""
        yield  # muestra el spinner antes de la llamada HTTP
        try:
            await self._cargar_cuotas(auth.token)
        finally:
            self.cuotas_cargando = False

    # --- Importes -----------------------------------------------------------

    async def _cargar_importes(self, token: str):
        """Helper (no event): trae los importes de factura y asiento."""
        if not self.id_ciclo:
            self.importes_factura = {}
            self.importes_asiento = {}
            return
        try:
            data = await api.get_importes(token, self.id_ciclo)
        except api.ApiError as exc:
            self.importes_factura = {}
            self.importes_asiento = {}
            self.error = exc.detail
            return
        self.importes_factura = data.get("factura") or {}
        self.importes_asiento = data.get("asiento") or {}

    @rx.event
    async def cargar_importes(self):
        """Refresca los importes (``GET /ciclos/{id}/importes``)."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.id_ciclo:
            self.error = "No hay ciclo seleccionado."
            return
        self.importes_cargando = True
        self.error = ""
        yield  # muestra el spinner antes de la llamada HTTP
        try:
            await self._cargar_importes(auth.token)
        finally:
            self.importes_cargando = False

    @rx.event
    def set_sort_cuotas(self, columna: str):
        """Ordena las cuotas por ``columna``; repetir alterna asc/desc."""
        if self.cuotas_sort_col == columna:
            self.cuotas_sort_dir = "desc" if self.cuotas_sort_dir == "asc" else "asc"
        else:
            self.cuotas_sort_col = columna
            self.cuotas_sort_dir = "asc"
        self.cuotas_pagina = 1

    @rx.event
    def cuotas_pagina_anterior(self):
        """Va a la página anterior de la tabla de cuotas."""
        if self.cuotas_pagina <= 1:
            return
        self.cuotas_pagina -= 1

    @rx.event
    def cuotas_pagina_siguiente(self):
        """Va a la página siguiente de la tabla de cuotas."""
        if self.cuotas_pagina >= self.cuotas_total_paginas:
            return
        self.cuotas_pagina += 1


class ImportarState(AuthState):
    """Importación de un ciclo desde un CSV comprimido (.gz).

    Es substate de ``AuthState`` para leer el token/rol sin round-trips.
    """

    archivo_nombre: str = ""
    forzar: bool = False
    importando: bool = False
    resultado: dict = {}
    error: str = ""
    importar_abierto: bool = False

    @rx.var
    def resultado_items(self) -> list[dict]:
        """Pares etiqueta/valor del resultado de la importación."""
        etiquetas = [
            ("ciclo_id", "Ciclo"),
            ("facturas", "Facturas"),
            ("conceptos", "Conceptos"),
            ("planes", "Planes"),
            ("lineas", "Líneas"),
            ("consumos", "Consumos"),
            ("cargos", "Cargos"),
            ("reemplazado", "Reemplazado"),
        ]
        items = []
        for clave, etiqueta in etiquetas:
            if clave not in self.resultado:
                continue
            valor = self.resultado.get(clave)
            if isinstance(valor, bool):
                valor = "Sí" if valor else "No"
            items.append({"label": etiqueta, "valor": str(valor)})
        return items

    def _limpiar_mensajes(self):
        """Helper (no event): limpia error/resultado de intentos previos."""
        self.error = ""
        self.resultado = {}

    def _validar_archivo(self, files) -> tuple[object | None, str]:
        """Helper (no event): valida que haya un único .gz; devuelve (archivo, error)."""
        archivo = files[0] if files else None
        if archivo is None:
            return None, "Elegí un archivo .gz para importar."
        nombre = archivo.name or ""
        if not nombre.lower().endswith(".gz"):
            return None, "El archivo debe ser un .gz (CSV comprimido)."
        return archivo, ""

    @rx.event
    def abrir_importar(self):
        """Abre el diálogo de importación con el formulario limpio."""
        self.importar_abierto = True
        self.archivo_nombre = ""
        self.forzar = False
        self._limpiar_mensajes()

    @rx.event
    def set_importar_abierto(self, value: bool):
        """Refleja el cierre del diálogo y limpia archivo/mensajes."""
        self.importar_abierto = value
        if not value:
            self.archivo_nombre = ""
            self.forzar = False
            self._limpiar_mensajes()

    @rx.event
    async def handle_upload(self, files: list[rx.UploadFile]):
        """Guarda el nombre del archivo elegido (drag & drop o selector)."""
        archivo, error = self._validar_archivo(files)
        if error:
            self.archivo_nombre = ""
            self.error = error
            return
        self.archivo_nombre = archivo.name or ""
        self._limpiar_mensajes()

    @rx.event
    def set_forzar(self, value: bool):
        """Activa el reemplazo forzado; sólo tiene efecto para admins."""
        self.forzar = bool(value) if self.current_role == "admin" else False

    @rx.event
    async def importar(self, files: list[rx.UploadFile]):
        """Lee el archivo y llama a ``POST /ciclos/importar``."""
        if not self.token:
            self.error = "Sesión no iniciada."
            return
        archivo, error = self._validar_archivo(files)
        if error:
            self.error = error
            return
        nombre = archivo.name or "ciclo.csv.gz"
        self.archivo_nombre = nombre
        self.importando = True
        self._limpiar_mensajes()
        yield  # spinner en el botón
        try:
            contenido = await archivo.read()
        except Exception:  # archivo ilegible/borrado
            self.error = "No se pudo leer el archivo."
            self.importando = False
            return
        if not contenido:
            self.error = "El archivo está vacío."
            self.importando = False
            return
        try:
            self.resultado = await api.importar_ciclo(
                self.token, contenido, nombre, self.forzar
            )
        except api.ApiError as exc:
            # 403 (no admin), 409 (ciclo con datos) y 422 llegan con detail.
            self.error = exc.detail
            self.importando = False
            return
        self.importando = False
        # Refresca la grilla de Inicio para que aparezca el ciclo importado.
        yield CiclosState.load


class UsuariosState(AuthState):
    """Gestión de usuarios (solo admin).

    Es substate de ``AuthState`` para leer token/rol sin round-trips. Solo
    carga datos cuando el usuario autenticado es administrador.
    """

    usuarios: list[dict] = []
    cargando: bool = False
    error: str = ""

    # Orden por columna (click en la cabecera de la tabla).
    sort_col: str = ""
    sort_dir: str = "asc"

    # Diálogo de alta.
    nuevo_abierto: bool = False
    nuevo_username: str = ""
    nuevo_password: str = ""
    nuevo_role: str = "user"
    nuevo_guardando: bool = False
    nuevo_error: str = ""

    # Diálogo de cambio de contraseña.
    cambiando_password: bool = False
    password_id: int = 0
    password_username: str = ""
    password_nueva: str = ""
    password_guardando: bool = False
    password_error: str = ""

    @rx.event
    async def load(self):
        """Trae los usuarios si hay sesión y el rol es admin."""
        if not self.token:
            self.usuarios = []
            self.error = ""
            return
        if not self.es_admin:
            self.usuarios = []
            self.error = ""
            return
        self.cargando = True
        self.error = ""
        yield  # muestra el spinner antes de la llamada HTTP
        try:
            self.usuarios = await api.list_usuarios(self.token)
        except api.ApiError as exc:
            self.usuarios = []
            self.error = exc.detail
        finally:
            self.cargando = False

    # --- Orden por columna -------------------------------------------------

    @rx.var
    def usuarios_ordenados(self) -> list[dict]:
        """Usuarios ordenados por la columna activa."""
        return ordenar_filas(self.usuarios, self.sort_col, self.sort_dir)

    @rx.event
    def set_sort(self, columna: str):
        """Ordena por ``columna``; repetir la misma columna alterna asc/desc."""
        if self.sort_col == columna:
            self.sort_dir = "desc" if self.sort_dir == "asc" else "asc"
        else:
            self.sort_col = columna
            self.sort_dir = "asc"

    # --- Alta --------------------------------------------------------------

    def _reset_nuevo(self):
        """Helper (no event): deja el formulario de alta vacío y cerrado."""
        self.nuevo_abierto = False
        self.nuevo_username = ""
        self.nuevo_password = ""
        self.nuevo_role = "user"
        self.nuevo_guardando = False
        self.nuevo_error = ""

    @rx.event
    def abrir_nuevo(self):
        self._reset_nuevo()
        self.nuevo_abierto = True

    @rx.event
    def cerrar_nuevo(self):
        self._reset_nuevo()

    @rx.event
    def set_nuevo_abierto(self, value: bool):
        """Sincroniza el ``open`` del diálogo de alta."""
        if value:
            self.nuevo_abierto = True
        else:
            self._reset_nuevo()

    @rx.event
    def set_nuevo_username(self, value: str):
        self.nuevo_username = value

    @rx.event
    def set_nuevo_password(self, value: str):
        self.nuevo_password = value

    @rx.event
    def set_nuevo_role(self, value: str):
        self.nuevo_role = value

    @rx.event
    async def guardar_nuevo(self):
        """Crea el usuario con ``POST /usuarios`` y recarga la tabla."""
        if not self.token:
            self.nuevo_error = "Sesión no iniciada."
            return
        username = self.nuevo_username.strip()
        if not username:
            self.nuevo_error = "Ingresá el nombre de usuario."
            return
        if len(username) < 3:
            self.nuevo_error = "El usuario debe tener al menos 3 caracteres."
            return
        if not self.nuevo_password:
            self.nuevo_error = "Ingresá la contraseña."
            return
        if len(self.nuevo_password) < 8:
            self.nuevo_error = "La contraseña debe tener al menos 8 caracteres."
            return
        self.nuevo_guardando = True
        self.nuevo_error = ""
        yield  # spinner en el botón Guardar
        try:
            await api.create_usuario(
                self.token,
                {
                    "username": username,
                    "password": self.nuevo_password,
                    "role": self.nuevo_role,
                },
            )
        except api.ApiError as exc:
            # 409 (username ya existe) y 422 (password inválida) llegan con detail.
            self.nuevo_error = exc.detail
            self.nuevo_guardando = False
            return
        self._reset_nuevo()
        yield UsuariosState.load

    # --- Cambio de contraseña ---------------------------------------------

    def _reset_password(self):
        """Helper (no event): cierra y limpia el diálogo de contraseña."""
        self.cambiando_password = False
        self.password_id = 0
        self.password_username = ""
        self.password_nueva = ""
        self.password_guardando = False
        self.password_error = ""

    @rx.event
    def abrir_password(self, usuario: dict):
        """Prellena el diálogo con el usuario de la fila clickeada."""
        self.password_id = int(usuario.get("id") or 0)
        self.password_username = str(usuario.get("username") or "")
        self.password_nueva = ""
        self.cambiando_password = True
        self.password_error = ""

    @rx.event
    def cerrar_password(self):
        self._reset_password()

    @rx.event
    def set_cambiando_password(self, value: bool):
        """Sincroniza el ``open`` del diálogo de contraseña."""
        if value:
            self.cambiando_password = True
        else:
            self._reset_password()

    @rx.event
    def set_password_nueva(self, value: str):
        self.password_nueva = value

    @rx.event
    async def guardar_password(self):
        """Cambia la contraseña con ``PUT /usuarios/{id}/password``."""
        if not self.token:
            self.password_error = "Sesión no iniciada."
            return
        if not self.password_nueva:
            self.password_error = "Ingresá la nueva contraseña."
            return
        if len(self.password_nueva) < 8:
            self.password_error = "La contraseña debe tener al menos 8 caracteres."
            return
        self.password_guardando = True
        self.password_error = ""
        yield  # spinner en el botón Guardar
        try:
            await api.update_usuario_password(
                self.token, self.password_id, {"password": self.password_nueva}
            )
        except api.ApiError as exc:
            # 404 (usuario inexistente) y 422 (password inválida) llegan con detail.
            self.password_error = exc.detail
            self.password_guardando = False
            return
        self._reset_password()
        yield UsuariosState.load


class EquiposState(rx.State):
    """Listado, alta y edición de equipos (dispositivos que se pagan en cuotas).

    La gestión de cuotas vive en el diálogo de edición: acá hay listado +
    alta/edición. El alta puede generar N cuotas uniformes con el campo
    "Cantidad de cuotas" (el backend las crea); la edición NO genera cuotas. Los
    campos derivados (``aniomes_ultima_cuota``, ``cant_cuotas``) no se editan
    desde este formulario.

    En la edición las cuotas se stagean (S9): agregar/editar/eliminar/recalcular
    solo mutan la copia local ``edit_cuotas`` (nunca llaman a la API de cuotas);
    "Guardar" persiste equipo + cuotas no pagadas con ``PUT /equipos/{id}/cuotas``
    y "Cancelar" descarta todo.
    """

    equipos: list[dict] = []
    lineas_opciones: list[dict] = []
    cobranzas_opciones: list[dict] = []
    cargando: bool = False
    error: str = ""

    # Filtros de la tabla.
    busqueda: str = ""
    filtro_condicion: str = TIPO_VACIO
    filtro_cobranzas: list[str] = []
    cobranza_busqueda: str = ""
    # Filtro técnico por id, para la apertura form→form (``?equipo_id=``): deja
    # la tabla en el equipo pedido. No tiene control visible, así que cualquier
    # cambio de filtro lo limpia (ver ``_limpiar_filtro_id``).
    filtro_equipo_id: int = 0

    # Orden por columna (click en la cabecera de la tabla).
    sort_col: str = ""
    sort_dir: str = "asc"

    # Paginación.
    pagina: int = 1
    por_pagina: int = 10

    # Diálogo de alta.
    nuevo_abierto: bool = False
    nuevo_linea: str = TIPO_VACIO
    # Buscador de línea del alta (popover + filtro mientras se tipea):
    # ``nuevo_linea_busqueda`` es el término y ``nuevo_linea_combo_abierto`` el
    # estado controlado del popover, que se cierra al elegir.
    nuevo_linea_busqueda: str = ""
    nuevo_linea_combo_abierto: bool = False
    nuevo_descripcion: str = ""
    nuevo_nro_serie: str = ""
    nuevo_cobranza: str = TIPO_VACIO
    # Buscador de cobranza del alta (popover + filtro al tipear; única opción).
    nuevo_cobranza_busqueda: str = ""
    nuevo_cobranza_combo_abierto: bool = False
    nuevo_condicion: str = TIPO_VACIO
    # Primera cuota: ``value`` del combo de ciclos (el ``AAAAMM`` como string,
    # p. ej. "202601") o TIPO_VACIO. El payload lo manda como entero en
    # ``aniomes_primera_cuota``, que es lo que espera la API.
    nuevo_aniomes: str = TIPO_VACIO
    nuevo_valor_neto: str = ""
    nuevo_valor_impuestos: str = ""
    nuevo_valor_bruto: str = ""
    # Porcentaje de impuestos editable (S2): con esto se derivan los otros dos
    # montos al tipear cualquiera de los tres (o el propio porcentaje).
    nuevo_impuestos_pct: str = IMPUESTOS_PCT_DEFAULT
    # Cuotas uniformes a generar en el alta (S3): vacío = no generar.
    nuevo_cant_cuotas: str = ""
    # Previsualización editable de esas cuotas (S6): una fila por cuota con
    # ``nro`` y ``periodo`` de solo lectura y los montos como strings, para
    # poder corregirlos antes de guardar. ``rx.field`` evita compartir la lista
    # entre instancias del estado.
    nuevo_cuotas: list[dict] = rx.field(default_factory=list)
    nuevo_guardando: bool = False
    nuevo_error: str = ""

    # Diálogo de edición.
    editando: bool = False
    edit_id: int = 0
    edit_descripcion: str = ""
    edit_nro_serie: str = ""
    edit_cobranza: str = TIPO_VACIO
    # Buscador de cobranza de la edición (popover + filtro al tipear; única opción).
    edit_cobranza_busqueda: str = ""
    edit_cobranza_combo_abierto: bool = False
    edit_condicion: str = TIPO_VACIO
    edit_aniomes: str = TIPO_VACIO
    edit_valor_neto: str = ""
    edit_valor_impuestos: str = ""
    edit_valor_bruto: str = ""
    # Porcentaje de impuestos editable de la edición (S2). El equipo no guarda
    # el porcentaje: siempre arranca en el default.
    edit_impuestos_pct: str = IMPUESTOS_PCT_DEFAULT
    edit_cuotas: list[dict] = []
    edit_guardando: bool = False
    # Panel read-only "Línea" del diálogo de edición: datos de la línea del
    # equipo resueltos contra las líneas ya cargadas (no se editan acá).
    edit_linea_nro: str = ""
    edit_linea_encontrada: bool = False
    edit_linea_propietario: str = ""
    edit_linea_cobranza_cod: str = ""
    edit_linea_cobranza_nombre: str = ""
    edit_linea_condicion: str = ""

    # Ciclos cargados: alimentan el combo de ciclo del alta de cuota y el de
    # "Primera cuota" del alta y la edición.
    cuota_ciclos_opciones: list[dict] = []

    # Gestión de cuotas dentro del diálogo de edición.
    cuota_nuevo_abierto: bool = False
    cuota_nuevo_ciclo_id: str = TIPO_VACIO
    cuota_nuevo_neto: str = ""
    cuota_nuevo_impuestos: str = ""
    cuota_nuevo_bruto: str = ""
    cuota_nuevo_guardando: bool = False
    cuota_nuevo_error: str = ""
    cuota_edit_ciclo_id: int = 0
    cuota_edit_neto: str = ""
    cuota_edit_impuestos: str = ""
    cuota_edit_bruto: str = ""
    cuota_edit_guardando: bool = False
    # Recálculo de las cuotas no pagadas (S8): el botón pide confirmación inline
    # (mismo patrón que ``cuota_nuevo_abierto``) y el handler reemplaza
    # ``edit_cuotas`` con la lista que devuelve la API.
    recalcular_confirmando: bool = False
    recalcular_guardando: bool = False

    @rx.var
    def lineas_opciones_select(self) -> list[dict]:
        """Opciones del buscador de línea (alta).

        ``value`` = id de la línea; ``label`` = "nro · propietario · cod
        cobranza" para poder tipear cualquiera de los tres; ``cobranza_id`` y
        ``condicion`` quedan a mano para autocompletar la cobranza y la
        condición del equipo al elegir (S7).
        """
        return [
            {
                "value": str(linea.get("id")),
                "label": _etiqueta_linea(linea),
                "cobranza_id": str((linea.get("cobranza") or {}).get("id") or ""),
                "condicion": str(linea.get("condicion") or ""),
            }
            for linea in self.lineas_opciones
        ]

    @rx.var
    def lineas_buscador_opciones(self) -> list[dict]:
        """Opciones del buscador de línea, acotadas por lo que se tipea."""
        termino = self.nuevo_linea_busqueda.strip().lower()
        if not termino:
            return self.lineas_opciones_select
        return [
            opcion
            for opcion in self.lineas_opciones_select
            if termino in opcion["label"].lower()
        ]

    @rx.var
    def nuevo_linea_etiqueta(self) -> str:
        """Label de la línea elegida en el alta (texto del trigger)."""
        if self.nuevo_linea == TIPO_VACIO:
            return ""
        for opcion in self.lineas_opciones_select:
            if opcion["value"] == self.nuevo_linea:
                return opcion["label"]
        return ""

    @rx.var
    def edit_linea_cobranza_etiqueta(self) -> str:
        """"cod — nombre" de la cobranza de la línea, o "—" si no tiene."""
        if self.edit_linea_cobranza_cod and self.edit_linea_cobranza_nombre:
            return f"{self.edit_linea_cobranza_cod} — {self.edit_linea_cobranza_nombre}"
        return self.edit_linea_cobranza_cod or self.edit_linea_cobranza_nombre or "—"

    @rx.var
    def cobranza_opciones_select(self) -> list[dict]:
        """Opciones del select de cobranza: value = id, label legible."""
        return [
            {
                "value": str(c.get("id")),
                "label": f"{c.get('cod_cobranza') or ''} — {c.get('cobranza') or ''}",
            }
            for c in self.cobranzas_opciones
        ]

    @rx.var
    def nuevo_cobranza_opciones(self) -> list[dict]:
        """Opciones del buscador de cobranza del alta, filtradas al tipear."""
        termino = self.nuevo_cobranza_busqueda.strip().lower()
        if not termino:
            return self.cobranza_opciones_select
        return [
            c for c in self.cobranza_opciones_select if termino in c["label"].lower()
        ]

    @rx.var
    def edit_cobranza_opciones(self) -> list[dict]:
        """Opciones del buscador de cobranza de la edición, filtradas al tipear."""
        termino = self.edit_cobranza_busqueda.strip().lower()
        if not termino:
            return self.cobranza_opciones_select
        return [
            c for c in self.cobranza_opciones_select if termino in c["label"].lower()
        ]

    @rx.var
    def nuevo_cobranza_etiqueta(self) -> str:
        """Label de la cobranza elegida en el alta (texto del trigger)."""
        return self._etiqueta_cobranza(self.nuevo_cobranza)

    @rx.var
    def edit_cobranza_etiqueta(self) -> str:
        """Label de la cobranza elegida en la edición (texto del trigger)."""
        return self._etiqueta_cobranza(self.edit_cobranza)

    def _etiqueta_cobranza(self, valor: str) -> str:
        """Label legible de un id de cobranza, o "" si no hay selección."""
        if valor == TIPO_VACIO:
            return ""
        for opcion in self.cobranza_opciones_select:
            if opcion["value"] == valor:
                return opcion["label"]
        return ""

    @rx.var
    def cobranza_filtro_opciones(self) -> list[dict]:
        """Opciones del combo multi-cobranza, acotadas por la búsqueda interna."""
        termino = self.cobranza_busqueda.strip().lower()
        if not termino:
            return self.cobranza_opciones_select
        return [
            c for c in self.cobranza_opciones_select if termino in c["label"].lower()
        ]

    @rx.var
    def cobranza_filtro_resumen(self) -> str:
        if not self.filtro_cobranzas:
            return "Cobranzas (todas)"
        return f"Cobranzas ({len(self.filtro_cobranzas)})"

    @rx.var
    def equipos_filtrados(self) -> list[dict]:
        """Aplica los filtros y aplana línea/cobranza para la tabla."""
        filas = self.equipos
        if self.filtro_equipo_id:
            filas = [
                e for e in filas if int(e.get("id") or 0) == self.filtro_equipo_id
            ]
        if self.filtro_condicion != TIPO_VACIO:
            filas = [e for e in filas if e.get("condicion") == self.filtro_condicion]
        if self.filtro_cobranzas:
            seleccion = set(self.filtro_cobranzas)
            filas = [
                e
                for e in filas
                if str((e.get("cobranza") or {}).get("id") or "") in seleccion
            ]
        consulta = self.busqueda.strip().lower()
        if consulta:
            filas = [
                e
                for e in filas
                if consulta in str(e.get("descripcion") or "").lower()
                or consulta in str(e.get("nro_serie") or "").lower()
                or consulta
                in str((e.get("linea") or {}).get("nro_linea") or "").lower()
                or consulta
                in str((e.get("cobranza") or {}).get("cod_cobranza") or "").lower()
                or consulta in str(e.get("condicion") or "").lower()
            ]
        return [
            {
                **e,
                "linea_nro": (e.get("linea") or {}).get("nro_linea") or "",
                "cobranza_codigo": (e.get("cobranza") or {}).get("cod_cobranza") or "",
            }
            for e in filas
        ]

    @rx.var
    def total_filtrados(self) -> int:
        return len(self.equipos_filtrados)

    @rx.var
    def total_paginas(self) -> int:
        if self.por_pagina <= 0:
            return 1
        return max(1, -(-self.total_filtrados // self.por_pagina))

    @rx.var
    def equipos_ordenados(self) -> list[dict]:
        """Equipos filtrados, ordenados por la columna activa."""
        return ordenar_filas(self.equipos_filtrados, self.sort_col, self.sort_dir)

    @rx.var
    def equipos_pagina(self) -> list[dict]:
        inicio = (self.pagina - 1) * self.por_pagina
        return self.equipos_ordenados[inicio : inicio + self.por_pagina]

    @rx.var
    def edit_cuotas_filas(self) -> list[dict]:
        """Cuotas del equipo en edición, con rótulo/monto ya formateados.

        El rótulo ``nro de cant`` se recalcula desde el orden LOCAL (``ciclo``
        ascendente) y no desde ``nro_cuota``/``cant_cuotas`` del backend: como
        las altas y bajas se stagean (S9), esos valores quedan viejos hasta que
        "Guardar" devuelve la lista canónica.
        """
        ordenadas = sorted(
            self.edit_cuotas,
            key=lambda cuota: (
                int(cuota.get("ciclo") or 0),
                int(cuota.get("ciclo_id") or 0),
            ),
        )
        cant = len(ordenadas)
        return [
            {
                "ciclo_id": int(cuota.get("ciclo_id") or 0),
                "rotulo": f"{indice + 1} de {cant}" if cant else "—",
                "ciclo": str(cuota.get("ciclo") or "—"),
                "bruto": _formatear_monto(cuota.get("bruto")),
                "neto": cuota.get("neto"),
                "impuestos": cuota.get("impuestos"),
                "bruto_raw": cuota.get("bruto"),
                "pagada": bool(cuota.get("pagada")),
            }
            for indice, cuota in enumerate(ordenadas)
        ]

    @rx.var
    def edit_cuotas_no_pagadas(self) -> int:
        """Cantidad de cuotas del equipo sin ciclo cerrado (S8)."""
        return sum(1 for cuota in self.edit_cuotas if not cuota.get("pagada"))

    @rx.var
    def hay_cuotas_no_pagadas(self) -> bool:
        """Habilita "Recalcular": sin cuotas pendientes no hay nada que repartir."""
        return self.edit_cuotas_no_pagadas > 0

    @rx.var
    def recalcular_confirmacion(self) -> str:
        """Aviso de la confirmación del recálculo (S8), con el conteo real."""
        cant = self.edit_cuotas_no_pagadas
        if cant == 0:
            return "No hay cuotas no pagadas para recalcular."
        rotulo = "cuota no pagada" if cant == 1 else "cuotas no pagadas"
        return f"Se van a recalcular {cant} {rotulo}; las pagadas no cambian."

    @rx.var
    def cuota_ciclos_opciones_select(self) -> list[dict]:
        """Opciones del select de ciclo para el alta de cuota."""
        return [
            {"value": str(c.get("id")), "label": str(c.get("anio_mes") or "")}
            for c in self.cuota_ciclos_opciones
        ]

    @rx.var
    def primera_cuota_opciones(self) -> list[dict]:
        """Opciones del combo "Primera cuota" (alta y edición).

        ``value`` es el ``AAAAMM`` como string (no el id del ciclo): el payload
        lo manda como entero en ``aniomes_primera_cuota``. Un equipo viejo puede
        tener una primera cuota que no es un ciclo cargado; se agrega como
        opción extra para no perder el valor al editar.
        """
        opciones = [
            {
                "value": str(ciclo.get("anio_mes")),
                "label": (
                    f"{int(ciclo.get('anio') or 0)}-{int(ciclo.get('mes') or 0):02d}"
                ),
            }
            for ciclo in self.cuota_ciclos_opciones
            if ciclo.get("anio_mes")
        ]
        cargados = {opcion["value"] for opcion in opciones}
        for actual in (self.nuevo_aniomes, self.edit_aniomes):
            if actual and actual != TIPO_VACIO and actual not in cargados:
                opciones.append({"value": actual, "label": f"{actual} (sin ciclo)"})
                cargados.add(actual)
        return opciones

    @rx.var
    def nuevo_redondeo_aviso(self) -> str:
        """Aviso informativo del redondeo que absorbe la cuota 1 (S4).

        El reparto uniforme usa ``base = round(total / N, 2)`` y deja la cuota 1
        en ``total - (N - 1) * base``, así la suma cuadra exacto con el total;
        la diferencia contra una cuota uniforme se avisa por concepto. Es solo
        informativo: no bloquea el guardado.
        """
        cant = self._cant_cuotas_valida()
        if cant is None:
            return ""
        ajustes: list[str] = []
        for concepto, texto in (
            ("neto", self.nuevo_valor_neto),
            ("impuestos", self.nuevo_valor_impuestos),
            ("bruto", self.nuevo_valor_bruto),
        ):
            valor = self._parsear_float(texto)
            if valor is None:
                continue
            base, cuota_1 = self._partir_centavos(valor, cant)
            diferencia = cuota_1 - base
            if diferencia:
                ajustes.append(f"{diferencia / 100:+.2f} en {concepto}")
        if not ajustes:
            return ""
        return f"Redondeo: la cuota 1 lleva {', '.join(ajustes)}."

    @rx.event
    async def load(self):
        """Trae equipos, líneas (select alta) y cobranzas (select + filtro)."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.equipos = []
            self.lineas_opciones = []
            self.cobranzas_opciones = []
            self.error = ""
            return
        self.cargando = True
        self.error = ""
        yield
        try:
            self.equipos = await api.list_equipos(auth.token)
        except api.ApiError as exc:
            self.equipos = []
            self.error = exc.detail
        try:
            self.lineas_opciones = await api.list_lineas(auth.token)
        except api.ApiError:
            self.lineas_opciones = []
        try:
            self.cobranzas_opciones = await api.list_cobranzas(auth.token)
        except api.ApiError:
            self.cobranzas_opciones = []
        self.cargando = False

    # --- Apertura form→form desde otra página -------------------------------

    def _equipo_id_de_url(self) -> int:
        """Helper (no event): equipo pedido por query param de la URL.

        Mismo criterio que ``LineasState._nro_linea_de_url``: el cliente manda
        los params en ``router_data.query``, que Reflex deja en
        ``rx_router_page.params``. Devuelve ``0`` si no viene el param.
        """
        params = getattr(self.rx_router_page, "params", None) or {}
        try:
            return int(str(params.get("equipo_id", "")).strip())
        except ValueError:
            return 0

    def _reset_filtros(self):
        """Helper (no event): deja los filtros de la tabla en sus valores
        iniciales para que el equipo pedido por URL quede visible."""
        self.busqueda = ""
        self.filtro_condicion = TIPO_VACIO
        self.filtro_cobranzas = []
        self.cobranza_busqueda = ""
        self.filtro_equipo_id = 0

    def _limpiar_filtro_id(self):
        """Helper (no event): suelta el filtro por id en cuanto el usuario toca
        un filtro visible, para no dejarle la tabla acotada sin control."""
        self.filtro_equipo_id = 0

    @rx.event
    async def abrir_desde_url(self):
        """Apertura form→form: lee ``?equipo_id=`` de la URL, deja la tabla en
        ese equipo y abre su diálogo de edición.

        Va registrado como ``on_load`` (después de ``load``), así corre una sola
        vez por navegación y no se re-dispara cuando ``load`` se reinvoca desde
        otros handlers (p. ej. ``guardar_edicion``). Es ``async`` porque
        ``abrir_edicion`` lo es: se espera en vez de devolverla como evento.
        """
        equipo_id = self._equipo_id_de_url()
        if not equipo_id:
            return
        fila = next(
            (e for e in self.equipos if int(e.get("id") or 0) == equipo_id),
            None,
        )
        if fila is None:
            # Sin error si no hay datos: pudo ser un load sin sesión.
            if self.equipos:
                self.error = f"No se encontró el equipo {equipo_id}."
            return
        self._reset_filtros()
        self.filtro_equipo_id = equipo_id
        self.pagina = 1
        await self.abrir_edicion(fila)

    # --- Filtros ------------------------------------------------------------

    @rx.event
    def set_busqueda(self, value: str):
        self._limpiar_filtro_id()
        self.busqueda = value
        self.pagina = 1

    @rx.event
    def set_filtro_condicion(self, value: str):
        self._limpiar_filtro_id()
        self.filtro_condicion = value
        self.pagina = 1

    @rx.event
    def set_cobranza_busqueda(self, value: str):
        self.cobranza_busqueda = value

    @rx.event
    def toggle_cobranza_filtro(self, value: str, checked: bool):
        self._limpiar_filtro_id()
        if checked:
            if value not in self.filtro_cobranzas:
                self.filtro_cobranzas = [*self.filtro_cobranzas, value]
        else:
            self.filtro_cobranzas = [v for v in self.filtro_cobranzas if v != value]
        self.pagina = 1

    @rx.event
    def limpiar_cobranzas_filtro(self):
        self._limpiar_filtro_id()
        self.filtro_cobranzas = []
        self.cobranza_busqueda = ""
        self.pagina = 1

    @rx.event
    def set_sort(self, columna: str):
        """Ordena por ``columna``; repetir la misma columna alterna asc/desc."""
        if self.sort_col == columna:
            self.sort_dir = "desc" if self.sort_dir == "asc" else "asc"
        else:
            self.sort_col = columna
            self.sort_dir = "asc"
        self.pagina = 1

    # --- Paginación ---------------------------------------------------------

    @rx.event
    def pagina_anterior(self):
        if self.pagina <= 1:
            return
        self.pagina -= 1

    @rx.event
    def pagina_siguiente(self):
        if self.pagina >= self.total_paginas:
            return
        self.pagina += 1

    # --- Alta ---------------------------------------------------------------

    def _reset_nuevo(self):
        self.nuevo_abierto = False
        self.nuevo_linea = TIPO_VACIO
        self.nuevo_linea_busqueda = ""
        self.nuevo_linea_combo_abierto = False
        self.nuevo_descripcion = ""
        self.nuevo_nro_serie = ""
        self.nuevo_cobranza = TIPO_VACIO
        self.nuevo_cobranza_busqueda = ""
        self.nuevo_cobranza_combo_abierto = False
        self.nuevo_condicion = TIPO_VACIO
        self.nuevo_aniomes = TIPO_VACIO
        self.nuevo_valor_neto = ""
        self.nuevo_valor_impuestos = ""
        self.nuevo_valor_bruto = ""
        self.nuevo_impuestos_pct = IMPUESTOS_PCT_DEFAULT
        self.nuevo_cant_cuotas = ""
        self.nuevo_cuotas = []
        self.nuevo_guardando = False
        self.nuevo_error = ""
        self.cuota_ciclos_opciones = []

    @rx.event
    async def abrir_nuevo(self):
        """Abre el alta vacía y carga los ciclos del combo "Primera cuota"."""
        self._reset_nuevo()
        self.nuevo_abierto = True
        auth = await self.get_state(AuthState)
        if not auth.token:
            return
        await self._cargar_ciclos(auth.token)

    @rx.event
    def set_nuevo_abierto(self, value: bool):
        if value:
            self.nuevo_abierto = True
        else:
            self._reset_nuevo()

    @rx.event
    def set_nuevo_linea(self, value: str):
        self.nuevo_linea = value

    @rx.event
    def set_nuevo_linea_busqueda(self, value: str):
        self.nuevo_linea_busqueda = value

    @rx.event
    def set_nuevo_linea_combo_abierto(self, value: bool):
        """Abre/cierra el buscador de línea; al cerrar limpia la búsqueda."""
        self.nuevo_linea_combo_abierto = value
        if not value:
            self.nuevo_linea_busqueda = ""

    @rx.event
    def elegir_linea_nueva(self, value: str):
        """Elige la línea del alta y autocompleta cobranza y condición (S7).

        La cobranza y la condición quedan editables: son solo los valores
        iniciales, tomados de la línea. Si la línea no tiene cobranza o
        condición, el combo correspondiente queda sin selección.
        Elegir cierra el buscador y limpia su término.
        """
        self.nuevo_linea = value
        opcion = next(
            (o for o in self.lineas_opciones_select if o["value"] == value), None
        )
        self.nuevo_cobranza = (opcion or {}).get("cobranza_id") or TIPO_VACIO
        self.nuevo_condicion = (opcion or {}).get("condicion") or TIPO_VACIO
        self.nuevo_linea_busqueda = ""
        self.nuevo_linea_combo_abierto = False

    @rx.event
    def set_nuevo_descripcion(self, value: str):
        self.nuevo_descripcion = value

    @rx.event
    def set_nuevo_nro_serie(self, value: str):
        self.nuevo_nro_serie = value

    @rx.event
    def set_nuevo_cobranza(self, value: str):
        self.nuevo_cobranza = value

    @rx.event
    def set_nuevo_cobranza_busqueda(self, value: str):
        self.nuevo_cobranza_busqueda = value

    @rx.event
    def set_nuevo_cobranza_combo_abierto(self, value: bool):
        self.nuevo_cobranza_combo_abierto = value
        if not value:
            self.nuevo_cobranza_busqueda = ""

    @rx.event
    def elegir_nuevo_cobranza(self, value: str):
        self.nuevo_cobranza = value
        self.nuevo_cobranza_busqueda = ""
        self.nuevo_cobranza_combo_abierto = False

    @rx.event
    def set_nuevo_condicion(self, value: str):
        self.nuevo_condicion = value

    @rx.event
    def set_nuevo_aniomes(self, value: str):
        self.nuevo_aniomes = value
        self._recalcular_cuotas()

    @rx.event
    def set_nuevo_cant_cuotas(self, value: str):
        self.nuevo_cant_cuotas = value
        self._recalcular_cuotas()

    @rx.event
    def set_nuevo_impuestos_pct(self, value: str):
        """Guarda el % de impuestos del alta (S2).

        No recalcula nada: los montos se derivan solo al apretar "Calcular",
        así se pueden editar los montos de forma independiente.
        """
        self.nuevo_impuestos_pct = value

    @rx.event
    def set_nuevo_valor_neto(self, value: str):
        """Guarda el neto; los otros montos no se tocan (edición libre)."""
        self.nuevo_valor_neto = value
        self._recalcular_cuotas()

    @rx.event
    def set_nuevo_valor_impuestos(self, value: str):
        """Guarda los impuestos; los otros montos no se tocan (edición libre)."""
        self.nuevo_valor_impuestos = value
        self._recalcular_cuotas()

    @rx.event
    def set_nuevo_valor_bruto(self, value: str):
        """Guarda el bruto; los otros montos no se tocan (edición libre)."""
        self.nuevo_valor_bruto = value
        self._recalcular_cuotas()

    @rx.event
    def set_cuota_preview(self, nro: str, campo: str, valor: str):
        """Edita una celda de la previsualización de cuotas (S6).

        ``nro`` es el número de cuota de la fila (1..N) y ``campo`` el concepto
        editado (``neto``, ``impuestos`` o ``bruto``); el número y el periodo
        quedan de solo lectura. Los montos editados son los que se mandan al
        backend al guardar.
        """
        if campo not in ("neto", "impuestos", "bruto"):
            return
        try:
            indice = int(nro) - 1
        except (TypeError, ValueError):
            return
        if not 0 <= indice < len(self.nuevo_cuotas):
            return
        filas = [dict(fila) for fila in self.nuevo_cuotas]
        filas[indice][campo] = valor
        self.nuevo_cuotas = filas

    def _parsear_float(self, texto: str) -> float | None:
        texto = (texto or "").strip().replace(",", ".")
        if not texto:
            return None
        try:
            return float(texto)
        except ValueError:
            return None

    def _cant_cuotas_valida(self) -> int | None:
        """Cantidad de cuotas como entero > 0, o ``None`` si está vacía/inválida."""
        texto = (self.nuevo_cant_cuotas or "").strip()
        if texto.isdigit() and int(texto) > 0:
            return int(texto)
        return None

    def _centavos(self, valor: float) -> int:
        """Monto en centavos enteros (mismo criterio que el backend)."""
        return round(valor * 100)

    def _base_cuota_centavos(self, total_centavos: int, cant: int) -> int:
        """``total // cant`` en centavos (floor), igual que el backend.

        El backend reparte con ``divmod(centavos_total, cant_cuotas)``: ``base``
        es el cociente entero (floor) y el resto se suma a la cuota 1. Acá se
        devuelve el mismo ``base`` para que la previsualización coincida exacto.
        """
        return total_centavos // cant

    def _partir_centavos(self, valor: float, cant: int) -> tuple[int, int]:
        """Parte ``valor`` en ``cant`` cuotas: ``(base, cuota 1)`` en centavos.

        Mismo criterio que el backend (S4): ``base = total // cant`` (floor) y
        la cuota 1 absorbe el resto (``base + resto``), así la suma de las
        cuotas cuadra exacto con el total. Se opera en centavos enteros para
        no arrastrar el ruido del float.
        """
        total = self._centavos(valor)
        base = self._base_cuota_centavos(total, cant)
        return base, total - (cant - 1) * base

    def _recalcular_cuotas(self):
        """Helper (no event): regenera ``nuevo_cuotas`` desde los totales.

        Aplica el mismo reparto que el backend (la cuota 1 absorbe la
        diferencia del redondeo) para que la previsualización muestre lo que se
        va a guardar. Sin cantidad de cuotas o primera cuota válidas la
        previsualización queda vacía. Después de generarla el usuario puede
        editar cada celda (S6); volver a tocar un total la regenera.
        """
        cant = self._cant_cuotas_valida()
        aniomes = (self.nuevo_aniomes or "").strip()
        if cant is None or not (aniomes.isdigit() and len(aniomes) == 6):
            self.nuevo_cuotas = []
            return
        anio, mes = divmod(int(aniomes), 100)
        conceptos = {
            "neto": self._parsear_float(self.nuevo_valor_neto),
            "impuestos": self._parsear_float(self.nuevo_valor_impuestos),
            "bruto": self._parsear_float(self.nuevo_valor_bruto),
        }
        repartos = {
            campo: self._partir_centavos(valor, cant)
            for campo, valor in conceptos.items()
            if valor is not None
        }
        filas: list[dict] = []
        for i in range(cant):
            total_meses = anio * 12 + (mes - 1) + i
            anio_fila, mes_fila = divmod(total_meses, 12)
            fila = {
                "nro": str(i + 1),
                "periodo": f"{anio_fila}-{mes_fila + 1:02d}",
            }
            for campo, valor in conceptos.items():
                if valor is None:
                    fila[campo] = ""
                    continue
                base, cuota_1 = repartos[campo]
                fila[campo] = f"{(base if i else cuota_1) / 100:.2f}"
            filas.append(fila)
        self.nuevo_cuotas = filas

    def _cuotas_para_payload(self) -> list[dict] | None:
        """Helper (no event): array ``cuotas`` del payload del alta (S6).

        Una fila por cuota, en orden 1..N, con los montos tal como quedaron en
        la previsualización (editados o no). Devuelve ``None`` si alguna fila
        tiene un monto no numérico: el alta avisa y no manda montos rotos.
        """
        cuotas: list[dict] = []
        for fila in self.nuevo_cuotas:
            montos: dict[str, float] = {}
            for campo, clave in (
                ("neto", "monto_cuota_neto"),
                ("impuestos", "monto_cuota_impuestos"),
                ("bruto", "monto_cuota_bruto"),
            ):
                valor = self._parsear_float(fila.get(campo, ""))
                if valor is None:
                    return None
                montos[clave] = valor
            cuotas.append(montos)
        return cuotas

    def _pct_impuestos(self, texto: str) -> float:
        """Porcentaje de impuestos a usar en la auto-sugerencia (S2).

        Parsea el campo "Impuestos %" con ``_parsear_float``; vacío, no
        numérico o ``<= 0`` cae al 37,5% por defecto.
        """
        pct = self._parsear_float(texto)
        if pct is None or pct <= 0:
            return 37.5
        return pct

    def _sugerir_montos(
        self, origen: str, texto: str, pct: float
    ) -> tuple[str, str, str] | None:
        """Helper (no event): deriva los tres montos desde el campo tipeado.

        ``origen`` es ``"neto"``, ``"impuestos"`` o ``"bruto"``; ``pct`` es el
        porcentaje de impuestos (``impuestos = neto * pct/100``, ``bruto =
        neto + impuestos``). Devuelve ``(neto, impuestos, bruto)`` formateados
        con 2 decimales, o ``None`` si el texto no es numérico o el porcentaje
        no es positivo (ahí no se tocan los otros dos campos). El contrato
        mantiene ``neto + impuestos == bruto``. El campo tipeado se deja tal
        cual lo escribió el usuario, para no pelear con el cursor mientras
        escribe.
        """
        valor = self._parsear_float(texto)
        if valor is None:
            return None
        p = pct / 100
        if p <= 0:
            return None
        if origen == "neto":
            neto = valor
            impuestos = round(neto * p, 2)
            bruto = round(neto + impuestos, 2)
        elif origen == "bruto":
            bruto = valor
            neto = round(bruto / (1 + p), 2)
            impuestos = round(bruto - neto, 2)
        else:
            impuestos = valor
            neto = round(impuestos / p, 2)
            bruto = round(neto + impuestos, 2)
        return f"{neto:.2f}", f"{impuestos:.2f}", f"{bruto:.2f}"

    def _aplicar_porcentaje(self, *, alta: bool) -> None:
        """Deriva los montos desde el ancla (neto → bruto → impuestos) con el %.

        Es la acción explícita del botón "Calcular": los montos se editan
        libres y recién acá se recalculan los otros dos usando "Impuestos %".
        """
        if alta:
            pct = self._pct_impuestos(self.nuevo_impuestos_pct)
            origen_texto = (
                ("neto", self.nuevo_valor_neto),
                ("bruto", self.nuevo_valor_bruto),
                ("impuestos", self.nuevo_valor_impuestos),
            )
        else:
            pct = self._pct_impuestos(self.edit_impuestos_pct)
            origen_texto = (
                ("neto", self.edit_valor_neto),
                ("bruto", self.edit_valor_bruto),
                ("impuestos", self.edit_valor_impuestos),
            )
        for origen, texto in origen_texto:
            sugerencia = self._sugerir_montos(origen, texto, pct)
            if sugerencia is None:
                continue
            neto, impuestos, bruto = sugerencia
            if alta:
                self.nuevo_valor_neto = neto
                self.nuevo_valor_impuestos = impuestos
                self.nuevo_valor_bruto = bruto
                self._recalcular_cuotas()
            else:
                self.edit_valor_neto = neto
                self.edit_valor_impuestos = impuestos
                self.edit_valor_bruto = bruto
            return

    @rx.event
    async def guardar_nuevo(self):
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.nuevo_error = "Sesión no iniciada."
            return
        if self.nuevo_linea == TIPO_VACIO:
            self.nuevo_error = "Seleccioná la línea del equipo."
            return
        descripcion = self.nuevo_descripcion.strip()
        if not descripcion:
            self.nuevo_error = "Ingresá una descripción."
            return
        aniomes = "" if self.nuevo_aniomes == TIPO_VACIO else self.nuevo_aniomes.strip()
        if not aniomes.isdigit() or len(aniomes) != 6:
            self.nuevo_error = "Elegí la primera cuota."
            return
        cant_cuotas = self.nuevo_cant_cuotas.strip()
        if cant_cuotas and (not cant_cuotas.isdigit() or int(cant_cuotas) <= 0):
            self.nuevo_error = "La cantidad de cuotas debe ser un entero mayor a 0."
            return
        # Montos exactos de la previsualización (S6): si hay filas, la API usa
        # estos montos tal cual en vez de repartir el total. Un monto editado
        # no numérico frena el alta en vez de mandarse roto.
        cuotas = self._cuotas_para_payload()
        if cuotas is None:
            self.nuevo_error = (
                "Revisá los montos de las cuotas: hay un valor que no es numérico."
            )
            return
        data = {
            "linea_id": int(self.nuevo_linea),
            "descripcion": descripcion,
            "nro_serie": self.nuevo_nro_serie.strip() or None,
            "cobranza_id": int(self.nuevo_cobranza)
            if self.nuevo_cobranza != TIPO_VACIO
            else None,
            "condicion": None
            if self.nuevo_condicion == TIPO_VACIO
            else self.nuevo_condicion,
            "aniomes_primera_cuota": int(aniomes),
            "valor_equipo_neto": self._parsear_float(self.nuevo_valor_neto),
            "valor_equipo_impuestos": self._parsear_float(self.nuevo_valor_impuestos),
            "valor_equipo_bruto": self._parsear_float(self.nuevo_valor_bruto),
            # Cuotas uniformes (S3): la API las genera desde la primera cuota;
            # ``None`` deja el alta como antes (sin generar cuotas).
            "cant_cuotas": int(cant_cuotas) if cant_cuotas else None,
        }
        if cuotas:
            data["cuotas"] = cuotas
        self.nuevo_guardando = True
        self.nuevo_error = ""
        yield
        try:
            await api.create_equipo(auth.token, data)
        except api.ApiError as exc:
            self.nuevo_error = exc.detail
            self.nuevo_guardando = False
            return
        self._reset_nuevo()
        yield EquiposState.load

    # --- Edición ------------------------------------------------------------

    def _reset_edicion(self):
        self.editando = False
        self.edit_id = 0
        self.edit_descripcion = ""
        self.edit_nro_serie = ""
        self.edit_cobranza = TIPO_VACIO
        self.edit_cobranza_busqueda = ""
        self.edit_cobranza_combo_abierto = False
        self.edit_condicion = TIPO_VACIO
        self.edit_aniomes = TIPO_VACIO
        self.edit_valor_neto = ""
        self.edit_valor_impuestos = ""
        self.edit_valor_bruto = ""
        self.edit_impuestos_pct = IMPUESTOS_PCT_DEFAULT
        # Las cuotas staged se descartan al cerrar/cancelar el diálogo (S9).
        self.edit_cuotas = []
        self.edit_linea_nro = ""
        self.edit_linea_encontrada = False
        self.edit_linea_propietario = ""
        self.edit_linea_cobranza_cod = ""
        self.edit_linea_cobranza_nombre = ""
        self.edit_linea_condicion = ""
        self.cuota_ciclos_opciones = []
        self.cuota_nuevo_abierto = False
        self.cuota_nuevo_ciclo_id = TIPO_VACIO
        self.cuota_nuevo_neto = ""
        self.cuota_nuevo_impuestos = ""
        self.cuota_nuevo_bruto = ""
        self.cuota_nuevo_guardando = False
        self.cuota_nuevo_error = ""
        self.cuota_edit_ciclo_id = 0
        self.cuota_edit_neto = ""
        self.cuota_edit_impuestos = ""
        self.cuota_edit_bruto = ""
        self.cuota_edit_guardando = False
        self.recalcular_confirmando = False
        self.recalcular_guardando = False

    def _set_linea_edicion(self, linea: dict | None, nro_linea: str):
        """Helper (no event): vuelca la línea del equipo al panel read-only.

        Sin línea solo queda el nro_linea y ``edit_linea_encontrada`` en
        ``False``: el diálogo avisa "Línea no encontrada" en vez de romperse.
        """
        self.edit_linea_nro = nro_linea
        self.edit_linea_encontrada = linea is not None
        if linea is None:
            self.edit_linea_propietario = ""
            self.edit_linea_cobranza_cod = ""
            self.edit_linea_cobranza_nombre = ""
            self.edit_linea_condicion = ""
            return
        cobranza = linea.get("cobranza") or {}
        self.edit_linea_propietario = str(linea.get("propietario") or "")
        self.edit_linea_cobranza_cod = str(cobranza.get("cod_cobranza") or "")
        self.edit_linea_cobranza_nombre = str(cobranza.get("cobranza") or "")
        self.edit_linea_condicion = str(linea.get("condicion") or "")

    async def _resolver_linea_edicion(self, token: str, nro_linea: str):
        """Helper (no event): busca la línea del equipo entre las cargadas.

        Reusa ``lineas_opciones`` (las mismas del buscador del alta); si está
        vacía las pide, porque el diálogo también se abre por deep-link antes de
        que el listado tenga datos. Es un pedido de más dentro de
        ``abrir_edicion``, que ya es async por las cuotas: no se agrega uno
        propio para no encadenar round-trips en la apertura normal.
        """
        if not nro_linea:
            self._set_linea_edicion(None, "")
            return
        if not self.lineas_opciones and token:
            try:
                self.lineas_opciones = await api.list_lineas(token)
            except api.ApiError:
                self.lineas_opciones = []
        linea = next(
            (
                fila
                for fila in self.lineas_opciones
                if str(fila.get("nro_linea") or "") == nro_linea
            ),
            None,
        )
        self._set_linea_edicion(linea, nro_linea)

    @rx.event
    async def abrir_edicion(self, equipo: dict):
        self.edit_id = int(equipo.get("id") or 0)
        self.edit_descripcion = str(equipo.get("descripcion") or "")
        self.edit_nro_serie = str(equipo.get("nro_serie") or "")
        self.edit_cobranza = str((equipo.get("cobranza") or {}).get("id") or TIPO_VACIO)
        self.edit_condicion = str(equipo.get("condicion") or TIPO_VACIO)
        self.edit_aniomes = str(equipo.get("aniomes_primera_cuota") or TIPO_VACIO)
        self.edit_valor_neto = self._flotar(equipo.get("valor_equipo_neto"))
        self.edit_valor_impuestos = self._flotar(equipo.get("valor_equipo_impuestos"))
        self.edit_valor_bruto = self._flotar(equipo.get("valor_equipo_bruto"))
        # El equipo no guarda el porcentaje de impuestos (S2): siempre default.
        self.edit_impuestos_pct = IMPUESTOS_PCT_DEFAULT
        # El nro_linea se muestra siempre (también si después no se encuentra la
        # línea en el listado o no hay sesión); el resto lo completa el resolver.
        nro_linea = str((equipo.get("linea") or {}).get("nro_linea") or "")
        self.edit_linea_nro = nro_linea
        self.edit_cuotas = []
        self.editando = True
        self.error = ""
        if not self.edit_id:
            return
        auth = await self.get_state(AuthState)
        if not auth.token:
            return
        await self._cargar_ciclos(auth.token)
        await self._resolver_linea_edicion(auth.token, nro_linea)
        try:
            self.edit_cuotas = await api.list_equipo_cuotas(auth.token, self.edit_id)
        except api.ApiError:
            self.edit_cuotas = []

    def _flotar(self, valor) -> str:
        if valor is None:
            return ""
        return f"{valor:g}"

    @rx.event
    def set_editando(self, value: bool):
        if value:
            self.editando = True
        else:
            self._reset_edicion()

    @rx.event
    def set_edit_descripcion(self, value: str):
        self.edit_descripcion = value

    @rx.event
    def set_edit_nro_serie(self, value: str):
        self.edit_nro_serie = value

    @rx.event
    def set_edit_cobranza(self, value: str):
        self.edit_cobranza = value

    @rx.event
    def set_edit_cobranza_busqueda(self, value: str):
        self.edit_cobranza_busqueda = value

    @rx.event
    def set_edit_cobranza_combo_abierto(self, value: bool):
        self.edit_cobranza_combo_abierto = value
        if not value:
            self.edit_cobranza_busqueda = ""

    @rx.event
    def elegir_edit_cobranza(self, value: str):
        self.edit_cobranza = value
        self.edit_cobranza_busqueda = ""
        self.edit_cobranza_combo_abierto = False

    @rx.event
    def set_edit_condicion(self, value: str):
        self.edit_condicion = value

    @rx.event
    def set_edit_aniomes(self, value: str):
        self.edit_aniomes = value

    @rx.event
    def set_edit_impuestos_pct(self, value: str):
        """Guarda el % de impuestos de la edición (S2).

        No recalcula nada: los montos se derivan solo al apretar "Calcular".
        """
        self.edit_impuestos_pct = value

    @rx.event
    def set_edit_valor_neto(self, value: str):
        """Guarda el neto; los otros montos no se tocan (edición libre)."""
        self.edit_valor_neto = value

    @rx.event
    def set_edit_valor_impuestos(self, value: str):
        """Guarda los impuestos; los otros montos no se tocan (edición libre)."""
        self.edit_valor_impuestos = value

    @rx.event
    def set_edit_valor_bruto(self, value: str):
        """Guarda el bruto; los otros montos no se tocan (edición libre)."""
        self.edit_valor_bruto = value

    @rx.event
    def calcular_montos_nuevo(self):
        """Botón "Calcular" del alta: deriva los montos desde el % (S2)."""
        self._aplicar_porcentaje(alta=True)

    @rx.event
    def calcular_montos_edicion(self):
        """Botón "Calcular" de la edición: deriva los montos desde el % (S2)."""
        self._aplicar_porcentaje(alta=False)

    @rx.event
    async def guardar_edicion(self):
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        if not self.edit_id:
            self.error = "No hay equipo seleccionado."
            return
        descripcion = self.edit_descripcion.strip()
        if not descripcion:
            self.error = "La descripción no puede quedar vacía."
            return
        aniomes = "" if self.edit_aniomes == TIPO_VACIO else self.edit_aniomes.strip()
        if aniomes and (not aniomes.isdigit() or len(aniomes) != 6):
            self.error = "Elegí la primera cuota del combo."
            return
        data = {
            "descripcion": descripcion,
            "nro_serie": self.edit_nro_serie.strip() or None,
            "cobranza_id": int(self.edit_cobranza)
            if self.edit_cobranza != TIPO_VACIO
            else None,
            "condicion": None
            if self.edit_condicion == TIPO_VACIO
            else self.edit_condicion,
            "aniomes_primera_cuota": int(aniomes) if aniomes else None,
            "valor_equipo_neto": self._parsear_float(self.edit_valor_neto),
            "valor_equipo_impuestos": self._parsear_float(self.edit_valor_impuestos),
            "valor_equipo_bruto": self._parsear_float(self.edit_valor_bruto),
        }
        self.edit_guardando = True
        self.error = ""
        # Cuotas staged (S9): se mandan solo las NO pagadas, con los montos que
        # quedaron en la copia local. Un monto no numérico frena el guardado
        # antes de tocar nada.
        cuotas = self._cuotas_no_pagadas_payload()
        if cuotas is None:
            self.error = (
                "Revisá los montos de las cuotas: hay un valor que no es numérico."
            )
            self.edit_guardando = False
            return
        yield
        try:
            await api.update_equipo(auth.token, self.edit_id, data)
        except api.ApiError as exc:
            self.error = exc.detail
            self.edit_guardando = False
            return
        try:
            respuesta = await api.guardar_equipo_cuotas(
                auth.token, self.edit_id, cuotas
            )
        except api.ApiError as exc:
            # El diálogo queda abierto para reintentar: el equipo ya se guardó
            # y las cuotas siguen staged.
            self.error = exc.detail
            self.edit_guardando = False
            return
        self.edit_guardando = False
        if isinstance(respuesta, list):
            self.edit_cuotas = respuesta
        self._reset_edicion()
        yield EquiposState.load

    def _cuotas_no_pagadas_payload(self) -> list[dict] | None:
        """Helper (no event): body de ``PUT /equipos/{id}/cuotas`` (S9).

        Una entrada por cuota NO pagada de ``edit_cuotas``, con ``ciclo_id`` y
        los tres montos, en el orden local (``ciclo`` ascendente). Las pagadas
        no se mandan: la API las deja intactas. Devuelve ``None`` si algún monto
        no es numérico (``guardar_edicion`` avisa y no guarda).
        """
        ordenadas = sorted(
            (cuota for cuota in self.edit_cuotas if not cuota.get("pagada")),
            key=lambda cuota: (
                int(cuota.get("ciclo") or 0),
                int(cuota.get("ciclo_id") or 0),
            ),
        )
        cuotas: list[dict] = []
        for cuota in ordenadas:
            montos: dict[str, float] = {}
            for campo, clave in (
                ("neto", "monto_cuota_neto"),
                ("impuestos", "monto_cuota_impuestos"),
                ("bruto", "monto_cuota_bruto"),
            ):
                valor = cuota.get(campo)
                numero = (
                    float(valor)
                    if isinstance(valor, (int, float))
                    else self._parsear_float(str(valor or ""))
                )
                if numero is None:
                    return None
                montos[clave] = numero
            cuotas.append({"ciclo_id": int(cuota.get("ciclo_id") or 0), **montos})
        return cuotas

    async def _cargar_ciclos(self, token: str) -> None:
        """Helper (no event): trae los ciclos de los combos de periodo.

        Alimenta el combo de ciclo del alta de cuota y el de "Primera cuota"
        del alta/edición; sin ciclos el combo queda vacío y el guardado avisa.
        """
        try:
            data = await api.list_ciclos(token, 1, 100)
            self.cuota_ciclos_opciones = data.get("items", [])
        except api.ApiError:
            self.cuota_ciclos_opciones = []

    # --- Gestión de cuotas (dentro del diálogo de edición) ------------------
    #
    # Todas las acciones mutan SOLO la copia local ``edit_cuotas`` (S9): nada se
    # persiste hasta "Guardar" (``guardar_edicion``) y "Cancelar" las descarta
    # con el resto del formulario.

    @rx.event
    async def abrir_cuota_nuevo(self):
        self.cuota_nuevo_ciclo_id = TIPO_VACIO
        self.cuota_nuevo_neto = ""
        self.cuota_nuevo_impuestos = ""
        self.cuota_nuevo_bruto = ""
        self.cuota_nuevo_error = ""
        self.cuota_nuevo_abierto = True
        auth = await self.get_state(AuthState)
        if not auth.token:
            return
        await self._cargar_ciclos(auth.token)

    @rx.event
    def cerrar_cuota_nuevo(self):
        self.cuota_nuevo_abierto = False
        self.cuota_nuevo_ciclo_id = TIPO_VACIO
        self.cuota_nuevo_neto = ""
        self.cuota_nuevo_impuestos = ""
        self.cuota_nuevo_bruto = ""
        self.cuota_nuevo_error = ""

    @rx.event
    def set_cuota_nuevo_ciclo_id(self, value: str):
        self.cuota_nuevo_ciclo_id = value

    @rx.event
    def set_cuota_nuevo_neto(self, value: str):
        self.cuota_nuevo_neto = value

    @rx.event
    def set_cuota_nuevo_impuestos(self, value: str):
        self.cuota_nuevo_impuestos = value

    @rx.event
    def set_cuota_nuevo_bruto(self, value: str):
        self.cuota_nuevo_bruto = value

    @rx.event
    def guardar_cuota_nuevo(self):
        """Agrega la cuota nueva a la copia local (S9), sin llamar a la API."""
        if self.cuota_nuevo_ciclo_id == TIPO_VACIO:
            self.cuota_nuevo_error = "Elegí el ciclo de la cuota."
            return
        neto = self._parsear_float(self.cuota_nuevo_neto)
        impuestos = self._parsear_float(self.cuota_nuevo_impuestos)
        bruto = self._parsear_float(self.cuota_nuevo_bruto)
        if neto is None or impuestos is None or bruto is None:
            self.cuota_nuevo_error = "Ingresá los tres montos de la cuota."
            return
        ciclo_id = int(self.cuota_nuevo_ciclo_id)
        anio_mes = next(
            (
                ciclo.get("anio_mes")
                for ciclo in self.cuota_ciclos_opciones
                if str(ciclo.get("id")) == self.cuota_nuevo_ciclo_id
            ),
            None,
        )
        if anio_mes is None:
            self.cuota_nuevo_error = "Elegí el ciclo de la cuota."
            return
        # Un ciclo tiene una sola cuota por equipo: repetirlo rompería el
        # guardado (choca con la clave equipo+ciclo del backend).
        if any(
            int(cuota.get("ciclo_id") or 0) == ciclo_id
            for cuota in self.edit_cuotas
        ):
            self.cuota_nuevo_error = "Ese ciclo ya tiene una cuota."
            return
        self.edit_cuotas = [
            *self.edit_cuotas,
            {
                "ciclo_id": ciclo_id,
                "ciclo": int(anio_mes),
                "neto": neto,
                "impuestos": impuestos,
                "bruto": bruto,
                "pagada": False,
            },
        ]
        self.cuota_nuevo_guardando = False
        self.cerrar_cuota_nuevo()

    @rx.event
    def abrir_cuota_edicion(self, cuota: dict):
        self.cuota_edit_ciclo_id = int(cuota.get("ciclo_id") or 0)
        self.cuota_edit_neto = self._flotar(cuota.get("neto"))
        self.cuota_edit_impuestos = self._flotar(cuota.get("impuestos"))
        self.cuota_edit_bruto = self._flotar(cuota.get("bruto_raw"))

    @rx.event
    def cancelar_cuota_edicion(self):
        self.cuota_edit_ciclo_id = 0
        self.cuota_edit_neto = ""
        self.cuota_edit_impuestos = ""
        self.cuota_edit_bruto = ""

    @rx.event
    def set_cuota_edit_neto(self, value: str):
        self.cuota_edit_neto = value

    @rx.event
    def set_cuota_edit_impuestos(self, value: str):
        self.cuota_edit_impuestos = value

    @rx.event
    def set_cuota_edit_bruto(self, value: str):
        self.cuota_edit_bruto = value

    @rx.event
    def guardar_cuota_edicion(self):
        """Actualiza los montos de la cuota en la copia local (S9)."""
        if not self.cuota_edit_ciclo_id:
            return
        neto = self._parsear_float(self.cuota_edit_neto)
        impuestos = self._parsear_float(self.cuota_edit_impuestos)
        bruto = self._parsear_float(self.cuota_edit_bruto)
        if neto is None or impuestos is None or bruto is None:
            self.error = "Ingresá los tres montos de la cuota."
            return
        filas: list[dict] = []
        encontrada = False
        for cuota in self.edit_cuotas:
            if int(cuota.get("ciclo_id") or 0) != self.cuota_edit_ciclo_id:
                filas.append(dict(cuota))
                continue
            filas.append(
                {**cuota, "neto": neto, "impuestos": impuestos, "bruto": bruto}
            )
            encontrada = True
        if not encontrada:
            self.error = "La cuota ya no está en la lista."
            self.cancelar_cuota_edicion()
            return
        self.edit_cuotas = filas
        self.cuota_edit_guardando = False
        self.error = ""
        self.cancelar_cuota_edicion()

    @rx.event
    def eliminar_cuota(self, cuota: dict):
        """Quita la cuota de la copia local (S9), sin llamar a la API."""
        ciclo_id = int(cuota.get("ciclo_id") or 0)
        if not ciclo_id:
            return
        self.edit_cuotas = [
            fila
            for fila in self.edit_cuotas
            if int(fila.get("ciclo_id") or 0) != ciclo_id
        ]
        if self.cuota_edit_ciclo_id == ciclo_id:
            self.cancelar_cuota_edicion()
        self.error = ""

    # --- Recálculo de las cuotas no pagadas (S8) ----------------------------

    @rx.event
    def pedir_confirmacion_recalculo(self):
        """Muestra la confirmación inline antes de repartir (S8)."""
        if not self.hay_cuotas_no_pagadas:
            return
        self.error = ""
        self.recalcular_confirmando = True

    @rx.event
    def cancelar_recalculo(self):
        self.recalcular_confirmando = False

    @rx.event
    def recalcular_cuotas(self):
        """Reparte el total del formulario entre las cuotas no pagadas (S8).

        Es una mutación LOCAL de ``edit_cuotas`` (S9): no llama a la API, así
        "Cancelar" descarta también el recálculo. Por cada concepto, el
        restante es el total del formulario (``edit_valor_*``) menos lo que ya
        cubren las pagadas; se reparte entre las no pagadas con
        ``_partir_centavos`` (la primera, por ``ciclo`` ascendente, absorbe el
        resto) y se guarda en centavos convertido a monto de 2 decimales. Las
        pagadas no se tocan.
        """
        if not self.hay_cuotas_no_pagadas:
            self.recalcular_confirmando = False
            self.recalcular_guardando = False
            return
        self.error = ""
        orden = sorted(
            range(len(self.edit_cuotas)),
            key=lambda i: (
                int(self.edit_cuotas[i].get("ciclo") or 0),
                int(self.edit_cuotas[i].get("ciclo_id") or 0),
            ),
        )
        no_pagadas = [i for i in orden if not self.edit_cuotas[i].get("pagada")]
        cant = len(no_pagadas)
        filas = [dict(cuota) for cuota in self.edit_cuotas]
        for campo, texto in (
            ("neto", self.edit_valor_neto),
            ("impuestos", self.edit_valor_impuestos),
            ("bruto", self.edit_valor_bruto),
        ):
            total = self._parsear_float(texto)
            if total is None:
                continue
            pagado = sum(
                self._centavos(float(fila.get(campo) or 0))
                for fila in filas
                if fila.get("pagada")
            )
            restante = (self._centavos(total) - pagado) / 100
            base, cuota_1 = self._partir_centavos(restante, cant)
            for posicion, indice in enumerate(no_pagadas):
                centavos = cuota_1 if posicion == 0 else base
                filas[indice][campo] = float(f"{centavos / 100:.2f}")
        self.edit_cuotas = filas
        self.recalcular_guardando = False
        self.recalcular_confirmando = False


class AsociarState(rx.State):
    """Pantalla de asociación manual de consumos con equipos.

    Dos tablas: consumos (paginados server-side, con estado sin/con equipo) y
    equipos (resumen). Asociar = seleccionar consumos + un equipo; desasociar =
    seleccionar consumos ya asociados.
    """

    ESTADO_SIN_EQUIPO = "sin_equipo"
    ESTADO_CON_EQUIPO = "con_equipo"

    # --- Consumos (paginación server-side) ---
    consumos: list[dict] = []
    consumos_total: int = 0
    consumos_pagina: int = 1
    consumos_por_pagina: int = 20
    consumos_cargando: bool = False
    estado: str = ESTADO_SIN_EQUIPO
    filtro_nro_linea: str = ""
    filtro_concepto: str = ""
    filtro_ciclo: str = ""  # anio_mes (AAAAMM) o "" para todos
    ciclos: list[dict] = []  # alimenta los combos de ciclo

    # --- Equipos ---
    equipos: list[dict] = []
    equipos_cargando: bool = False
    filtro_equipo_nro_linea: str = ""
    filtro_equipo_primera_cuota: str = ""  # anio_mes (AAAAMM) o "" para todos

    # --- Selección y feedback ---
    seleccion_consumos: list[int] = []
    equipo_seleccionado_id: int = 0
    guardando: bool = False
    mensaje: str = ""
    error: str = ""

    @rx.var
    def consumos_total_paginas(self) -> int:
        if self.consumos_por_pagina <= 0:
            return 1
        return max(1, -(-self.consumos_total // self.consumos_por_pagina))

    @rx.var
    def consumos_filas(self) -> list[dict]:
        """Filas de consumos con montos formateados para la tabla."""
        return [
            {
                "id": int(c.get("id") or 0),
                "nro_linea": str(c.get("nro_linea") or "—"),
                "id_concepto": str(c.get("id_concepto") or "—"),
                "concepto": str(c.get("concepto") or "—"),
                "monto_bruto": _formatear_monto(c.get("monto_bruto")),
                "equipo_id": int(c.get("equipo_id") or 0),
                "equipo_descripcion": str(c.get("equipo_descripcion") or "—"),
            }
            for c in self.consumos
        ]

    @rx.var
    def equipos_filas(self) -> list[dict]:
        """Filas de equipos resumen con montos formateados para la tabla."""
        return [
            {
                "id": int(e.get("id") or 0),
                "nro_linea": str(e.get("nro_linea") or "—"),
                "descripcion": str(e.get("descripcion") or "—"),
                "aniomes_primera_cuota": str(e.get("aniomes_primera_cuota") or "—"),
                "valor_bruto": _formatear_monto(e.get("valor_bruto")),
                "valor_cuota_bruto": _formatear_monto(e.get("valor_cuota_bruto")),
            }
            for e in self.equipos
        ]

    @rx.var
    def ciclo_opciones(self) -> list[dict]:
        """Opciones de ciclo (value = anio_mes AAAAMM) para los combos."""
        return [
            {
                "value": str(c.get("anio_mes") or ""),
                "label": f"{int(c.get('anio') or 0)}-{int(c.get('mes') or 0):02d}",
            }
            for c in sorted(
                self.ciclos, key=lambda c: int(c.get("anio_mes") or 0), reverse=True
            )
            if c.get("anio_mes")
        ]

    def _filtro_ciclo_anio_mes(self) -> tuple[int | None, int | None]:
        """Convierte ``filtro_ciclo`` (AAAAMM) en (anio, mes)."""
        if not self.filtro_ciclo:
            return None, None
        try:
            anio_mes = int(self.filtro_ciclo)
        except ValueError:
            return None, None
        return anio_mes // 100, anio_mes % 100

    async def _fetch_consumos(self, token: str):
        """Helper (no event): trae la página actual de consumos."""
        try:
            anio, mes = self._filtro_ciclo_anio_mes()
            pagina = await api.list_consumos_asociacion(
                token,
                nro_linea=self.filtro_nro_linea or None,
                concepto=self.filtro_concepto or None,
                anio=anio,
                mes=mes,
                estado=self.estado,
                page=self.consumos_pagina,
                page_size=self.consumos_por_pagina,
            )
            self.consumos = pagina.get("filas") or []
            self.consumos_total = int(pagina.get("total") or 0)
            self.error = ""
        except api.ApiError as exc:
            self.error = exc.detail
            self.consumos = []
            self.consumos_total = 0

    async def _fetch_equipos(self, token: str):
        """Helper (no event): trae los equipos en formato resumen."""
        try:
            aniomes = (
                int(self.filtro_equipo_primera_cuota)
                if self.filtro_equipo_primera_cuota
                else None
            )
            self.equipos = await api.list_equipos_resumen(
                token,
                nro_linea=self.filtro_equipo_nro_linea or None,
                aniomes_primera_cuota=aniomes,
            )
            self.error = ""
        except api.ApiError as exc:
            self.error = exc.detail
            self.equipos = []

    async def _fetch_ciclos(self, token: str):
        """Helper (no event): trae los ciclos para los combos de filtro."""
        try:
            # La API limita por_pagina a 100; pedir 200 devuelve 422 y deja los
            # combos de ciclo vacíos (solo "Todos").
            data = await api.list_ciclos(token, 1, 100)
            self.ciclos = data.get("items") or []
        except api.ApiError:
            self.ciclos = []

    @rx.event
    async def load(self):
        """Carga consumos, equipos y ciclos (on_load de la página)."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        self.consumos_cargando = True
        self.equipos_cargando = True
        yield
        await self._fetch_ciclos(auth.token)
        await self._fetch_consumos(auth.token)
        await self._fetch_equipos(auth.token)
        self.consumos_cargando = False
        self.equipos_cargando = False

    @rx.event
    async def set_estado(self, value: str):
        """Alterna sin_equipo/con_equipo y recarga la primera página."""
        if value not in (self.ESTADO_SIN_EQUIPO, self.ESTADO_CON_EQUIPO):
            return
        self.estado = value
        self.seleccion_consumos = []
        self.consumos_pagina = 1
        auth = await self.get_state(AuthState)
        if not auth.token:
            return
        yield
        await self._fetch_consumos(auth.token)

    @rx.event
    async def set_filtro_nro_linea(self, value: str):
        self.filtro_nro_linea = value
        self.consumos_pagina = 1
        auth = await self.get_state(AuthState)
        if not auth.token:
            return
        yield
        await self._fetch_consumos(auth.token)

    @rx.event
    async def set_filtro_concepto(self, value: str):
        self.filtro_concepto = value
        self.consumos_pagina = 1
        auth = await self.get_state(AuthState)
        if not auth.token:
            return
        yield
        await self._fetch_consumos(auth.token)

    @rx.event
    async def set_filtro_ciclo(self, value: str):
        self.filtro_ciclo = value
        self.consumos_pagina = 1
        auth = await self.get_state(AuthState)
        if not auth.token:
            return
        yield
        await self._fetch_consumos(auth.token)

    @rx.event
    async def set_filtro_equipo_nro_linea(self, value: str):
        self.filtro_equipo_nro_linea = value
        auth = await self.get_state(AuthState)
        if not auth.token:
            return
        yield
        await self._fetch_equipos(auth.token)

    @rx.event
    async def set_filtro_equipo_primera_cuota(self, value: str):
        self.filtro_equipo_primera_cuota = value
        auth = await self.get_state(AuthState)
        if not auth.token:
            return
        yield
        await self._fetch_equipos(auth.token)

    @rx.event
    async def usar_consumo(self, consumo_id: int):
        """Traslada nro de línea y ciclo del consumo a los filtros de equipos."""
        consumo = next(
            (c for c in self.consumos if int(c.get("id") or 0) == consumo_id),
            None,
        )
        if consumo is None:
            return
        self.filtro_equipo_nro_linea = str(consumo.get("nro_linea") or "")
        anio = int(consumo.get("anio") or 0)
        mes = int(consumo.get("mes") or 0)
        self.filtro_equipo_primera_cuota = (
            str(anio * 100 + mes) if anio and mes else ""
        )
        auth = await self.get_state(AuthState)
        if not auth.token:
            return
        yield
        await self._fetch_equipos(auth.token)

    @rx.event
    async def usar_equipo(self, equipo_id: int):
        """Traslada nro de línea y primera cuota del equipo a los filtros de
        consumos (cross-filter inverso a ``usar_consumo``).

        La tabla de consumos queda en "Sin equipo" para mostrar los candidatos
        a asociar a ese equipo (asociar solo aplica sobre consumos sin equipo).
        """
        equipo = next(
            (e for e in self.equipos if int(e.get("id") or 0) == equipo_id),
            None,
        )
        if equipo is None:
            return
        self.filtro_nro_linea = str(equipo.get("nro_linea") or "")
        self.filtro_ciclo = str(equipo.get("aniomes_primera_cuota") or "")
        self.estado = self.ESTADO_SIN_EQUIPO
        self.consumos_pagina = 1
        self.seleccion_consumos = []
        auth = await self.get_state(AuthState)
        if not auth.token:
            return
        yield
        await self._fetch_consumos(auth.token)

    @rx.event
    async def consumos_pagina_anterior(self):
        if self.consumos_pagina <= 1:
            return
        self.consumos_pagina -= 1
        auth = await self.get_state(AuthState)
        if not auth.token:
            return
        yield
        await self._fetch_consumos(auth.token)

    @rx.event
    async def consumos_pagina_siguiente(self):
        if self.consumos_pagina >= self.consumos_total_paginas:
            return
        self.consumos_pagina += 1
        auth = await self.get_state(AuthState)
        if not auth.token:
            return
        yield
        await self._fetch_consumos(auth.token)

    @rx.event
    def toggle_consumo(self, consumo_id: int, checked: bool):
        """Agrega/quita un consumo de la selección."""
        seleccion = [c for c in self.seleccion_consumos if c != consumo_id]
        if checked:
            seleccion.append(consumo_id)
        self.seleccion_consumos = seleccion
        self.mensaje = ""
        self.error = ""

    @rx.event
    def seleccionar_equipo(self, equipo_id: int):
        self.equipo_seleccionado_id = equipo_id
        self.mensaje = ""
        self.error = ""

    @rx.event
    async def asociar(self):
        """Asocia la selección de consumos al equipo elegido."""
        if not self.seleccion_consumos:
            self.error = "Seleccioná al menos un consumo."
            return
        if not self.equipo_seleccionado_id:
            self.error = "Seleccioná un equipo."
            return
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        self.guardando = True
        yield
        try:
            await api.asociar_consumos(
                auth.token, self.seleccion_consumos, self.equipo_seleccionado_id
            )
            self.mensaje = f"{len(self.seleccion_consumos)} consumo(s) asociado(s)."
            self.seleccion_consumos = []
            self.equipo_seleccionado_id = 0
            await self._fetch_consumos(auth.token)
        except api.ApiError as exc:
            self.error = exc.detail
        finally:
            self.guardando = False

    @rx.event
    async def desasociar(self):
        """Quita la relación de los consumos seleccionados."""
        if not self.seleccion_consumos:
            self.error = "Seleccioná al menos un consumo."
            return
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        self.guardando = True
        yield
        try:
            await api.desasociar_consumos(auth.token, self.seleccion_consumos)
            self.mensaje = f"{len(self.seleccion_consumos)} consumo(s) desasociado(s)."
            self.seleccion_consumos = []
            await self._fetch_consumos(auth.token)
        except api.ApiError as exc:
            self.error = exc.detail
        finally:
            self.guardando = False


# Import al final a propósito: ``components/__init__`` importa ``layout``, que a
# su vez importa este módulo (``AuthState``). Si se importara arriba, el ciclo
# rompe la carga (``AuthState`` todavía no existe). ``ordenar_filas`` solo se
# usa dentro de handlers y Vars, así que se resuelve recién en runtime.
from .components.tablas import ordenar_filas  # noqa: E402
