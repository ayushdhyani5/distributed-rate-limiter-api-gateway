import httpx
from fastapi import HTTPException, Request, Response

SKIP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
        "te", "trailer", "transfer-encoding", "upgrade", "host",
        "content-length"}

async def forward(request: Request, client: httpx.AsyncClient, routes):
    path = request.url.path
    route = next((r for r in routes
                  if path == r.prefix or path.startswith(r.prefix + "/")), None)
    if route is None:
        raise HTTPException(404, "Route not found")

    url = route.upstream + path
    if request.url.query:
        url += "?" + request.url.query

    try:
        upstream = await client.request(
            request.method,
            url,
            headers=[(k, v) for k, v in request.headers.items() if k not in SKIP],
            content=await request.body(),
            timeout=route.timeout_sec,
        )
    except httpx.TimeoutException:
        raise HTTPException(504, "Upstream timed out")
    except httpx.RequestError:
        raise HTTPException(502, "Upstream unavailable")

    response = Response(upstream.content, status_code=upstream.status_code)
    for k, v in upstream.headers.multi_items():
        # httpx already decompressed the body, so drop content-encoding
        if k not in SKIP and k != "content-encoding":
            response.headers.append(k, v)
    return response