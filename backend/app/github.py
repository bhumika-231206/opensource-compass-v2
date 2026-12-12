"""Server-only OAuth provider client."""

import asyncio
import json
import re

import httpx


class ProviderError(Exception):
    pass


async def json_object(client, method, url, **options):
    async with client.stream(method, url, **options) as response:
        if response.status_code != 200:
            raise ProviderError
        body = bytearray()
        async for chunk in response.aiter_raw():
            if len(body) + len(chunk) > 65536:
                raise ProviderError
            body.extend(chunk)
        result = json.loads(body)
        if not isinstance(result, dict):
            raise ProviderError
        return result


async def fetch_profile(client_id, secret, callback, code, verifier):
    try:
        async with asyncio.timeout(12), httpx.AsyncClient(
            timeout=5, trust_env=False, headers={"Accept": "application/json", "Accept-Encoding": "identity"}
        ) as client:
            token = await json_object(client, "POST", "https://github.com/login/oauth/access_token", data={
                "client_id": client_id, "client_secret": secret, "redirect_uri": callback,
                "code": code, "code_verifier": verifier,
            })
            access = token.get("access_token")
            if (not isinstance(access, str) or not re.fullmatch(r"[A-Za-z0-9._~-]{1,2048}", access)
                    or str(token.get("token_type")).lower() != "bearer" or token.get("scope")):
                raise ProviderError
            profile = await json_object(client, "GET", "https://api.github.com/user",
                                        headers={"Authorization": f"Bearer {access}"})
    except (TimeoutError, httpx.HTTPError, ValueError, RecursionError):
        raise ProviderError from None

    identity, login = profile.get("id"), profile.get("login")
    if (type(identity) is not int or not 0 < identity < 2**63
            or not isinstance(login, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,255}", login)):
        raise ProviderError
    avatar = profile.get("avatar_url")
    if not isinstance(avatar, str) or not re.fullmatch(r"https://avatars\.githubusercontent\.com/[A-Za-z0-9/?=&._%-]{1,2000}", avatar):
        avatar = None
    return {"github_user_id": identity, "github_username": login, "avatar_url": avatar}
