"""Cliente HTTP mínimo contra la API FastAPI de fact-claro-api.

El frontend no habla con la base de datos: consume la API por HTTP y adjunta
``Authorization: Bearer <token>`` cuando hay token.
"""

from typing import Any

import httpx

from .config import API_URL

DEFAULT_TIMEOUT = 10.0
# La importación de un ciclo puede tardar: se usa un timeout más largo.
IMPORT_TIMEOUT = 120.0


class ApiError(Exception):
    """Error devuelto por la API (o por la red) con un mensaje para el usuario."""

    def __init__(self, detail: str, status_code: int | None = None) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def auth_headers(token: str | None = None) -> dict[str, str]:
    """Arma los headers de una request, con Bearer si hay token."""
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _new_client(timeout: float = DEFAULT_TIMEOUT) -> httpx.AsyncClient:
    """Crea el cliente HTTP. Aislado para poder sustituirlo en pruebas."""
    return httpx.AsyncClient(base_url=API_URL, timeout=timeout)


def _error_detail(response: httpx.Response) -> str:
    """Extrae ``detail`` del body de error de FastAPI."""
    try:
        body = response.json()
    except ValueError:
        return f"Error {response.status_code} de la API."
    if isinstance(body, dict) and body.get("detail"):
        return str(body["detail"])
    return f"Error {response.status_code} de la API."


async def _request(
    method: str,
    path: str,
    token: str | None = None,
    *,
    json: dict | list | None = None,
    params: dict | None = None,
    files: dict | None = None,
    data: dict | None = None,
    timeout: float = DEFAULT_TIMEOUT,
    expected: int = httpx.codes.OK,
) -> httpx.Response:
    """Ejecuta una request HTTP y devuelve la respuesta si el status coincide.

    - Si la red/la API falla, levanta ``ApiError("No se pudo conectar con la API.")``.
    - Si el status no es ``expected``, levanta ``ApiError`` con el ``detail``.
    - Multipart (``files``) usa sólo el Bearer: httpx arma el Content-Type
      multipart (con su boundary) y un Content-Type explícito lo rompería.
    """
    if files is not None:
        headers = {"Authorization": f"Bearer {token}"} if token else {}
    else:
        headers = auth_headers(token)
    try:
        async with _new_client(timeout) as client:
            response = await client.request(
                method,
                path,
                json=json,
                params=params,
                files=files,
                data=data,
                headers=headers,
            )
    except httpx.HTTPError as exc:  # API caída, DNS, timeout
        raise ApiError("No se pudo conectar con la API.") from exc
    if response.status_code != expected:
        raise ApiError(_error_detail(response), response.status_code)
    return response


async def login(username: str, password: str) -> dict[str, Any]:
    """Llama a ``POST /auth/login`` y devuelve ``{access_token, user}``."""
    response = await _request(
        "POST",
        "/auth/login",
        json={"username": username, "password": password},
    )
    return response.json()


async def get_me(token: str) -> dict[str, Any]:
    """Llama a ``GET /auth/me`` con el token y devuelve el usuario."""
    response = await _request("GET", "/auth/me", token)
    return response.json()


async def list_conceptos(token: str) -> list[dict[str, Any]]:
    """Llama a ``GET /conceptos`` con el token y devuelve la lista."""
    response = await _request("GET", "/conceptos", token)
    return response.json()


async def create_concepto(token: str, data: dict) -> dict[str, Any]:
    """Llama a ``POST /conceptos`` y devuelve la entidad creada (201).

    El 409 trae el detalle del backend cuando el ``id_concepto`` ya existe.
    """
    response = await _request(
        "POST", "/conceptos", token, json=data, expected=httpx.codes.CREATED
    )
    return response.json()


async def update_concepto(token: str, id: int, data: dict) -> dict[str, Any]:
    """Llama a ``PUT /conceptos/{id}`` (id interno) y devuelve la entidad."""
    response = await _request("PUT", f"/conceptos/{id}", token, json=data)
    return response.json()


async def delete_concepto(token: str, id_concepto: str) -> None:
    """Llama a ``DELETE /conceptos/{id_concepto}`` (clave de negocio, str).

    204 significa borrado (o inexistente); el 409 trae el detalle del backend
    cuando el concepto tiene consumos o cargos asociados.
    """
    await _request(
        "DELETE",
        f"/conceptos/{id_concepto}",
        token,
        expected=httpx.codes.NO_CONTENT,
    )


