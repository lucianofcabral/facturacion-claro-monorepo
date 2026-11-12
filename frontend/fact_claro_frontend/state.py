"""Estado de autenticación del frontend.

El JWT se persiste en el LocalStorage del navegador (``rx.LocalStorage``) y se
adjunta como ``Authorization: Bearer <token>`` en las llamadas a la API.
"""

import reflex as rx

from . import api

TOKEN_STORAGE_KEY = "fact_claro_token"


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
    """Listado (solo lectura) del catálogo de conceptos."""

    conceptos: list[dict] = []
    cargando: bool = False
    error: str = ""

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
