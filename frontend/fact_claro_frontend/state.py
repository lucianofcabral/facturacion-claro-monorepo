"""Estado de autenticación del frontend.

El JWT se persiste en el LocalStorage del navegador (``rx.LocalStorage``) y se
adjunta como ``Authorization: Bearer <token>`` en las llamadas a la API.
"""

from datetime import date
from decimal import Decimal, InvalidOperation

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


TOKEN_STORAGE_KEY = "fact_claro_token"

# Valor centinela para la opción "—" del select de tipo de concepto. Radix no
# admite items con value vacío, así que se mapea a ``None`` antes de mandarlo a
# la API (alta y edición).
TIPO_VACIO = "__vacio__"

TIPO_CONCEPTO_OPCIONES = [
    "Abonos y Servicios Mensuales",
    "Excedentes",
    "A nivel de Cuenta",
]

TIPO_PLAN_OPCIONES = [
    "Servicios Móviles",
    "Servicios Fijos",
]

CONDICION_OPCIONES = [
    "No Existe",
    "SM",
    "Productores",
    "Empleados",
    "Concejo",
    "Empleados Solo Excedentes",
    "Otros",
]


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
    def total_filtrados(self) -> int:
        return len(self.conceptos_filtrados)

    @rx.var
    def total_paginas(self) -> int:
        if self.por_pagina <= 0:
            return 1
        return max(1, -(-self.total_filtrados // self.por_pagina))

    @rx.var
    def conceptos_pagina(self) -> list[dict]:
        """Slice de la página actual sobre los conceptos ya filtrados."""
        inicio = (self.pagina - 1) * self.por_pagina
        return self.conceptos_filtrados[inicio : inicio + self.por_pagina]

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
    def total_filtrados(self) -> int:
        return len(self.planes_filtrados)

    @rx.var
    def total_paginas(self) -> int:
        if self.por_pagina <= 0:
            return 1
        return max(1, -(-self.total_filtrados // self.por_pagina))

    @rx.var
    def planes_pagina(self) -> list[dict]:
        """Slice de la página actual sobre los planes ya filtrados."""
        inicio = (self.pagina - 1) * self.por_pagina
        return self.planes_filtrados[inicio : inicio + self.por_pagina]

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

    # Paginación.
    pagina: int = 1
    por_pagina: int = 10

    # Diálogo de edición (solo descripción).
    editando: bool = False
    edit_id: int = 0
    edit_descripcion: str = ""
    guardando: bool = False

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
    def total_filtradas(self) -> int:
        return len(self.cobranzas_filtradas)

    @rx.var
    def total_paginas(self) -> int:
        if self.por_pagina <= 0:
            return 1
        return max(1, -(-self.total_filtradas // self.por_pagina))

    @rx.var
    def cobranzas_pagina(self) -> list[dict]:
        """Slice de la página actual sobre las cobranzas ya filtradas."""
        inicio = (self.pagina - 1) * self.por_pagina
        return self.cobranzas_filtradas[inicio : inicio + self.por_pagina]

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

    # --- Edición -----------------------------------------------------------

    def _reset_edicion(self):
        """Helper (no event): deja el formulario de edición vacío y cerrado."""
        self.editando = False
        self.edit_id = 0
        self.edit_descripcion = ""
        self.guardando = False

    @rx.event
    def abrir_edicion(self, cobranza: dict):
        """Prellena el diálogo con la fila clickeada."""
        self.edit_id = int(cobranza.get("id") or 0)
        self.edit_descripcion = str(cobranza.get("cobranza") or "")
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

    # Paginación.
    pagina: int = 1
    por_pagina: int = 10

    # Diálogo de edición (sin nro_linea ni suspendida).
    editando: bool = False
    edit_id: int = 0
    edit_cobranza: str = TIPO_VACIO
    edit_condicion: str = TIPO_VACIO
    edit_propietario: str = ""
    edit_usuario: str = ""
    edit_obs: str = ""
    edit_active: bool = True
    guardando: bool = False

    # Diálogo de alta.
    nuevo_abierto: bool = False
    nuevo_nro_linea: str = ""
    nuevo_cobranza: str = TIPO_VACIO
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
        """Slice de la página actual sobre las líneas ya filtradas."""
        inicio = (self.pagina - 1) * self.por_pagina
        return self.lineas_filtradas[inicio : inicio + self.por_pagina]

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

    def _reset_edicion(self):
        """Helper (no event): deja el formulario de edición vacío y cerrado."""
        self.editando = False
        self.edit_id = 0
        self.edit_cobranza = TIPO_VACIO
        self.edit_condicion = TIPO_VACIO
        self.edit_propietario = ""
        self.edit_usuario = ""
        self.edit_obs = ""
        self.edit_active = True
        self.guardando = False

    @rx.event
    def abrir_edicion(self, linea: dict):
        """Prellena el diálogo con la fila clickeada."""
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


class ResumenState(rx.State):
    """Resumen por línea de un ciclo, filtrado por cobranzas (solo lectura)."""

    ciclos_activos: list[dict] = []
    ciclo_id: int = 0
    cobranzas: list[dict] = []
    seleccionadas: list[str] = []
    columnas: list[str] = []
    filas: list[dict] = []
    cargando: bool = False
    error: str = ""

    @rx.var
    def ciclo_opciones(self) -> list[dict]:
        """Opciones del select de ciclo: value = id (str), label YYYY-MM."""
        return [
            {
                "value": str(ciclo.get("id")),
                "label": (
                    f"{ciclo.get('anio')}-{int(ciclo.get('mes') or 0):02d}"
                    f" — {ciclo.get('nombre_largo') or ''}"
                ),
            }
            for ciclo in self.ciclos_activos
        ]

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
    def resumen_celdas(self) -> list[list[str]]:
        """Filas del resumen ya convertidas a texto, en el orden de ``columnas``."""
        return [
            [_formatear_celda(fila.get(columna)) for columna in self.columnas]
            for fila in self.filas
        ]

    async def _cargar_cobranzas(self, token: str):
        """Helper (no event): trae las cobranzas del snapshot del ciclo."""
        if not self.ciclo_id:
            self.cobranzas = []
            return
        try:
            self.cobranzas = await api.list_resumen_cobranzas(token, self.ciclo_id)
        except api.ApiError as exc:
            self.cobranzas = []
            self.error = exc.detail

    async def _recargar_resumen(self, token: str):
        """Helper (no event): pide el resumen con las cobranzas elegidas."""
        if not self.ciclo_id or not self.seleccionadas:
            self.columnas = []
            self.filas = []
            return
        try:
            data = await api.get_resumen(
                token, self.ciclo_id, list(self.seleccionadas)
            )
        except api.ApiError as exc:
            self.columnas = []
            self.filas = []
            self.error = exc.detail
            return
        self.columnas = data.get("columnas") or []
        self.filas = data.get("filas") or []

    @rx.event
    async def load(self):
        """Trae los ciclos activos y selecciona el primero con sus cobranzas."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            # Sin sesión no se llama a la API (check_auth ya redirige al login).
            self.ciclos_activos = []
            self.ciclo_id = 0
            self.cobranzas = []
            self.seleccionadas = []
            self.columnas = []
            self.filas = []
            self.error = ""
            return
        self.cargando = True
        self.error = ""
        yield  # muestra el spinner antes de la llamada HTTP
        try:
            self.ciclos_activos = await api.list_ciclos_activos(auth.token)
        except api.ApiError as exc:
            self.ciclos_activos = []
            self.ciclo_id = 0
            self.cobranzas = []
            self.seleccionadas = []
            self.columnas = []
            self.filas = []
            self.error = exc.detail
            self.cargando = False
            return
        self.seleccionadas = []
        self.columnas = []
        self.filas = []
        if self.ciclos_activos:
            self.ciclo_id = int(self.ciclos_activos[0].get("id") or 0)
            await self._cargar_cobranzas(auth.token)
        else:
            self.ciclo_id = 0
            self.cobranzas = []
        self.cargando = False

    @rx.event
    async def seleccionar_ciclo(self, valor: str):
        """Cambia de ciclo: limpia la selección y carga sus cobranzas."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        self.ciclo_id = int(valor or 0)
        self.seleccionadas = []
        self.columnas = []
        self.filas = []
        self.error = ""
        self.cargando = True
        yield
        await self._cargar_cobranzas(auth.token)
        self.cargando = False

    @rx.event
    async def toggle_cobranza(self, cod_cobranza: str, value: bool):
        """Agrega/quita una cobranza de la selección y recarga el resumen.

        ``value`` es el estado del checkbox (los argumentos no pasados al
        handler los completa el trigger, ver "partial arguments").
        """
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


class CicloDetalleState(rx.State):
    """Detalle de un ciclo: encabezado, factura PDF y resumen por línea.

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
    def resumen_celdas(self) -> list[list[str]]:
        """Filas del resumen ya convertidas a texto, en el orden de ``columnas``."""
        return [
            [_formatear_celda(fila.get(columna)) for columna in self.columnas]
            for fila in self.filas
        ]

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
        """Carga el ciclo pedido (URL o argumento) y sus cobranzas."""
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
        self.cargando = False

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
        nombre = f"factura_{self.periodo or self.id_ciclo}.pdf"
        yield rx.download(data=pdf, filename=nombre, mime_type="application/pdf")


class ImportarState(AuthState):
    """Importación de un ciclo desde un CSV comprimido (.gz).

    Es substate de ``AuthState`` para leer el token/rol sin round-trips.
    """

    archivo_nombre: str = ""
    forzar: bool = False
    importando: bool = False
    resultado: dict = {}
    error: str = ""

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
        except Exception:  # noqa: BLE001 - archivo ilegible/borrado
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


class UsuariosState(AuthState):
    """Gestión de usuarios (solo admin).

    Es substate de ``AuthState`` para leer token/rol sin round-trips. Solo
    carga datos cuando el usuario autenticado es administrador.
    """

    usuarios: list[dict] = []
    cargando: bool = False
    error: str = ""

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

    La gestión de cuotas es otra pantalla: acá solo listado + alta/edición. Los
    campos derivados (``aniomes_ultima_cuota``, ``cant_cuotas``) los maneja la
    gestión de cuotas y no se editan desde este formulario.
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

    # Paginación.
    pagina: int = 1
    por_pagina: int = 10

    # Diálogo de alta.
    nuevo_abierto: bool = False
    nuevo_linea: str = TIPO_VACIO
    nuevo_descripcion: str = ""
    nuevo_nro_serie: str = ""
    nuevo_cobranza: str = TIPO_VACIO
    nuevo_condicion: str = TIPO_VACIO
    nuevo_aniomes: str = ""
    nuevo_valor_neto: str = ""
    nuevo_valor_impuestos: str = ""
    nuevo_valor_bruto: str = ""
    nuevo_guardando: bool = False
    nuevo_error: str = ""

    # Diálogo de edición.
    editando: bool = False
    edit_id: int = 0
    edit_descripcion: str = ""
    edit_nro_serie: str = ""
    edit_cobranza: str = TIPO_VACIO
    edit_condicion: str = TIPO_VACIO
    edit_aniomes: str = ""
    edit_valor_neto: str = ""
    edit_valor_impuestos: str = ""
    edit_valor_bruto: str = ""
    edit_guardando: bool = False

    @rx.var
    def lineas_opciones_select(self) -> list[dict]:
        """Opciones del select de línea (alta): value = id, label = nro_linea."""
        return [
            {"value": str(l.get("id")), "label": str(l.get("nro_linea") or "")}
            for l in self.lineas_opciones
        ]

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
    def equipos_pagina(self) -> list[dict]:
        inicio = (self.pagina - 1) * self.por_pagina
        return self.equipos_filtrados[inicio : inicio + self.por_pagina]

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

    # --- Filtros ------------------------------------------------------------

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
        if checked:
            if value not in self.filtro_cobranzas:
                self.filtro_cobranzas = [*self.filtro_cobranzas, value]
        else:
            self.filtro_cobranzas = [v for v in self.filtro_cobranzas if v != value]
        self.pagina = 1

    @rx.event
    def limpiar_cobranzas_filtro(self):
        self.filtro_cobranzas = []
        self.cobranza_busqueda = ""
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
        self.nuevo_descripcion = ""
        self.nuevo_nro_serie = ""
        self.nuevo_cobranza = TIPO_VACIO
        self.nuevo_condicion = TIPO_VACIO
        self.nuevo_aniomes = ""
        self.nuevo_valor_neto = ""
        self.nuevo_valor_impuestos = ""
        self.nuevo_valor_bruto = ""
        self.nuevo_guardando = False
        self.nuevo_error = ""

    @rx.event
    def abrir_nuevo(self):
        self._reset_nuevo()
        self.nuevo_abierto = True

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
    def set_nuevo_descripcion(self, value: str):
        self.nuevo_descripcion = value

    @rx.event
    def set_nuevo_nro_serie(self, value: str):
        self.nuevo_nro_serie = value

    @rx.event
    def set_nuevo_cobranza(self, value: str):
        self.nuevo_cobranza = value

    @rx.event
    def set_nuevo_condicion(self, value: str):
        self.nuevo_condicion = value

    @rx.event
    def set_nuevo_aniomes(self, value: str):
        self.nuevo_aniomes = value

    @rx.event
    def set_nuevo_valor_neto(self, value: str):
        self.nuevo_valor_neto = value

    @rx.event
    def set_nuevo_valor_impuestos(self, value: str):
        self.nuevo_valor_impuestos = value

    @rx.event
    def set_nuevo_valor_bruto(self, value: str):
        self.nuevo_valor_bruto = value

    def _parsear_float(self, texto: str) -> float | None:
        texto = (texto or "").strip().replace(",", ".")
        if not texto:
            return None
        try:
            return float(texto)
        except ValueError:
            return None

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
        aniomes = self.nuevo_aniomes.strip()
        if not aniomes.isdigit() or len(aniomes) != 6:
            self.nuevo_error = "La primera cuota debe ser AAAAMM (ej. 202601)."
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
        }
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
        self.edit_condicion = TIPO_VACIO
        self.edit_aniomes = ""
        self.edit_valor_neto = ""
        self.edit_valor_impuestos = ""
        self.edit_valor_bruto = ""
        self.edit_guardando = False

    @rx.event
    def abrir_edicion(self, equipo: dict):
        self.edit_id = int(equipo.get("id") or 0)
        self.edit_descripcion = str(equipo.get("descripcion") or "")
        self.edit_nro_serie = str(equipo.get("nro_serie") or "")
        self.edit_cobranza = str((equipo.get("cobranza") or {}).get("id") or TIPO_VACIO)
        self.edit_condicion = str(equipo.get("condicion") or TIPO_VACIO)
        self.edit_aniomes = str(equipo.get("aniomes_primera_cuota") or "")
        self.edit_valor_neto = self._flotar(equipo.get("valor_equipo_neto"))
        self.edit_valor_impuestos = self._flotar(equipo.get("valor_equipo_impuestos"))
        self.edit_valor_bruto = self._flotar(equipo.get("valor_equipo_bruto"))
        self.editando = True
        self.error = ""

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
    def set_edit_condicion(self, value: str):
        self.edit_condicion = value

    @rx.event
    def set_edit_aniomes(self, value: str):
        self.edit_aniomes = value

    @rx.event
    def set_edit_valor_neto(self, value: str):
        self.edit_valor_neto = value

    @rx.event
    def set_edit_valor_impuestos(self, value: str):
        self.edit_valor_impuestos = value

    @rx.event
    def set_edit_valor_bruto(self, value: str):
        self.edit_valor_bruto = value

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
        aniomes = self.edit_aniomes.strip()
        if aniomes and (not aniomes.isdigit() or len(aniomes) != 6):
            self.error = "La primera cuota debe ser AAAAMM (ej. 202601)."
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
        yield
        try:
            await api.update_equipo(auth.token, self.edit_id, data)
        except api.ApiError as exc:
            self.error = exc.detail
            self.edit_guardando = False
            return
        self._reset_edicion()
        yield EquiposState.load
