"""Estado de autenticación del frontend.

El JWT se persiste en el LocalStorage del navegador (``rx.LocalStorage``) y se
adjunta como ``Authorization: Bearer <token>`` en las llamadas a la API.
"""

import reflex as rx

from . import api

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

    # Filtro de la tabla.
    solo_extra_factura: bool = False

    # Diálogo de edición (se prellena desde la fila con ``abrir_edicion``).
    editando: bool = False
    edit_id: int = 0
    edit_descripcion: str = ""
    edit_tipo: str = TIPO_VACIO
    edit_extra: bool = False
    guardando: bool = False

    # Confirmación de borrado.
    confirmando_borrado: bool = False
    borrar_id_concepto: str = ""
    borrando: bool = False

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
        """Filas a mostrar: con el checkbox activo, solo ``extra_factura``."""
        if self.solo_extra_factura:
            return [c for c in self.conceptos if c.get("extra_factura")]
        return self.conceptos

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

    # --- Borrado -----------------------------------------------------------

    @rx.event
    def abrir_confirmacion(self, id_concepto: str):
        self.borrar_id_concepto = id_concepto
        self.confirmando_borrado = True
        self.error = ""

    def _reset_confirmacion(self):
        """Helper (no event): cierra y limpia la confirmación de borrado."""
        self.confirmando_borrado = False
        self.borrar_id_concepto = ""
        self.borrando = False

    @rx.event
    def cerrar_confirmacion(self):
        self._reset_confirmacion()

    @rx.event
    def set_confirmando_borrado(self, value: bool):
        """Sincroniza el ``open`` del alert dialog de confirmación."""
        if value:
            self.confirmando_borrado = True
        else:
            self._reset_confirmacion()

    @rx.event
    async def borrar(self, id_concepto: str):
        """Borra por clave de negocio y recarga; el 409 se muestra como error."""
        auth = await self.get_state(AuthState)
        if not auth.token:
            self.error = "Sesión no iniciada."
            return
        self.borrando = True
        self.error = ""
        yield
        try:
            await api.delete_concepto(auth.token, id_concepto)
        except api.ApiError as exc:
            # 409: el backend explica por qué no se puede borrar.
            self.error = exc.detail
            self._reset_confirmacion()
            return
        self._reset_confirmacion()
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

    # Filtro de la tabla.
    solo_inactivos: bool = False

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
        """Filas a mostrar: con el checkbox activo, solo los inactivos."""
        if self.solo_inactivos:
            return [p for p in self.planes if not p.get("active")]
        return self.planes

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
