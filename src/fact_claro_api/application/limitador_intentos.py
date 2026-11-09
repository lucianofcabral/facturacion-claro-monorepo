"""Limitador de intentos de login en memoria.

Política: se permiten hasta `max_intentos` fallos dentro de una ventana
deslizante de `ventana_segundos`; al superarlos, se bloquean los intentos
durante `bloqueo_segundos`. Un login exitoso reinicia el contador.

La clase es pura (sin acoplamiento a NiceGUI ni al storage) y recibe un
reloj inyectable para testear la expiración sin dormir. El estado vive en
memoria del proceso: se pierde al reiniciar el servidor, comportamiento
aceptable para una app single-instance detrás de un reverse proxy.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from time import time

IP_DESCONOCIDA = "unknown"


@dataclass
class LimitadorIntentosLogin:
    """Cuenta fallos por `usuario@ip` y bloquea cuando se excede el máximo.

    La clave combina usuario e IP: un atacante no puede agotar el límite de
    un usuario usando otra IP, ni un usuario legítimo comparte el contador
    con un tercero en la misma IP.
    """

    max_intentos: int = 5
    ventana_segundos: float = 900.0
    bloqueo_segundos: float = 900.0
    _reloj: Callable[[], float] = field(default=time, repr=False, compare=False)
    _fallos: dict[str, list[float]] = field(
        default_factory=dict, repr=False, compare=False
    )
    _bloqueos_hasta: dict[str, float] = field(
        default_factory=dict, repr=False, compare=False
    )

    def esta_bloqueado(self, username: str, ip: str) -> bool:
        """True si el par usuario+ip está dentro de un bloqueo vigente."""
        ahora = self._reloj()
        clave = self._clave(username, ip)
        fin_bloqueo = self._bloqueos_hasta.get(clave)
        if fin_bloqueo is None:
            return False
        if ahora < fin_bloqueo:
            return True
        self._bloqueos_hasta.pop(clave, None)
        return False

    def registrar_fallo(self, username: str, ip: str) -> bool:
        """Registra un fallo y devuelve True si este fallo disparó el bloqueo."""
        ahora = self._reloj()
        clave = self._clave(username, ip)
        vigentes = [
            t for t in self._fallos.get(clave, []) if ahora - t < self.ventana_segundos
        ]
        vigentes.append(ahora)
        self._fallos[clave] = vigentes
        if len(vigentes) >= self.max_intentos:
            self._bloqueos_hasta[clave] = ahora + self.bloqueo_segundos
            self._fallos.pop(clave, None)
            return True
        return False

    def registrar_exito(self, username: str, ip: str) -> None:
        """Reinicia el contador y levanta cualquier bloqueo del par."""
        clave = self._clave(username, ip)
        self._fallos.pop(clave, None)
        self._bloqueos_hasta.pop(clave, None)

    @staticmethod
    def _clave(username: str, ip: str) -> str:
        return f"{username}@{ip or IP_DESCONOCIDA}"