async def list_planes(token: str) -> list[dict[str, Any]]:
    """Llama a ``GET /planes`` con el token y devuelve la lista."""
    response = await _request("GET", "/planes", token)
    return response.json()


async def create_plan(token: str, data: dict) -> dict[str, Any]:
    """Llama a ``POST /planes`` y devuelve la entidad creada (201).

    El 409 trae el detalle del backend cuando el ``id_plan`` ya existe.
    """
    response = await _request(
        "POST", "/planes", token, json=data, expected=httpx.codes.CREATED
    )
    return response.json()


async def update_plan(token: str, id: int, data: dict) -> dict[str, Any]:
    """Llama a ``PUT /planes/{id}`` (id interno) y devuelve la entidad.

    El toggle de activo usa este mismo endpoint con ``{"active": bool}``.
    """
    response = await _request("PUT", f"/planes/{id}", token, json=data)
    return response.json()


async def list_cobranzas(token: str) -> list[dict[str, Any]]:
    """Llama a ``GET /cobranzas`` con el token y devuelve la lista."""
    response = await _request("GET", "/cobranzas", token)
    return response.json()


async def create_cobranza(token: str, data: dict) -> dict[str, Any]:
    """Llama a ``POST /cobranzas`` y devuelve la entidad creada (201).

    El 409 trae el detalle del backend cuando el ``cod_cobranza`` ya existe.
    """
    response = await _request(
        "POST", "/cobranzas", token, json=data, expected=httpx.codes.CREATED
    )
    return response.json()


async def update_cobranza(token: str, id: int, data: dict) -> dict[str, Any]:
    """Llama a ``PUT /cobranzas/{id}`` (solo la descripción) y devuelve la entidad."""
    response = await _request("PUT", f"/cobranzas/{id}", token, json=data)
    return response.json()


async def list_cobranza_lineas(
    token: str, cod_cobranza: str, ciclo_id: int
) -> list[dict[str, Any]]:
    """Líneas de la cobranza con consumo en el ciclo (detalle del diálogo).

    Cada ítem trae ``neto``/``impuestos``/``bruto`` (suma de consumos de la
    línea en el ciclo) y ``ciclo`` con el ``anio_mes`` (ej. 202610).
    """
    response = await _request(
        "GET",
        f"/cobranzas/{cod_cobranza}/lineas",
        token,
        params={"ciclo_id": ciclo_id},
    )
    return response.json()


async def list_cobranza_equipos(token: str, cod_cobranza: str) -> list[dict[str, Any]]:
    """Equipos de la cobranza para la tabla de detalle (sin ``nro_serie``)."""
    response = await _request("GET", f"/cobranzas/{cod_cobranza}/equipos", token)
    return response.json()


async def list_linea_equipos(token: str, nro_linea: str) -> list[dict[str, Any]]:
    """Equipos de una línea (misma forma que el detalle de cobranzas)."""
    response = await _request("GET", f"/lineas/{nro_linea}/equipos", token)
    return response.json()


async def list_linea_consumos_resumen(
    token: str, nro_linea: str
) -> list[dict[str, Any]]:
    """Consumos de la línea consolidados por ciclo+plan (sin concepto)."""
    response = await _request("GET", f"/lineas/{nro_linea}/consumos/resumen", token)
    return response.json()


async def list_linea_consumos_detalle(
    token: str, nro_linea: str, ciclo_id: int | None = None
) -> list[dict[str, Any]]:
    """Consumos de la línea desglosados por concepto.

    ``ciclo_id`` es opcional: si no se pasa (o es 0), la API devuelve todos
    los ciclos. ``ciclo`` en cada ítem es el ``anio_mes`` (ej. 202610).
    """
    params = {"ciclo_id": ciclo_id} if ciclo_id else None
    response = await _request(
        "GET",
        f"/lineas/{nro_linea}/consumos/detalle",
        token,
        params=params,
    )
    return response.json()


async def list_cobranza_cuotas(token: str, cod_cobranza: str) -> list[dict[str, Any]]:
    """Cuotas de los equipos de la cobranza (detalle del diálogo).

    ``cant_cuotas`` es el total de cuotas del equipo y ``ciclo`` el
    ``anio_mes`` de la cuota.
    """
    response = await _request("GET", f"/cobranzas/{cod_cobranza}/cuotas", token)
    return response.json()


