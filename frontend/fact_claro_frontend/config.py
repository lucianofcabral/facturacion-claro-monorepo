"""Configuración de ejecución del frontend.

La URL de la API se toma de la variable de entorno ``API_URL`` para poder
apuntar al backend local en desarrollo y a otro host en el deploy de 4
contenedores. Acá no se guardan credenciales.
"""

import os

DEFAULT_API_URL = "http://localhost:8000"

API_URL = os.environ.get("API_URL", DEFAULT_API_URL).rstrip("/")
