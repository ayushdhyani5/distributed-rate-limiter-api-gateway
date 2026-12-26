import hashlib
import hmac
from fastapi import HTTPException, Request
from app.config import Client


def hash_api_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


def authenticate(request: Request, clients: list[Client]) -> Client:
    api_key = request.headers.get("x-api-key")
    if not api_key:
        raise HTTPException(status_code=401, detail="Missing API key")

    key_hash = hash_api_key(api_key)
    matched: Client | None = None
    for client in clients:
        if hmac.compare_digest(key_hash, client.key_hash):
            matched = client

    if matched is None:
        raise HTTPException(status_code=401, detail="Invalid API key")

    return matched