async def list_lineas(token: str) -> list[dict[str, Any]]:
    """Llama a ``GET /lineas`` con el token y devuelve la lista.

    Cada línea trae la cobranza anidada (``cobranza.cod_cobranza``).
    """
    response = await _request("GET", "/lineas", token)
    return response.json()


async def create_linea(token: str, data: dict) -> dict[str, Any]:
    """Llama a ``POST /lineas`` y devuelve la entidad creada (201).

    El 409 trae el detalle del backend cuando el ``nro_linea`` ya existe.
    """
    response = await _request(
        "POST", "/lineas", token, json=data, expected=httpx.codes.CREATED
    )
    return response.json()


async def update_linea(token: str, id: int, data: dict) -> dict[str, Any]:
    """Llama a ``PUT /lineas/{id}`` y devuelve la entidad.

    La edición no acepta ``suspendida``; el toggle de activo usa
    ``{"active": bool}``.
    """
    response = await _request("PUT", f"/lineas/{id}", token, json=data)
    return response.json()


async def list_ciclos(
    token: str, pagina: int = 1, por_pagina: int = 12
) -> dict[str, Any]:
    """Llama a ``GET /ciclos`` paginado y devuelve ``{total, items}``.

    Los totales (``iva27``/``iva21``/``iva10_5``/``total_factura``) vienen como
    strings desde la API (Decimal serializado).
    """
    response = await _request(
        "GET",
        "/ciclos",
        token,
        params={"pagina": pagina, "por_pagina": por_pagina},
    )
    return response.json()


async def list_ciclos_activos(token: str) -> list[dict[str, Any]]:
    """Llama a ``GET /ciclos/activos`` (ciclos con cierre vigente)."""
    response = await _request("GET", "/ciclos/activos", token)
    return response.json()


async def list_resumen_cobranzas(token: str, ciclo_id: int) -> list[dict[str, Any]]:
    """Cobranzas presentes en el snapshot del cierre del ciclo."""
    response = await _request("GET", f"/ciclos/{ciclo_id}/resumen/cobranzas", token)
    return response.json()


async def get_resumen(
    token: str, ciclo_id: int, cod_cobranzas: list[str]
) -> dict[str, Any]:
    """Llama a ``GET /ciclos/{id}/resumen`` y devuelve ``{columnas, filas}``.

    ``cod_cobranzas`` vacío significa "sin filtro" y no se manda el param.
    """
    params: dict[str, Any] = {}
    if cod_cobranzas:
        params["cod_cobranzas"] = ",".join(cod_cobranzas)
    response = await _request(
        "GET",
        f"/ciclos/{ciclo_id}/resumen",
        token,
        params=params or None,
    )
    return response.json()


async def get_importes(token: str, ciclo_id: int) -> dict[str, Any]:
    """Llama a ``GET /ciclos/{id}/importes`` y devuelve ``{factura, asiento}``.

    Cada desglose es un dict con los montos como string (la API serializa los
    ``Decimal`` así); la UI los formatea con ``_formatear_monto``.
    """
    response = await _request("GET", f"/ciclos/{ciclo_id}/importes", token)
    return response.json()


async def get_factura_pdf(token: str, ciclo_id: int) -> bytes:
    """Llama a ``POST /ciclos/{id}/factura`` y devuelve los bytes del PDF.

    La respuesta es binaria (``application/pdf``), no JSON; los errores sí
    vienen como ``{"detail": ...}``.
    """
    response = await _request("POST", f"/ciclos/{ciclo_id}/factura", token)
    return response.content


async def importar_ciclo(
    token: str,
    file_bytes: bytes,
    filename: str,
    forzar_reemplazo: bool = False,
) -> dict[str, Any]:
    """Sube el CSV comprimido y devuelve el resumen de la importación.

    Multipart: campo ``archivo`` + query ``forzar_reemplazo``. El timeout es
    más largo que el default porque el import puede tardar.
    """
    response = await _request(
        "POST",
        "/ciclos/importar",
        token,
        files={"archivo": (filename, file_bytes, "application/gzip")},
        params={"forzar_reemplazo": str(forzar_reemplazo).lower()},
        timeout=IMPORT_TIMEOUT,
    )
    return response.json()


# --- Hub de un ciclo: cierre, asiento, documentos, exportación, cuotas y
# --- consumos (todo bajo /ciclos/{id}/...).


