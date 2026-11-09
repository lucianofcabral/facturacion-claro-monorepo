from fact_claro_api.infrastructure.config import Settings


def get_uri() -> str:
    url = Settings.database_url
    if not url:
        raise RuntimeError("DATABASE_URL environment variable is not set")
    return url
