"""Chapter 17: the surveyor signs off as themselves. OAuth authorization code with a consent screen (Keycloak 26.4).

The sign-off node has an ADK auth_config, so the workflow pauses with adk_request_credential. The person logs in
and consents; the client hands back the callback URL; ADK exchanges the code for a token itself. The node checks
the token's signature (JWKS) and the role in it. Only a surveyor may sign off; anyone else is refused and recorded.
The "browser" here is scripted with plain HTTP form posts to Keycloak's real login and consent pages.

  python labs/ch17/signoff_identity.py setup | scope | <user> <accept|deny>
"""
import asyncio
import html
import re
import sys
import urllib.parse

import requests
from fastapi.openapi.models import OAuth2, OAuthFlowAuthorizationCode, OAuthFlows
from google.adk import Event, Runner, Workflow
from google.adk.agents.context import Context
from google.adk.auth.auth_credential import AuthCredential, AuthCredentialTypes, OAuth2Auth
from google.adk.auth.auth_tool import AuthConfig
from google.adk.sessions import InMemorySessionService
from google.adk.workflow import node

from wrenfield import identity as idp
from wrenfield.runner import answer, text, turn

auth_config = AuthConfig(
    auth_scheme=OAuth2(flows=OAuthFlows(authorizationCode=OAuthFlowAuthorizationCode(
        authorizationUrl=f"{idp.OIDC}/auth", tokenUrl=f"{idp.OIDC}/token", scopes={"openid": "who you are"}))),
    raw_auth_credential=AuthCredential(auth_type=AuthCredentialTypes.OAUTH2, oauth2=OAuth2Auth(
        client_id=idp.CLIENT_ID, client_secret=idp.CLIENT_SECRET, redirect_uri=idp.REDIRECT)),
    credential_key="surveyor_token",
)


@node(auth_config=auth_config, rerun_on_resume=True)
def verified_signoff(ctx: Context):
    cred = ctx.get_auth_response(auth_config)
    token = cred.oauth2.access_token if cred and cred.oauth2 else None
    if not token:
        yield Event(route="refused", state={"status": "no identity: job stays open"})
        return
    claims = idp.verify(token)
    who, roles = claims.get("preferred_username"), idp.roles_of(claims)
    print(f"    token checked (signature, issuer, expiry): user {who}, wrenfield_roles {roles}")
    if "surveyor" in roles:
        yield Event(route="signed", state={"signed_by": who, "signed_by_verified": True, "status": "closed"})
    else:
        yield Event(route="refused", state={"status": f"refused: {who} is not a surveyor; job stays open",
                                            "attempted_by": who})


def closed(signed_by: str):
    yield Event(message=f"Job closed. Signed off by {signed_by} (identity checked against Keycloak's keys).")


def refused(status: str):
    yield Event(message=status)


root = Workflow(name="signoff", edges=[("START", verified_signoff),
                                       (verified_signoff, {"signed": closed, "refused": refused})])


def browser(auth_uri: str, user: str, consent: str) -> str:
    """What a person does in a browser: log in, then accept or deny the consent screen. Returns the callback URL."""
    s = requests.Session()
    r = s.get(auth_uri, timeout=10)
    for c in s.cookies:  # Keycloak marks cookies Secure; a browser sends them to localhost, requests does not
        c.secure = False
    action = html.unescape(re.search(r'<form[^>]*id="kc-form-login"[^>]*action="([^"]+)"', r.text).group(1))
    r = s.post(action, data={"username": user, "password": idp.USER_PASSWORD}, allow_redirects=False, timeout=10)
    if r.status_code == 302 and "login-actions/required-action" in r.headers["Location"]:
        r = s.get(r.headers["Location"], timeout=10)               # Keycloak's consent screen
    if r.status_code == 200:
        screen = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", r.text))
        print(f"    consent screen shows 'Sign off repair jobs as yourself': "
              f"{'Sign off repair jobs as yourself' in screen}; {user} chooses {consent.upper()}")
        action = urllib.parse.urljoin(r.url, html.unescape(re.search(r'<form[^>]*action="([^"]+)"', r.text).group(1)))
        data = dict(re.findall(r'<input[^>]*type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', r.text))
        data["accept" if consent == "accept" else "cancel"] = "x"
        r = s.post(action, data=data, allow_redirects=False, timeout=10)
    return r.headers["Location"]


async def signoff(user: str, consent: str):
    svc = InMemorySessionService()
    runner = Runner(node=root, app_name="ch17", session_service=svc)
    s = await svc.create_session(app_name="ch17", user_id="u")
    print(f"\n== {user} tries to sign off job R-1000, consent: {consent}")
    await turn(runner, "u", s.id, text("sign off job R-1000"), quiet=True)
    sess = await svc.get_session(app_name="ch17", user_id="u", session_id=s.id)
    call = next(p.function_call for e in sess.events for p in (e.content.parts if e.content and e.content.parts else [])
                if p.function_call and p.function_call.name == "adk_request_credential")
    cfg = call.args["authConfig"]
    oauth = cfg["exchangedAuthCredential"]["oauth2"]
    print("    paused: adk_request_credential; the person opens", oauth["authUri"].split("?")[0])
    callback = browser(oauth["authUri"], user, consent)   # ADK already put redirect_uri in it: never add it twice
    print("    callback:", re.sub(r"code=[^&]+", "code=<redacted>", callback)[:140])
    oauth["authResponseUri"] = callback
    oauth["redirectUri"] = idp.REDIRECT
    await turn(runner, "u", s.id, answer(call.id, call.name, cfg))
    sess = await svc.get_session(app_name="ch17", user_id="u", session_id=s.id)
    print("    state:", {k: v for k, v in sess.state.items()
                         if k in ("status", "signed_by", "signed_by_verified", "attempted_by")})


def main():
    if sys.argv[1] == "setup":
        idp.make_realm()
        print("  realm wrenfield: roles surveyor, call_handler; users surveyor7, handler1; client repairs-line "
              "(consent required, fullScopeAllowed false, no scope mappings yet)")
    elif sys.argv[1] == "scope":
        idp.add_role_scope()
        print("  scope mappings added: only surveyor and call_handler may reach repairs-line's tokens")
    else:
        asyncio.run(signoff(sys.argv[1], sys.argv[2]))


main()