async def get_cierre(token: str, ciclo_id: int) -> dict[str, Any] | None:
    """Llama a ``GET /ciclos/{id}/cierre`` y devuelve el cierre vigente.

    La respuesta es ``null`` (``None``) cuando el ciclo todavía no tiene
    ningún cierre vigente.
    """
    response = await _request("GET", f"/ciclos/{ciclo_id}/cierre", token)
    return response.json()


async def post_cierre(token: str, ciclo_id: int) -> dict[str, Any]:
    """Llama a ``POST /ciclos/{id}/cierre`` y devuelve el cierre creado (201).

    Cerrar el ciclo persiste el snapshot de las planillas y genera la factura
    y el asiento; el 404 trae el detalle del backend si el ciclo no existe.
    """
    response = await _request(
        "POST", f"/ciclos/{ciclo_id}/cierre", token, expected=httpx.codes.CREATED
    )
    return response.json()


async def delete_cierre(token: str, ciclo_id: int) -> None:
    """Reabre el ciclo (``DELETE /ciclos/{id}/cierre``).

    Desmarca el cierre vigente (``vigente=False``) para poder corregir cuotas.
    """
    await _request(
        "DELETE", f"/ciclos/{ciclo_id}/cierre", token, expected=httpx.codes.NO_CONTENT
    )


async def post_asiento(token: str, ciclo_id: int) -> bytes:
    """Llama a ``POST /ciclos/{id}/asiento`` y devuelve los bytes del PDF.

    La respuesta es binaria (``application/pdf``), no JSON; los errores sí
    vienen como ``{"detail": ...}``.
    """
    response = await _request("POST", f"/ciclos/{ciclo_id}/asiento", token)
    return response.content


async def list_documentos(token: str, ciclo_id: int) -> list[dict[str, Any]]:
    """Llama a ``GET /ciclos/{id}/documentos`` (metadatos, sin contenido)."""
    response = await _request("GET", f"/ciclos/{ciclo_id}/documentos", token)
    return response.json()


async def subir_documento(
    token: str,
    ciclo_id: int,
    file_bytes: bytes,
    filename: str,
    descripcion: str = "",
) -> dict[str, Any]:
    """Sube un documento al ciclo y devuelve sus metadatos (201).

    Multipart: campo ``archivo`` + form ``descripcion``.
    """
    response = await _request(
        "POST",
        f"/ciclos/{ciclo_id}/documentos",
        token,
        files={"archivo": (filename, file_bytes, "application/octet-stream")},
        data={"descripcion": descripcion},
        expected=httpx.codes.CREATED,
    )
    return response.json()


async def descargar_documento(token: str, ciclo_id: int, document_hash: str) -> bytes:
    """Baja el contenido de un documento del ciclo (``bytes``).

    La respuesta es binaria; los errores sí vienen como ``{"detail": ...}``.
    """
    response = await _request(
        "GET", f"/ciclos/{ciclo_id}/documentos/{document_hash}", token
    )
    return response.content


async def exportar_excel(token: str, ciclo_id: int, tipo: str) -> bytes:
    """Genera el Excel de una planilla del ciclo (``tipo``) y devuelve bytes."""
    response = await _request("GET", f"/ciclos/{ciclo_id}/exportar/{tipo}", token)
    return response.content


async def list_cierres(token: str, ciclo_id: int) -> list[dict[str, Any]]:
    """Historial de cierres del ciclo (``GET /ciclos/{id}/cierres``).

    Cada item trae ``id``, ``fecha_cierre``, ``vigente``, ``cant_planillas`` y
    ``cant_documentos``; el backend los ordena del más reciente al más viejo.
    """
    response = await _request("GET", f"/ciclos/{ciclo_id}/cierres", token)
    return response.json()


async def get_cierre_detalle(
    token: str, ciclo_id: int, cierre_id: int
) -> dict[str, Any]:
    """Vista de datos de un cierre (``GET /ciclos/{id}/cierres/{cierre_id}``).

    Devuelve ``{id, fecha_cierre, vigente, planillas, documentos}``: cada
    planilla del snapshot con sus ``totales`` por columna numérica y los
    documentos del cierre (factura y asiento PDF).
    """
    response = await _request("GET", f"/ciclos/{ciclo_id}/cierres/{cierre_id}", token)
    return response.json()


