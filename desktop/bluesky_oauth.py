"""Official AT Protocol OAuth, restricted to Bluesky-hosted did:plc accounts.

The localhost client ID is explicitly the protocol's public *development*
exception. It is suitable for testing on Windows, not a substitute for a
production application metadata URL. Requests go straight to official Bluesky
hosts and PLC directory; no backend and no account password entry in our app.
"""
import base64
import hashlib
import hmac
import json
import re
import secrets
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlencode, urlsplit, urlunsplit

import requests
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from direct_publish import ConnectError, vault_put

_SCOPE = "atproto repo:app.bsky.feed.post?action=create blob:image/*"
_SCOPE_SET = set(_SCOPE.split())
_DID = re.compile(r"did:plc:[a-z2-7]{24}")
_HANDLE = re.compile(r"(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z](?:[a-z0-9-]{0,61}[a-z0-9])?")
_PDS_HOST = re.compile(r"(?:[a-z0-9-]+\.)+host\.bsky\.network")
_XRPC = {"/xrpc/com.atproto.repo.uploadBlob", "/xrpc/com.atproto.repo.createRecord"}
_TIMEOUT = (12, 150)


def _b64(value):
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _json64(value):
    return _b64(json.dumps(value, separators=(",", ":"), ensure_ascii=True).encode("ascii"))


def _provider_url(url, *, root=False, extra_hosts=False):
    """Reject userinfo, non-HTTPS, arbitrary hosts, ports, fragments and paths."""
    try:
        p = urlsplit(url)
        host = p.hostname
        valid_host = host == "bsky.social" or bool(_PDS_HOST.fullmatch(host or ""))
        if extra_hosts:
            valid_host = valid_host or host == "plc.directory"
        # Require canonical host spelling and no explicit port; authorization
        # server issuer is an HTTPS origin rather than an arbitrary URL.
        if (p.scheme != "https" or not valid_host or p.netloc != host or
                p.fragment or (root and (p.path not in ("", "/") or p.query))):
            raise ValueError()
        return p
    except (TypeError, ValueError):
        raise ConnectError("Unexpected Bluesky authorization or API address.") from None


def _origin(url):
    p = _provider_url(url, root=True)
    return "https://" + p.hostname


def _metadata(url, *, params=None):
    _provider_url(url, extra_hosts=True)
    try:
        r = requests.request("GET", url, params=params, timeout=(12, 25), allow_redirects=False)
        if r.status_code != 200:
            raise ConnectError("Bluesky account discovery was rejected. Check the handle and hosting provider.")
        d = r.json()
        if not isinstance(d, dict):
            raise ValueError()
        return d
    except (requests.RequestException, ValueError, TypeError):
        raise ConnectError("Could not verify the Bluesky account identity or authorization server.") from None


