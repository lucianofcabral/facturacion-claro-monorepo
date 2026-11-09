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
    )