async def exportar_cierre_excel(
    token: str, ciclo_id: int, cierre_id: int, planilla_id: int
) -> bytes:
    """Excel de una planilla del snapshot de ese cierre (``bytes``).

    La planilla se identifica por su ``id`` (los nombres son descriptivos:
    "Planilla General - Linea", ...), no por una clave corta. El archivo
    sale de la data congelada al cerrar el ciclo.
    """
    response = await _request(
        "GET",
        f"/ciclos/{ciclo_id}/cierres/{cierre_id}/exportar/{planilla_id}",
        token,
    )
    return response.content


async def list_ciclo_cuotas(token: str, ciclo_id: int) -> list[dict[str, Any]]:
    """Cuotas de equipos del ciclo (``GET /ciclos/{id}/cuotas``)."""
    response = await _request("GET", f"/ciclos/{ciclo_id}/cuotas", token)
    return response.json()


async def list_ciclo_consumos_resumen(
    token: str, ciclo_id: int
) -> list[dict[str, Any]]:
    """Consumos del ciclo consolidados por línea (tabla viva)."""
    response = await _request("GET", f"/ciclos/{ciclo_id}/consumos/resumen", token)
    return response.json()


async def list_ciclo_consumos_detalle(
    token: str, ciclo_id: int
) -> list[dict[str, Any]]:
    """Consumos del ciclo desglosados por línea, plan y concepto."""
    response = await _request("GET", f"/ciclos/{ciclo_id}/consumos/detalle", token)
    return response.json()


async def list_ciclo_consumos_cobranza(
    token: str, ciclo_id: int
) -> list[dict[str, Any]]:
    """Consumos del ciclo consolidados por cobranza (tabla viva)."""
    response = await _request("GET", f"/ciclos/{ciclo_id}/consumos/cobranza", token)
    return response.json()


async def list_usuarios(token: str) -> list[dict[str, Any]]:
    """Llama a ``GET /usuarios`` (solo admin) y devuelve la lista."""
    response = await _request("GET", "/usuarios", token)
    return response.json()


async def create_usuario(token: str, data: dict) -> dict[str, Any]:
    """Llama a ``POST /usuarios`` (solo admin) y devuelve el usuario (201).

    El 409 trae el detalle del backend cuando el username ya existe.
    """
    response = await _request(
        "POST", "/usuarios", token, json=data, expected=httpx.codes.CREATED
    )
    return response.json()


async def update_usuario_password(token: str, id: int, data: dict) -> dict[str, Any]:
    """Llama a ``PUT /usuarios/{id}/password`` (solo admin) y devuelve el usuario."""
    response = await _request("PUT", f"/usuarios/{id}/password", token, json=data)
    return response.json()


async def list_equipos(token: str) -> list[dict[str, Any]]:
    """Llama a ``GET /equipos`` con el token y devuelve la lista."""
    response = await _request("GET", "/equipos", token)
    return response.json()


async def create_equipo(token: str, data: dict) -> dict[str, Any]:
    """Llama a ``POST /equipos`` y devuelve la entidad creada (201)."""
    response = await _request(
        "POST", "/equipos", token, json=data, expected=httpx.codes.CREATED
    )
    return response.json()


async def update_equipo(token: str, id: int, data: dict) -> dict[str, Any]:
    """Llama a ``PUT /equipos/{id}`` y devuelve la entidad actualizada."""
    response = await _request("PUT", f"/equipos/{id}", token, json=data)
    return response.json()


async def list_equipo_cuotas(token: str, id: int) -> list[dict[str, Any]]:
    """Cuotas de un equipo (``GET /equipos/{id}/cuotas``).

    Cada cuota trae ``pagada`` (True si su ciclo tiene cierre vigente),
    ``ciclo`` (``anio_mes``), ``ciclo_id``, ``nro_cuota``, ``cant_cuotas``,
    ``neto``, ``impuestos`` y ``bruto``.
    """
    response = await _request("GET", f"/equipos/{id}/cuotas", token)
    return response.json()


async def guardar_equipo_cuotas(
    token: str, equipo_id: int, cuotas: list[dict]
) -> list[dict[str, Any]]:
    """Reemplaza las cuotas no pagadas (``PUT /equipos/{id}/cuotas``).

    El body es la lista de cuotas no pagadas staged en el diálogo de edición
    (``ciclo_id`` + ``monto_cuota_neto``/``monto_cuota_impuestos``/
    ``monto_cuota_bruto``): la API reemplaza esas cuotas de forma atómica y
    deja las pagadas intactas (S9). Devuelve la lista completa con la misma
    forma que ``list_equipo_cuotas`` (``pagada``, ``nro_cuota``,
    ``cant_cuotas`` canónicos).
    """
    response = await _request("PUT", f"/equipos/{equipo_id}/cuotas", token, json=cuotas)
    return response.json()


