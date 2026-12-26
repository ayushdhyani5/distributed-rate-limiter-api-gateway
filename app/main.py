from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI, Request
from app.auth import authenticate
from app.config import load_config
from app.proxy import forward
from http.cookiejar import CookieJar, DefaultCookiePolicy

config = load_config()

@asynccontextmanager
async def lifespan(app: FastAPI):
    no_cookies = CookieJar(DefaultCookiePolicy(allowed_domains=[]))
    async with httpx.AsyncClient(cookies=no_cookies) as client:
        app.state.client = client
        yield

app = FastAPI(title="API Gateway", lifespan=lifespan) 

@app.get("/health")
def health():
    return {"status": "ok"}

@app.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def proxy(request: Request):
    request.state.client = authenticate(request, config.clients)
    return await forward(request, request.app.state.client, config.routes)

