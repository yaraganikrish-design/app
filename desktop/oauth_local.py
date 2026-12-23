"""Short-lived local-only browser OAuth callback and provider HTTP utilities.

No remote callback, browser-cookie access, token paste, or callback logging.
Only localhost HTTP / explicitly configured TLS mapped to the IPv4 loopback.
"""
import base64
import hashlib
import hmac
import re
import secrets
import socket
import ssl
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlsplit

from direct_publish import ConnectError

def pkce():
    verifier = secrets.token_urlsafe(64)
    challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode("ascii")).digest()).decode("ascii").rstrip("=")
    return verifier, challenge

def _https_allowed(url, allowed_hosts):
    try:
        p = urlsplit(url)
        return (
            isinstance(url, str)
            and not any(c.isspace() or ord(c)<32 for c in url)
            and p.scheme == "https"
            and p.hostname in allowed_hosts
            and p.port in (None, 443)
            and not p.username and not p.password
            and not p.fragment
            and p.netloc in (p.hostname, p.hostname + ":443")
        )
    except (TypeError, ValueError):
        return False

def oauth_request(method, url, *, allowed_hosts, data=None, headers=None, params=None, auth=None, json=None):
    """JSON-only fixed-host HTTPS API request. Never follow redirects or emit sensitive remote errors."""
    import requests
    if method not in ("GET", "POST") or not _https_allowed(url, allowed_hosts):
        raise ConnectError("Unexpected authorization service address.")
    if auth and headers and any(k.lower() == "authorization" for k in headers):
        raise ConnectError("Conflicting authorization credentials.")
    try:
        response = requests.request(
            method, url, data=data, headers=dict(headers or {}), params=params, auth=auth,
            json=json, timeout=(12, 30), allow_redirects=False
        )
    except requests.RequestException:
        raise ConnectError("Authorization request interrupted. Try signing in again.") from None
    if not 200 <= response.status_code < 300:
        raise ConnectError(f"Authorization service returned HTTP {response.status_code}. Check the registered app and permissions.")
    try:
        result = response.json()
    except ValueError:
        raise ConnectError("Authorization service returned an unreadable response.") from None
    if not isinstance(result, dict) or "error" in result or "errors" in result:
        raise ConnectError("Authorization service rejected the request. Check the registered app and permissions.")
    return result

def _redirect_details(redirect_uri, tls_cert, tls_key):
    if redirect_uri is None:
        if tls_cert or tls_key:
            raise ConnectError("TLS callbacks require an exact registered HTTPS redirect URI.")
        return ("http", "127.0.0.1", 0, "/callback")
    try:
        p = urlsplit(redirect_uri)
        host = p.hostname
        port = p.port
        path = p.path or "/"
        if (p.scheme not in ("http", "https") or not host or p.username or p.password
                or p.query or p.fragment or not re.fullmatch(r"/[a-zA-Z0-9/._~-]*", path)
                or any(x in (".", "..") for x in path.split("/"))
                or not re.fullmatch(r"[a-zA-Z0-9.-]+", host)
                or p.netloc not in (host, host + ":" + str(port))
                or any(c.isspace() for c in redirect_uri)
                or port == 0):
            raise ValueError()
    except (TypeError, ValueError):
        raise ConnectError("Use the exact registered local callback URL without query or fragment.") from None
    if p.scheme == "http":
        if host not in ("127.0.0.1", "localhost") or tls_cert or tls_key:
            raise ConnectError("HTTP callbacks must use localhost or 127.0.0.1 only.")
    else:
        if not tls_cert or not tls_key:
            raise ConnectError("For HTTPS local testing, supply your own trusted local certificate and private key.")
        try:
            # The hostname must already map only to the local listener. We do not modify DNS,
            # hosts files, TLS verification, or Windows trust stores.
            resolved = {x[4][0] for x in socket.getaddrinfo(host, None, socket.AF_UNSPEC, socket.SOCK_STREAM)}
        except OSError:
            raise ConnectError("The registered HTTPS callback hostname must resolve to 127.0.0.1.") from None
        if resolved != {"127.0.0.1"}:
            raise ConnectError("The HTTPS callback hostname must map exclusively to 127.0.0.1.")
    return p.scheme, host, port or (443 if p.scheme == "https" else 80), path

class _LoopbackHTTP(HTTPServer):
    allow_reuse_address = False
    # A local port scan or partial HTTP request cannot indefinitely block the callback.
    def get_request(self):
        sock, addr = super().get_request()
        sock.settimeout(2.0)
        return sock, addr
    def handle_error(self, request, client_address):
        pass