async def recalcular_equipo_cuotas(token: str, equipo_id: int) -> list[dict[str, Any]]:
    """Recalcula las cuotas no pagadas (``POST /equipos/{id}/cuotas/recalcular``).

    Reparte el total ya guardado del equipo (neto/impuestos/bruto) entre las
    cuotas cuyo ciclo no tiene cierre vigente; las pagadas no cambian. La
    primera no pagada absorbe el resto y la respuesta trae la lista completa
    con la misma forma que ``list_equipo_cuotas``. Si las pagadas ya superan el
    total, la API responde 422 y se propaga como ``ApiError`` con ese detalle.
    """
    response = await _request("POST", f"/equipos/{equipo_id}/cuotas/recalcular", token)
    return response.json()


async def create_equipo_cuota(token: str, equipo_id: int, data: dict) -> dict[str, Any]:
    """Alta de cuota (``POST /equipos/{id}/cuotas``). Devuelve la entidad (201)."""
    response = await _request(
        "POST",
        f"/equipos/{equipo_id}/cuotas",
        token,
        json=data,
        expected=httpx.codes.CREATED,
    )
    return response.json()


async def update_equipo_cuota(
    token: str, equipo_id: int, ciclo_id: int, data: dict
) -> dict[str, Any]:
    """Edita montos de una cuota (``PUT /equipos/{id}/cuotas/{ciclo_id}``)."""
    response = await _request(
        "PUT", f"/equipos/{equipo_id}/cuotas/{ciclo_id}", token, json=data
    )
    return response.json()


async def delete_equipo_cuota(token: str, equipo_id: int, ciclo_id: int) -> None:
    """Elimina una cuota (``DELETE /equipos/{id}/cuotas/{ciclo_id}``)."""
    await _request(
        "DELETE",
        f"/equipos/{equipo_id}/cuotas/{ciclo_id}",
        token,
        expected=httpx.codes.NO_CONTENT,
    )


# --- Asociación de consumos con equipos -------------------------------------


async def list_consumos_asociacion(
    token: str,
    *,
    nro_linea: str | None = None,
    concepto: str | None = None,
    anio: int | None = None,
    mes: int | None = None,
    estado: str = "sin_equipo",
    page: int = 1,
    page_size: int = 20,
) -> dict[str, Any]:
    """Consumos paginados para asociar/desasociar (``GET /asociacion/consumos``).

    Devuelve ``{"filas": [...], "total": N}``.
    """
    params: dict[str, Any] = {"estado": estado, "page": page, "page_size": page_size}
    if nro_linea:
        params["nro_linea"] = nro_linea
    if concepto:
        params["concepto"] = concepto
    if anio is not None:
        params["anio"] = anio
    if mes is not None:
        params["mes"] = mes
    response = await _request("GET", "/asociacion/consumos", token, params=params)
    return response.json()


async def list_equipos_resumen(
    token: str,
    *,
    nro_linea: str | None = None,
    descripcion: str | None = None,
    aniomes_primera_cuota: int | None = None,
) -> list[dict[str, Any]]:
    """Equipos en formato resumen (``GET /asociacion/equipos``)."""
    params: dict[str, Any] = {}
    if nro_linea:
        params["nro_linea"] = nro_linea
    if descripcion:
        params["descripcion"] = descripcion
    if aniomes_primera_cuota is not None:
        params["aniomes_primera_cuota"] = aniomes_primera_cuota
    response = await _request("GET", "/asociacion/equipos", token, params=params)
    return response.json()


async def asociar_consumos(token: str, consumo_ids: list[int], equipo_id: int) -> None:
    """Asocia varios consumos a un equipo (``POST /asociacion/asociar``)."""
    await _request(
        "POST",
        "/asociacion/asociar",
        token,
        json={"consumo_ids": consumo_ids, "equipo_id": equipo_id},
        expected=httpx.codes.NO_CONTENT,
    )


async def desasociar_consumos(token: str, consumo_ids: list[int]) -> None:
    """Desasocia varios consumos (``POST /asociacion/desasociar``)."""
    await _request(
        "POST",
        "/asociacion/desasociar",
        token,
        json={"consumo_ids": consumo_ids},
        expected=httpx.codes.NO_CONTENT,
    )