def discover(handle):
    """Resolve handle via the official entryway, independently check DID and PDS."""
    if not isinstance(handle, str):
        raise ConnectError("Enter a valid public Bluesky handle.")
    handle = handle.strip().lower().removeprefix("@")
    if len(handle) > 253 or not _HANDLE.fullmatch(handle):
        raise ConnectError("Enter your public Bluesky handle, such as name.bsky.social.")
    resolved = _metadata("https://bsky.social/xrpc/com.atproto.identity.resolveHandle",
                         params={"handle": handle})
    did = resolved.get("did")
    if not isinstance(did, str) or not _DID.fullmatch(did):
        raise ConnectError("Only Bluesky-hosted did:plc accounts are supported by this test release.")
    doc = _metadata("https://plc.directory/" + did)
    aliases = doc.get("alsoKnownAs")
    if doc.get("id") != did or not isinstance(aliases, list) or ("at://" + handle) not in aliases:
        raise ConnectError("The handle and DID identity do not match in both directions.")
    try:
        services = [s for s in doc.get("service", []) if s.get("id") in ("#atproto_pds", did + "#atproto_pds")
                    and s.get("type") == "AtprotoPersonalDataServer"]
        if len(services) != 1:
            raise ValueError()
        pds = _origin(services[0].get("serviceEndpoint"))
    except (AttributeError, TypeError, ValueError):
        raise ConnectError("The DID document has no single recognized Bluesky PDS.") from None
    resource = _metadata(pds + "/.well-known/oauth-protected-resource")
    auths = resource.get("authorization_servers")
    if not isinstance(auths, list) or len(auths) != 1:
        raise ConnectError("The PDS has no single authorization server.")
    issuer = _origin(auths[0])
    # Only the recognized Bluesky entryway or this exact PDS can authorize it.
    if issuer not in ("https://bsky.social", pds):
        raise ConnectError("The account uses an unsupported Bluesky authorization server.")
    if "resource" in resource and _origin(resource["resource"]) != pds:
        raise ConnectError("The resource metadata identifies a different PDS.")
    meta = _metadata(issuer + "/.well-known/oauth-authorization-server")
    if meta.get("issuer") != issuer or meta.get("authorization_response_iss_parameter_supported") is not True:
        raise ConnectError("Authorization server issuer verification failed.")
    checks = {
        "response_types_supported": ("code",),
        "grant_types_supported": ("authorization_code", "refresh_token"),
        "code_challenge_methods_supported": ("S256",),
        "token_endpoint_auth_methods_supported": ("none",),
        "dpop_signing_alg_values_supported": ("ES256",),
        "scopes_supported": ("atproto",),
    }
    for name, required in checks.items():
        values = meta.get(name)
        if not isinstance(values, list) or not all(v in values for v in required):
            raise ConnectError("The authorization server does not support the required Bluesky OAuth profile.")
    if meta.get("require_pushed_authorization_requests") is not True or meta.get("client_id_metadata_document_supported") is not True:
        raise ConnectError("The authorization server does not support public-client PAR OAuth.")
    endpoints = {}
    for name in ("authorization_endpoint", "token_endpoint", "pushed_authorization_request_endpoint"):
        url = meta.get(name)
        p = _provider_url(url)
        if ("https://" + p.hostname) != issuer or p.query or not p.path.startswith("/") or p.path == "/":
            raise ConnectError("OAuth metadata advertises an unexpected service endpoint.")
        endpoints[name] = url
    if len(set(endpoints.values())) != 3:
        raise ConnectError("OAuth metadata has conflicting endpoints.")
    return {"label": handle, "did": did, "pds": pds, "issuer": issuer, **endpoints}


def _proof(method, url, private, nonce=None, access=None):
    """Create an ES256 DPoP JWT (raw JOSE signature, not ECDSA DER)."""
    key = ec.derive_private_key(int(private, 16), ec.SECP256R1())
    p = key.public_key().public_numbers()
    public = {"kty": "EC", "crv": "P-256",
              "x": _b64(p.x.to_bytes(32, "big")), "y": _b64(p.y.to_bytes(32, "big"))}
    u = _provider_url(url)
    body = {"jti": secrets.token_urlsafe(24), "iat": int(time.time()), "htm": method.upper(),
            "htu": urlunsplit((u.scheme, u.netloc, u.path, "", ""))}
    if nonce:
        body["nonce"] = nonce
    if access:
        body["ath"] = _b64(hashlib.sha256(access.encode("ascii")).digest())
    signing = (_json64({"typ": "dpop+jwt", "alg": "ES256", "jwk": public}) + "." + _json64(body)).encode("ascii")
    r, s = decode_dss_signature(key.sign(signing, ec.ECDSA(hashes.SHA256())))
    return signing.decode("ascii") + "." + _b64(r.to_bytes(32, "big") + s.to_bytes(32, "big"))


def _nonce(headers):
    n = headers.get("DPoP-Nonce")
    if n is None:
        n = headers.get("dpop-nonce")
    if not isinstance(n, str) or not re.fullmatch(r"[\x21-\x7e]{1,2048}", n):
        return None
    return n