class LocalOAuthCallback:
    """One-use state-bound localhost receiver; use only within a with-block.

    redirect_uri=None: random IPv4 port. Otherwise use exact registered callback.
    wait() returns query dict, with either authorization code or OAuth error.
    """
    def __init__(self, redirect_uri=None, tls_cert=None, tls_key=None, timeout=180):
        self._scheme, self._host, self._port, self._path = _redirect_details(redirect_uri, tls_cert, tls_key)
        self._requested = redirect_uri
        self._tls_cert = tls_cert
        self._tls_key = tls_key
        self.timeout = max(0.1, min(float(timeout), 600))
        self.state = secrets.token_urlsafe(32)
        self.redirect_uri = None
        self._server = None
        self._received = None

    def __enter__(self):
        if self._server is not None or self._received is not None:
            raise ConnectError("Start a new authorization session.")
        receiver = self
        class Callback(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.0"
            def log_message(self, *args):
                pass
            def _reply(self, status, text):
                body = text.encode("utf-8")
                try:
                    self.send_response(status)
                    self.send_header("Content-Type", "text/plain; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Referrer-Policy", "no-referrer")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.send_header("Connection", "close")
                    self.end_headers()
                    self.wfile.write(body)
                except OSError:
                    pass
            def do_GET(self):
                status, query = receiver._validate(self.path, self.headers.get_all("Host", []))
                if status != 200:
                    self._reply(status, "This request is not part of the current UploadBench authorization.")
                    return
                receiver._received = query
                if "error" in query:
                    self._reply(200, "Authorization was not granted. Return to UploadBench.")
                else:
                    self._reply(200, "Authorization response received. Return to UploadBench to confirm the account.")
        try:
            server = _LoopbackHTTP(("127.0.0.1", self._port), Callback)
            self._server = server
            if self._scheme == "https":
                context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
                context.minimum_version = ssl.TLSVersion.TLSv1_2
                context.load_cert_chain(self._tls_cert, self._tls_key)
                # Avoid blocking the listener indefinitely on incomplete TLS handshakes.
                server.socket = context.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
            self.redirect_uri = self._requested or f"http://127.0.0.1:{server.server_port}{self._path}"
            server.timeout = min(0.5, self.timeout)
        except (OSError, ValueError, ssl.SSLError):
            if self._server:
                self._server.server_close()
                self._server = None
            raise ConnectError("Cannot start the local callback. Check the port, local certificate, and callback URL.") from None
        return self
    def __exit__(self, *exc):
        if self._server:
            self._server.server_close()
            self._server = None

    def _validate(self, target, hosts):
        if self._received is not None or len(target)>16384:
            return 400, None
        try:
            parsed = urlsplit(target)
            expected = urlsplit(self.redirect_uri)
            if parsed.path != self._path:
                return 404, None
            if len(hosts)!=1 or hosts[0].lower() != expected.netloc.lower() or parsed.scheme or parsed.netloc or parsed.fragment:
                return 400, None
            q = parse_qs(parsed.query, keep_blank_values=True, max_num_fields=16)
            if any(len(v)!=1 for v in q.values()) or "state" not in q or not hmac.compare_digest(q["state"][0], self.state):
                return 400, None
            code = q.get("code", [""])[0]
            error = q.get("error", [""])[0]
            if bool(code)==bool(error) or (code and (len(code)>8192 or any(ord(c)<32 for c in code))):
                return 400, None
            return 200, {k:v[0] for k,v in q.items()}
        except (TypeError, ValueError):
            return 400, None

    def wait(self):
        if self._server is None:
            raise ConnectError("Local callback is not listening.")
        deadline = time.monotonic()+self.timeout
        while self._received is None and time.monotonic()<deadline:
            self._server.timeout = max(0.01, min(0.5, deadline-time.monotonic()))
            self._server.handle_request()
        if self._received is None:
            raise ConnectError("Authorization timed out. Try signing in again.")
        return dict(self._received)

    def open_and_wait(self, authorize_url, allowed_hosts=None):
        # Callers pass provider-generated URL and should restrict the host.
        hosts = allowed_hosts or {"www.linkedin.com", "www.pinterest.com", "www.facebook.com",
                                  "facebook.com", "threads.net", "www.threads.net", "threads.com",
                                  "www.threads.com", "mastodon.social"}
        if not _https_allowed(authorize_url, hosts):
            raise ConnectError("Unexpected browser authorization address.")
        if not webbrowser.open(authorize_url):
            raise ConnectError("Could not open your default browser.")
        return self.wait()

def authorization_code(query):
    """Do not expose OAuth error_description or callback URLs to user-interface logs."""
    if query.get("error") or not query.get("code"):
        raise ConnectError("Authorization was cancelled or not granted.")
    return query["code"]
