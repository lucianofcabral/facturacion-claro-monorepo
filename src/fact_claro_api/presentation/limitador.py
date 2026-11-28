"""Dependencia de presentación para el limitador de intentos de login.

El limitador vive como singleton del proceso (estado en memoria). La
dependencia ``get_limitador`` expone esa instancia para que las rutas la
inyecten; en tests se sustituye por ``dependency_overrides`` con una instancia
fresca.
"""

from fact_claro_api.application.limitador_intentos import LimitadorIntentosLogin

_limitador = LimitadorIntentosLogin()


def get_limitador() -> LimitadorIntentosLogin:
    """Devuelve el limitador singleton del proceso."""
    return _limitador
