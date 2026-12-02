
import httpx
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import Response

from discovery import resolve_service, SERVICE_NAMES

router = APIRouter(tags=["Reverse Proxy"])

HOP_HEADERS = {
    "host",
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailer",
    "transfer-encoding",
    "upgrade",
    "content-length",
}


@router.api_route(
    "/{service}/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]
)
@router.api_route(
    "/{service}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"]
)
async def proxy_request(
    request: Request,
    service: str,
    path: str = ""
):
    if service not in SERVICE_NAMES:
        raise HTTPException(
            status_code=404,
            detail="Unknown microservice"
        )

    base_url = resolve_service(service)

    # Le prefixe Gateway n'est pas transmis au microservice
    target = f"{base_url}/{path}"

    if request.url.query:
        target += f"?{request.url.query}"

    headers = {
        key: value
        for key, value in request.headers.items()
        if key.lower() not in HOP_HEADERS
    }

    body = await request.body()

    try:
        async with httpx.AsyncClient(
            timeout=15.0,
            follow_redirects=False
        ) as client:
            upstream = await client.request(
                method=request.method,
                url=target,
                content=body,
                headers=headers
            )

    except httpx.RequestError:
        raise HTTPException(
            status_code=503,
            detail=f"Service {service} is unreachable"
        )

    # HTTPX peut decomprimer le corps de reponse.
    # On retire les entetes devenus incorrects.
    excluded = HOP_HEADERS | {
        "content-encoding",
        "etag", "date", "server",
    }

    response_headers = {
        key: value
        for key, value in upstream.headers.items()
        if key.lower() not in excluded
    }

    return Response(
        content=upstream.content,
        status_code=upstream.status_code,
        headers=response_headers
    )


