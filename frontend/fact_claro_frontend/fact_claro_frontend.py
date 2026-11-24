"""App Reflex del frontend de fact-claro-api (Fase 3a).

Registra las páginas y los guards de autenticación. El login queda fuera del
layout; el resto de las páginas usa ``shell()`` y valida el token en ``on_load``.
"""

import reflex as rx

from .pages import (
    asociar,
    catalogos,
    ciclos,
    equipos,
    home,
    importar,
    login,
    resumen,
    usuarios,
)
from .state import (
    AsociarState,
    AuthState,
    CicloDetalleState,
    CiclosState,
    CobranzasState,
    ConceptosState,
    EquiposState,
    LineasState,
    PlanesState,
    ResumenState,
    UsuariosState,
)

app = rx.App(html_lang="es")

# Pública: sin layout. Si ya hay token, redirige a la home.
app.add_page(
    login.login_page,
    route="/login",
    title="Ingresar · Fact Claro",
    on_load=AuthState.require_guest,
)

# Privadas: layout + guard de sesión.
app.add_page(
    home.home_page,
    route="/",
    title="Inicio · Fact Claro",
    on_load=AuthState.check_auth,
)
app.add_page(
    catalogos.conceptos_page,
    route="/catalogos/conceptos",
    title="Conceptos · Fact Claro",
    # Primero el guard de sesión, después la carga del listado.
    on_load=[AuthState.check_auth, ConceptosState.load],
)
app.add_page(
    catalogos.planes_page,
    route="/catalogos/planes",
    title="Planes · Fact Claro",
    on_load=[AuthState.check_auth, PlanesState.load],
)
app.add_page(
    catalogos.cobranzas_page,
    route="/catalogos/cobranzas",
    title="Cobranzas · Fact Claro",
    on_load=[AuthState.check_auth, CobranzasState.load],
)
app.add_page(
    catalogos.lineas_page,
    route="/catalogos/lineas",
    title="Líneas · Fact Claro",
    # Primero el guard, después la carga, y al final la apertura form→form
    # (lee ?nro_linea= y abre el diálogo de esa línea).
    on_load=[AuthState.check_auth, LineasState.load, LineasState.abrir_desde_url],
)
app.add_page(
    equipos.equipos_page,
    route="/equipos",
    title="Equipos · Fact Claro",
    # Mismo orden que en Líneas: guard, carga, y al final la apertura form→form
    # (lee ?equipo_id= y abre el diálogo de ese equipo).
    on_load=[AuthState.check_auth, EquiposState.load, EquiposState.abrir_desde_url],
)
# Ruta dinámica primero (doc de Reflex: las rutas dinámicas van antes que
# las estáticas que comparten prefijo).
app.add_page(
    ciclos.ciclo_detalle_page,
    route="/ciclos/[ciclo_id]",
    title="Detalle de ciclo · Fact Claro",
    on_load=[AuthState.check_auth, CicloDetalleState.load],
)
app.add_page(
    ciclos.ciclos_page,
    route="/ciclos",
    title="Ciclos · Fact Claro",
    on_load=[AuthState.check_auth, CiclosState.load],
)
app.add_page(
    importar.importar_page,
    route="/importar",
    title="Importar ciclo · Fact Claro",
    on_load=[AuthState.check_auth],
)
app.add_page(
    resumen.resumen_page,
    route="/resumen",
    title="Resumen por línea · Fact Claro",
    on_load=[AuthState.check_auth, ResumenState.load],
)
app.add_page(
    usuarios.usuarios_page,
    route="/usuarios",
    title="Usuarios · Fact Claro",
    on_load=[AuthState.check_auth, UsuariosState.load],
)
app.add_page(
    asociar.asociar_page,
    route="/asociar",
    title="Asociar consumos · Fact Claro",
    on_load=[AuthState.check_auth, AsociarState.load],
)