def _dpop_request(method, url, a, *, authorized=False, **kw):
    """Persist latest nonce in memory; retry only a definite nonce rejection."""
    p = _provider_url(url)
    space = "resource_nonce" if authorized else "auth_nonce"
    if authorized:
        if ("https://" + p.hostname) != a["pds"] or p.path not in _XRPC or p.query or method != "POST":
            raise ConnectError("Blocked unexpected Bluesky publishing endpoint.")
    else:
        if ("https://" + p.hostname) != a["issuer"] or url not in (
                a["pushed_authorization_request_endpoint"], a["token_endpoint"]):
            raise ConnectError("Blocked unexpected Bluesky OAuth endpoint.")
    extra = dict(kw.pop("headers", {}) or {})
    if any(str(k).lower() in ("authorization", "dpop", "host") for k in extra):
        raise ConnectError("Blocked conflicting Bluesky authorization headers.")
    # Never retry streams: current connector writes bytes or JSON only.
    if any(k not in ("data", "json") for k in kw) or (
            "data" in kw and not isinstance(kw["data"], (dict, bytes, str))):
        raise ConnectError("Unsupported Bluesky request body.")
    for attempt in range(2):
        used_nonce = a.get(space)
        token = a.get("access") if authorized else None
        headers = {**extra, "DPoP": _proof(method, url, a["dpop_key"], used_nonce, token)}
        if authorized:
            if not token:
                raise ConnectError("Reconnect Bluesky using browser authorization.")
            headers["Authorization"] = "DPoP " + token
        try:
            r = requests.request(method, url, headers=headers, timeout=_TIMEOUT,
                                 allow_redirects=False, **kw)
        except requests.RequestException:
            raise ConnectError("Bluesky request interrupted. Check the account before retrying.") from None
        received_nonce = _nonce(r.headers)
        if received_nonce:
            a[space] = received_nonce
        try:
            d = r.json()
        except ValueError:
            d = {}
        challenge = isinstance(d, dict) and d.get("error") == "use_dpop_nonce"
        # OAuth servers use 400; PDSs use 401. In both cases this is an
        # explicit auth rejection, not a retry after ambiguous publication.
        status = 401 if authorized else 400
        www = r.headers.get("WWW-Authenticate", "") if authorized else ""
        valid_www = bool(re.search(r'\bDPoP\b.*\berror="?use_dpop_nonce"?', www, flags=re.I))
        if (r.status_code == status and (challenge or valid_www) and received_nonce
                and received_nonce != used_nonce and attempt == 0):
            continue
        if not 200 <= r.status_code < 300:
            raise ConnectError(f"Bluesky authorization/API returned HTTP {r.status_code}. "
                               "Check granted permissions or reconnect.")
        if not received_nonce or not isinstance(d, dict) or not d:
            raise ConnectError("Bluesky response was incomplete; verify the intended account before retrying.")
        return d
    raise ConnectError("Bluesky nonce verification failed.")


def _validate_token(a, result):
    if not isinstance(result, dict) or result.get("sub") != a["did"] or result.get("token_type", "").lower() != "dpop":
        raise ConnectError("Bluesky returned authorization for a different identity or token type.")
    scope = result.get("scope")
    if not isinstance(scope, str) or not _SCOPE_SET.issubset(set(scope.split())):
        raise ConnectError("Bluesky did not grant all requested posting and image permissions.")
    access, refresh, expires = result.get("access_token"), result.get("refresh_token"), result.get("expires_in")
    if not all(isinstance(t, str) and re.fullmatch(r"[\x21-\x7e]{1,8192}", t) for t in (access, refresh)):
        raise ConnectError("Bluesky authorization tokens were incomplete.")
    if isinstance(expires, bool) or not isinstance(expires, (int, float)) or not 0 < expires <= 86400:
        raise ConnectError("Bluesky access token lifetime was invalid.")
    return dict(a, access=access, refresh=refresh, expires_at=time.time() + expires, scope=scope)


