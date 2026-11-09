"""Tests del limitador de intentos de login con reloj inyectado."""

from fact_claro_api.application.limitador_intentos import (
    IP_DESCONOCIDA,
    LimitadorIntentosLogin,
)


class _Reloj:
    """Reloj manual para controlar el tiempo en los tests."""

    def __init__(self) -> None:
        self.t = 0.0

    def ahora(self) -> float:
        return self.t

    def avanzar(self, segundos: float) -> None:
        self.t += segundos


def test_cinco_fallos_bloquean() -> None:
    reloj = _Reloj()
    limitador = LimitadorIntentosLogin(_reloj=reloj.ahora)

    for _ in range(4):
        assert limitador.registrar_fallo("admin", "1.2.3.4") is False
        assert limitador.esta_bloqueado("admin", "1.2.3.4") is False

    assert limitador.registrar_fallo("admin", "1.2.3.4") is True
    assert limitador.esta_bloqueado("admin", "1.2.3.4") is True


def test_menos_de_cinco_fallos_no_bloquean() -> None:
    reloj = _Reloj()
    limitador = LimitadorIntentosLogin(_reloj=reloj.ahora)

    for _ in range(4):
        limitador.registrar_fallo("admin", "1.2.3.4")

    assert limitador.esta_bloqueado("admin", "1.2.3.4") is False


def test_bloqueo_expira_despues_de_15_minutos() -> None:
    reloj = _Reloj()
    limitador = LimitadorIntentosLogin(_reloj=reloj.ahora)

    for _ in range(5):
        limitador.registrar_fallo("admin", "1.2.3.4")
    assert limitador.esta_bloqueado("admin", "1.2.3.4") is True

    reloj.avanzar(limitador.bloqueo_segundos - 1)
    assert limitador.esta_bloqueado("admin", "1.2.3.4") is True

    reloj.avanzar(1)
    assert limitador.esta_bloqueado("admin", "1.2.3.4") is False


def test_login_exitoso_reinicia_el_contador() -> None:
    reloj = _Reloj()
    limitador = LimitadorIntentosLogin(_reloj=reloj.ahora)

    for _ in range(4):
        limitador.registrar_fallo("admin", "1.2.3.4")

    limitador.registrar_exito("admin", "1.2.3.4")

    limitador.registrar_fallo("admin", "1.2.3.4")
    limitador.registrar_fallo("admin", "1.2.3.4")
    assert limitador.esta_bloqueado("admin", "1.2.3.4") is False


def test_login_exitoso_levanta_un_bloqueo_vigente() -> None:
    reloj = _Reloj()
    limitador = LimitadorIntentosLogin(_reloj=reloj.ahora)

    for _ in range(5):
        limitador.registrar_fallo("admin", "1.2.3.4")
    assert limitador.esta_bloqueado("admin", "1.2.3.4") is True

    limitador.registrar_exito("admin", "1.2.3.4")
    assert limitador.esta_bloqueado("admin", "1.2.3.4") is False


def test_fallos_fuera_de_la_ventana_no_se_acumulan() -> None:
    reloj = _Reloj()
    limitador = LimitadorIntentosLogin(_reloj=reloj.ahora)

    for _ in range(4):
        limitador.registrar_fallo("admin", "1.2.3.4")

    reloj.avanzar(limitador.ventana_segundos)
    assert limitador.registrar_fallo("admin", "1.2.3.4") is False
    assert limitador.esta_bloqueado("admin", "1.2.3.4") is False


def test_contador_es_por_usuario_e_ip() -> None:
    reloj = _Reloj()
    limitador = LimitadorIntentosLogin(_reloj=reloj.ahora)

    for _ in range(5):
        limitador.registrar_fallo("admin", "1.1.1.1")

    assert limitador.esta_bloqueado("admin", "1.1.1.1") is True
    assert limitador.esta_bloqueado("admin", "2.2.2.2") is False
    assert limitador.esta_bloqueado("otro", "1.1.1.1") is False


def test_ip_vacia_se_trata_como_desconocida() -> None:
    reloj = _Reloj()
    limitador = LimitadorIntentosLogin(_reloj=reloj.ahora)

    for _ in range(5):
        limitador.registrar_fallo("admin", "")

    assert limitador.esta_bloqueado("admin", "") is True
    assert limitador.esta_bloqueado("admin", IP_DESCONOCIDA) is True
