import secrets

import httpx2
from authlib.integrations.base_client import OAuthError
from authlib.integrations.starlette_client import OAuth
from joserfc.errors import JoseError
from starlette.concurrency import run_in_threadpool

from . import google_repository
from .service import AuthError, normalize_email


DISCOVERY_URL = "https://accounts.google.com/.well-known/openid-configuration"


class GoogleSignInError(Exception):
    pass


def create_client(settings):
    if not settings.google_enabled:
        return None
    registry = OAuth()
    return registry.register(
        "google",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        server_metadata_url=DISCOVERY_URL,
        client_kwargs={
            "scope": "openid email",
            "code_challenge_method": "S256",
            "token_endpoint_auth_method": "client_secret_post",
            "timeout": 8.0,
        },
    )


async def authorization_url(client, redirect_uri, state, verifier, nonce):
    try:
        result = await client.create_authorization_url(
            redirect_uri,
            state=state,
            code_verifier=verifier,
            nonce=nonce,
            prompt="select_account",
        )
        return result["url"]
    except (httpx2.HTTPError, OAuthError, ValueError) as error:
        raise GoogleSignInError("google_unavailable") from error


async def verified_account(client, redirect_uri, code, flow):
    try:
        provider_tokens = await client.fetch_access_token(
            redirect_uri=redirect_uri, code=code, code_verifier=flow["code_verifier"],
        )
        claims = await client.parse_id_token(
            provider_tokens,
            nonce=flow["nonce"],
            claims_options={"iss": {"values": ["https://accounts.google.com", "accounts.google.com"]}},
            leeway=30,
        )
    except (httpx2.HTTPError, OAuthError, JoseError, ValueError) as error:
        raise GoogleSignInError("google_failed") from error

    subject = claims.get("sub") if claims else None
    if not isinstance(subject, str) or not subject or len(subject) > 255:
        raise GoogleSignInError("google_failed")
    email = claims.get("email")
    verified = claims.get("email_verified")
    if not isinstance(email, str) or not (verified is True or verified == "true"):
        return subject, None
    try:
        return subject, normalize_email(email)
    except AuthError:
        return subject, None


async def start_flow(client, settings, remember, purpose, session_id):
    state = secrets.token_urlsafe(32)
    browser = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    nonce = secrets.token_urlsafe(32)
    url = await authorization_url(client, settings.google_redirect_uri, state, verifier, nonce)
    await run_in_threadpool(google_repository.save_flow, state, browser, verifier, nonce, remember, purpose, session_id)
    return url, browser