def _parse_callback(path, state, issuer):
    """Reject duplicate parameters and mix-up/CSRF attacks; never echo code."""
    try:
        u = urlsplit(path)
        if u.path != "/callback" or u.scheme or u.netloc or u.fragment or len(u.query) > 16384:
            return None
        q = parse_qs(u.query, keep_blank_values=True, max_num_fields=16)
        if any(len(vals) != 1 for vals in q.values()) or not hmac.compare_digest(q.get("state", [""])[0], state):
            return None
        if "error" in q:
            return {"error": True}
        code = q.get("code", [""])[0]
        if q.get("iss", [""])[0] != issuer or not re.fullmatch(r"[\x21-\x7e]{1,8192}", code):
            return None
        return {"code": code}
    except (TypeError, ValueError):
        return None


class _Loopback(HTTPServer):
    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(2)
        return sock, address


def connect(handle):
    """Open the official browser consent page and store only verified credentials."""
    identity = discover(handle)
    newkey = ec.generate_private_key(ec.SECP256R1())
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(48)
    received = {}

    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            host = f"127.0.0.1:{self.server.server_port}"
            data = _parse_callback(self.path, state, identity["issuer"]) if self.headers.get("Host") == host else None
            if not data or received:
                self.send_response(400)
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                return
            received.update(data)
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", "default-src 'none'")
            self.end_headers()
            self.wfile.write(b"Authorization returned to UploadBench. Return to the app to finish.")

    with _Loopback(("127.0.0.1", 0), Callback) as server:
        server.timeout = 1
        redirect = f"http://127.0.0.1:{server.server_port}/callback"
        # Per protocol localhost-development metadata exception. Declare
        # callback path without port (ports are explicitly ignored).
        client = "http://localhost/?" + urlencode({"redirect_uri": "http://127.0.0.1/callback", "scope": _SCOPE})
        a = dict(identity, mode="oauth", dpop_key=f"{newkey.private_numbers().private_value:064x}",
                 client_id=client, auth_nonce=None, resource_nonce=None)
        par = _dpop_request("POST", a["pushed_authorization_request_endpoint"], a, data={
            "client_id": client, "response_type": "code", "redirect_uri": redirect,
            "code_challenge": _b64(hashlib.sha256(verifier.encode("ascii")).digest()),
            "code_challenge_method": "S256", "state": state, "scope": _SCOPE, "login_hint": a["label"],
        })
        uri = par.get("request_uri")
        if not isinstance(uri, str) or not re.fullmatch(r"urn:[\x21-\x7e]{1,2048}", uri):
            raise ConnectError("Bluesky did not return a valid pushed authorization request.")
        authorize = a["authorization_endpoint"] + "?" + urlencode({"client_id": client, "request_uri": uri})
        if not webbrowser.open(authorize):
            raise ConnectError("Could not open official Bluesky browser authorization.")
        deadline = time.monotonic() + 180
        while not received and time.monotonic() < deadline:
            server.handle_request()
        if not received.get("code"):
            raise ConnectError("Bluesky authorization was canceled or expired.")
        result = _dpop_request("POST", a["token_endpoint"], a, data={
            "grant_type": "authorization_code", "client_id": client,
            "code": received["code"], "redirect_uri": redirect, "code_verifier": verifier
        })
    a = _validate_token(a, result)
    # Re-resolve after consent to detect changed identity, hosting, issuer or endpoints.
    confirmed = discover(identity["label"])
    if identity != confirmed:
        raise ConnectError("Bluesky account identity changed during authorization. Reconnect.")
    vault_put("Bluesky", a)
    return a["label"]


def refresh(a):
    """Refresh near expiration, preserving the DPoP key / nonce / subject."""
    if a.get("mode") != "oauth":
        raise ConnectError("Reconnect Bluesky using the official browser.")
    if a.get("access") and a.get("expires_at", 0) > time.time() + 90:
        return a
    result = _dpop_request("POST", a["token_endpoint"], a, data={
        "grant_type": "refresh_token", "client_id": a["client_id"], "refresh_token": a["refresh"]
    })
    updated = _validate_token(a, result)
    # Single-use rotated refresh tokens must be saved before publishing.
    vault_put("Bluesky", updated)
    return updated


def request(method, url, a, **kw):
    """Official DPoP-authorized PDS write. Available to the publishing adapter."""
    return _dpop_request(method.upper(), url, a, authorized=True, **kw)
