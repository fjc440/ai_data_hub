"""
APIHub Bearer Token manager.

Fetches and caches a short-lived access_token from the Lenovo APIHub token
endpoint using the Password-grant flow:

  POST https://apihub-us-test.lenovo.com/token
  Header: X-API-KEY: {client_key}
  Body (form-urlencoded): username={username} & password={client_secret}

Response fields used:
  access_token   – the Bearer token to forward
  expires_in     – seconds until access_token expires (typically 300)
  refresh_token  – used to renew without re-entering credentials
  refresh_expires_in – seconds until refresh_token expires (typically 1800)

Refresh strategy:
  1. If access_token is still valid (>30 s left) → return cached token.
  2. If access_token is expired but refresh_token is still valid → use
     refresh_token grant to get a new pair silently.
  3. If both are expired → perform a full password-grant fetch.
"""

import asyncio
import logging
import time
from typing import Optional

import aiohttp

log = logging.getLogger(__name__)

# In-memory cache keyed by (token_url, api_key, username) so each distinct
# connection gets its own token state.  Values are dicts with the keys below.
_cache: dict[tuple[str, str, str], dict] = {}
_locks: dict[tuple[str, str, str], asyncio.Lock] = {}


def _cache_key(config: dict) -> tuple[str, str, str]:
    return (
        config.get("token_url", ""),
        config.get("api_key", ""),
        config.get("username", ""),
    )


def _lock_for(key: tuple[str, str]) -> asyncio.Lock:
    if key not in _locks:
        _locks[key] = asyncio.Lock()
    return _locks[key]


async def _fetch_with_password(session: aiohttp.ClientSession, config: dict) -> dict:
    """Full password-grant: returns the raw JSON response dict."""
    headers = {"X-API-KEY": config["api_key"]}
    data = {
        "username": config["username"],
        "password": config["password"],
    }
    async with session.post(config["token_url"], headers=headers, data=data) as resp:
        if resp.status != 200:
            body = await resp.text()
            raise RuntimeError(
                f"APIHub token fetch failed ({resp.status}): {body}"
            )
        return await resp.json(content_type=None)


async def _fetch_with_refresh(
    session: aiohttp.ClientSession, config: dict, refresh_token: str
) -> dict:
    """Refresh-token grant: returns the raw JSON response dict."""
    headers = {"X-API-KEY": config["api_key"]}
    data = {
        "grant_type": "refresh_token",
        "refresh_token": refresh_token,
    }
    async with session.post(config["token_url"], headers=headers, data=data) as resp:
        if resp.status != 200:
            raise RuntimeError(
                f"APIHub refresh failed ({resp.status}): {await resp.text()}"
            )
        return await resp.json(content_type=None)


def _store(key: tuple[str, str], payload: dict) -> None:
    now = time.time()
    _cache[key] = {
        "access_token": payload["access_token"],
        "access_expires_at": now + int(payload.get("expires_in", 300)),
        "refresh_token": payload.get("refresh_token", ""),
        "refresh_expires_at": now + int(payload.get("refresh_expires_in", 1800)),
    }


async def get_token(config: dict) -> Optional[str]:
    """
    Return a valid access_token for the given connection config.

    config must contain:
      token_url – the token endpoint URL
      api_key   – X-API-KEY header value
      username  – form field
      password  – form field (Client_Secret)

    Returns None if config is incomplete or on unrecoverable error.
    """
    if not all(config.get(k) for k in ("token_url", "api_key", "username", "password")):
        log.warning("apihub_token: incomplete config, skipping auto-token")
        return None

    key = _cache_key(config)
    lock = _lock_for(key)

    async with lock:
        now = time.time()
        cached = _cache.get(key)

        # 1. access_token still valid (>30 s buffer)
        if cached and cached["access_expires_at"] - now > 30:
            return cached["access_token"]

        async with aiohttp.ClientSession(connector=aiohttp.TCPConnector(ssl=False)) as session:
            # 2. Try refresh_token if it has not expired (>30 s buffer)
            if (
                cached
                and cached.get("refresh_token")
                and cached["refresh_expires_at"] - now > 30
            ):
                try:
                    payload = await _fetch_with_refresh(
                        session, config, cached["refresh_token"]
                    )
                    _store(key, payload)
                    log.debug("apihub_token: refreshed via refresh_token")
                    return _cache[key]["access_token"]
                except Exception as exc:
                    log.warning(f"apihub_token: refresh_token grant failed ({exc}), falling back to password grant")

            # 3. Full password grant
            try:
                payload = await _fetch_with_password(session, config)
                _store(key, payload)
                log.debug("apihub_token: fetched via password grant")
                return _cache[key]["access_token"]
            except Exception as exc:
                log.error(f"apihub_token: password grant failed: {exc}")
                return None
