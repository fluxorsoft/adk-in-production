"""Identity for the repairs line (chapter 17): a Keycloak realm made through Keycloak's admin REST API, and a check
of the access token's signature against the realm's published keys (JWKS).

Lab passwords only (Keycloak listens on 127.0.0.1); invented people with example.com addresses.
"""
from __future__ import annotations

import os

import jwt
import requests

from . import settings

REALM = "wrenfield"
CLIENT_ID = "repairs-line"
CLIENT_SECRET = os.environ.get("WRENFIELD_KC_CLIENT_SECRET", "lab-only-client-secret")
USER_PASSWORD = os.environ.get("WRENFIELD_KC_USER_PASSWORD", "lab-only")
REDIRECT = "http://localhost:8765/callback"
ISSUER = f"{settings.KEYCLOAK}/realms/{REALM}"
OIDC = f"{ISSUER}/protocol/openid-connect"
PEOPLE = [("surveyor7", "Sam", "Surveyor", "surveyor"), ("handler1", "Hal", "Handler", "call_handler")]


def _admin() -> dict:
    r = requests.post(f"{settings.KEYCLOAK}/realms/master/protocol/openid-connect/token", timeout=10, data={
        "grant_type": "password", "client_id": "admin-cli", "username": "admin",
        "password": settings.KEYCLOAK_ADMIN_PASSWORD})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def make_realm() -> None:
    """A fresh realm: two roles, two people, and a confidential client that asks for consent.

    The client is made with fullScopeAllowed false (least privilege) and NO scope mappings yet, as a client made
    from JSON often is: then no role reaches the token at all (spike 1). add_role_scope() is the fix.
    """
    h, base = _admin(), f"{settings.KEYCLOAK}/admin/realms"
    requests.delete(f"{base}/{REALM}", headers=h, timeout=10)
    requests.post(base, headers=h, json={"realm": REALM, "enabled": True}, timeout=10).raise_for_status()
    for role in ("surveyor", "call_handler"):
        requests.post(f"{base}/{REALM}/roles", headers=h, json={"name": role}, timeout=10).raise_for_status()
    for user, first, last, role in PEOPLE:
        requests.post(f"{base}/{REALM}/users", headers=h, timeout=10, json={
            "username": user, "firstName": first, "lastName": last, "email": f"{user}@example.com",
            "emailVerified": True, "enabled": True,
            "credentials": [{"type": "password", "value": USER_PASSWORD, "temporary": False}]}).raise_for_status()
        uid = requests.get(f"{base}/{REALM}/users", headers=h, params={"username": user, "exact": "true"},
                           timeout=10).json()[0]["id"]
        rep = requests.get(f"{base}/{REALM}/roles/{role}", headers=h, timeout=10).json()
        requests.post(f"{base}/{REALM}/users/{uid}/role-mappings/realm", headers=h, json=[rep],
                      timeout=10).raise_for_status()
    requests.post(f"{base}/{REALM}/clients", headers=h, timeout=10, json={
        "clientId": CLIENT_ID, "secret": CLIENT_SECRET, "publicClient": False, "standardFlowEnabled": True,
        "consentRequired": True, "redirectUris": [REDIRECT], "fullScopeAllowed": False,
        "attributes": {"display.on.consent.screen": "true", "consent.screen.text": "Sign off repair jobs as yourself"},
        "protocolMappers": [{"name": "wrenfield roles", "protocol": "openid-connect",
                             "protocolMapper": "oidc-usermodel-realm-role-mapper",
                             "config": {"claim.name": "wrenfield_roles", "jsonType.label": "String",
                                        "multivalued": "true", "access.token.claim": "true",
                                        "id.token.claim": "true", "userinfo.token.claim": "true"}}]}
                  ).raise_for_status()


def add_role_scope() -> None:
    """Let ONLY the two repairs roles into this client's tokens (scope mappings), keeping least privilege."""
    h, base = _admin(), f"{settings.KEYCLOAK}/admin/realms/{REALM}"
    cid = requests.get(f"{base}/clients", headers=h, params={"clientId": CLIENT_ID}, timeout=10).json()[0]["id"]
    roles = [requests.get(f"{base}/roles/{r}", headers=h, timeout=10).json() for r in ("surveyor", "call_handler")]
    requests.post(f"{base}/clients/{cid}/scope-mappings/realm", headers=h, json=roles, timeout=10).raise_for_status()


def verify(token: str) -> dict:
    """Check the token's signature with the realm's JWKS, its issuer and expiry; return its claims."""
    key = jwt.PyJWKClient(f"{OIDC}/certs").get_signing_key_from_jwt(token)
    return jwt.decode(token, key.key, algorithms=["RS256"], issuer=ISSUER, options={"verify_aud": False})


def roles_of(claims: dict) -> list[str]:
    """Fail closed: no claim, no roles."""
    return list(claims.get("wrenfield_roles") or [])
