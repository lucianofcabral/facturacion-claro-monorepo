"""Tests del entrypoint uvicorn (``fact_claro_api/__init__.py``).

Detrás de Caddy, ``request.client.host`` solo devuelve la IP real del cliente
si uvicorn procesa los headers de proxy. Estos tests pinean que el entrypoint
lo configura para no volver a caer en el bloqueo compartido por IP de proxy.
"""

import uvicorn

import fact_claro_api


def test_entrypoint_levanta_uvicorn_con_proxy_headers(monkeypatch) -> None:
    capturado: dict = {}

    def _run_falsa(*args, **kwargs) -> None:
        capturado.update(kwargs)

    monkeypatch.setattr(uvicorn, "run", _run_falsa)
    fact_claro_api.main()

    assert capturado.get("proxy_headers") is True
    assert capturado.get("forwarded_allow_ips") == "*"
