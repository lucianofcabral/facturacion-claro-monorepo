"""Punto de entrada del paquete fact_claro_api.

Levanta la app FastAPI con uvicorn. Para desarrollo usá:
    uv run uvicorn fact_claro_api.presentation.main:create_app --factory --reload
"""


def main() -> None:
    import uvicorn

    uvicorn.run(
        "fact_claro_api.presentation.main:create_app",
        factory=True,
        host="0.0.0.0",
        port=8000,
        # Detrás de Caddy, request.client.host es la IP del proxy salvo que
        # uvicorn procese los headers reenviados; sin esto el rate limiter de
        # login agruparía a todos los clientes bajo la misma IP. La app no
        # publica puertos (solo sale por Caddy), por eso "*" es aceptable acá.
        proxy_headers=True,
        forwarded_allow_ips="*",
    )
