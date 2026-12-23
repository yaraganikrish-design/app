"""Offline mocked OAuth + real local loopback callback tests. No social writes."""
import base64
import hashlib
import http.client
import json
import threading
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
import bluesky_oauth as oauth
from direct_publish import ConnectError

DID = "did:plc:" + "a"*24
HANDLE = "creator.bsky.social"
PDS = "https://mock.us-east.host.bsky.network"
ISS = "https://bsky.social"
ID = {"label": HANDLE, "did": DID, "pds": PDS, "issuer": ISS,
      "authorization_endpoint": ISS + "/oauth/authorize",
      "token_endpoint": ISS + "/oauth/token",
      "pushed_authorization_request_endpoint": ISS + "/oauth/par"}
META = {**{k: v for k, v in ID.items() if k.endswith("_endpoint")},
        "issuer": ISS, "authorization_response_iss_parameter_supported": True,
        "response_types_supported": ["code"],
        "grant_types_supported": ["authorization_code", "refresh_token"],
        "code_challenge_methods_supported": ["S256"],
        "token_endpoint_auth_methods_supported": ["none", "private_key_jwt"],
        "dpop_signing_alg_values_supported": ["ES256"],
        "scopes_supported": ["atproto", "transition:generic"],
        "require_pushed_authorization_requests": True,
        "client_id_metadata_document_supported": True}
DOC = {"id": DID, "alsoKnownAs": ["at://" + HANDLE],
       "service": [{"id": "#atproto_pds", "type": "AtprotoPersonalDataServer", "serviceEndpoint": PDS}]}
TOKEN = {"sub": DID, "token_type": "DPoP", "scope": oauth._SCOPE,
         "access_token": "access-value", "refresh_token": "refresh-value", "expires_in": 300}


def auth():
    return dict(ID, mode="oauth", dpop_key="1", client_id="http://localhost/?scope=atproto",
                access="old-access", refresh="old-refresh", auth_nonce=None, resource_nonce=None,
                expires_at=0)


def dec(s):
    return base64.urlsafe_b64decode(s + "=" * ((-len(s)) % 4))


class Response:
    def __init__(self, status, body, headers=None):
        self.status_code = status
        self._body = body
        self.headers = headers or {}

    def json(self):
        return self._body


class OAuthTests(unittest.TestCase):
    def test_discovery(self):
        with patch.object(oauth, "_metadata", side_effect=[
                {"did": DID}, DOC, {"resource": PDS, "authorization_servers": [ISS]}, META]) as m:
            self.assertEqual(oauth.discover(HANDLE), ID)
            self.assertEqual(m.call_args_list[0].args[0], ISS + "/xrpc/com.atproto.identity.resolveHandle")
            self.assertEqual(m.call_args_list[1].args[0], "https://plc.directory/" + DID)

    def test_discovery_reject_mismatch(self):
        with patch.object(oauth, "_metadata", side_effect=[
                {"did": DID}, dict(DOC, alsoKnownAs=["at://wrong.bsky.social"])]):
            with self.assertRaises(ConnectError):
                oauth.discover(HANDLE)

    def test_discovery_reject_invalid_did(self):
        with patch.object(oauth, "_metadata", return_value={"did": "did:web:example.com"}):
            with self.assertRaises(ConnectError):
                oauth.discover(HANDLE)

    def test_discovery_reject_malicious_pds(self):
        for endpoint in ("https://example.com/", "https://mock.host.bsky.network.evil.com",
                         "https://mock.host.bsky.network@evil.com", "http://mock.host.bsky.network",
                         "https://mock.host.bsky.network:443", PDS + "/api"):
            doc = dict(DOC, service=[dict(DOC["service"][0], serviceEndpoint=endpoint)])
            with self.subTest(endpoint=endpoint), patch.object(oauth, "_metadata", side_effect=[{"did": DID}, doc]):
                with self.assertRaises(ConnectError):
                    oauth.discover(HANDLE)

    def test_discovery_reject_unrelated_issuer(self):
        with patch.object(oauth, "_metadata", side_effect=[
                {"did": DID}, DOC, {"authorization_servers": ["https://unrelated.host.bsky.network"]}]):
            with self.assertRaises(ConnectError):
                oauth.discover(HANDLE)

    def test_metadata_rejects_cross_origin_endpoint(self):
        with patch.object(oauth, "_metadata", side_effect=[
                {"did": DID}, DOC, {"authorization_servers": [ISS]}, dict(META, token_endpoint=PDS + "/oauth/token")]):
            with self.assertRaises(ConnectError):
                oauth.discover(HANDLE)

    def test_callback_requires_state_issuer_single_code(self):
        def cb(**fields):
            return oauth._parse_callback("/callback?" + urlencode(fields, doseq=True), "secret", ISS)
        self.assertEqual(cb(state="secret", iss=ISS, code="code1"), {"code": "code1"})
        self.assertIsNone(cb(state="wrong", iss=ISS, code="code1"))
        self.assertIsNone(cb(state="secret", iss="https://bad.test", code="code1"))
        self.assertIsNone(cb(state="secret", iss=ISS, code=["one", "two"]))
        self.assertIsNone(cb(state="secret", code="code1"))
        self.assertEqual(cb(state="secret", error="access_denied"), {"error": True})

    def test_dpop_jwt_signature_ath_and_unique_jti(self):
        url = PDS + "/xrpc/com.atproto.repo.createRecord?not-in-proof=1"
        raw = oauth._proof("POST", url, "1", "nonce-1", "abc")
        head, body, sig = raw.split(".")
        jwk = json.loads(dec(head))["jwk"]
        claims = json.loads(dec(body))
        pub = ec.EllipticCurvePublicNumbers(int.from_bytes(dec(jwk["x"]), "big"), int.from_bytes(dec(jwk["y"]), "big"), ec.SECP256R1()).public_key()
        jose = dec(sig)
        self.assertEqual(len(jose), 64)
        pub.verify(encode_dss_signature(int.from_bytes(jose[:32], "big"), int.from_bytes(jose[32:], "big")),
                   (head + "." + body).encode(), ec.ECDSA(hashes.SHA256()))
        self.assertEqual(claims["htu"], url.split("?")[0])
        self.assertEqual(claims["ath"], oauth._b64(hashlib.sha256(b"abc").digest()))
        self.assertEqual(claims["nonce"], "nonce-1")
        self.assertEqual(claims["htm"], "POST")
        self.assertNotEqual(claims["jti"], json.loads(dec(oauth._proof("POST", url, "1").split(".")[1]))["jti"])
        self.assertNotIn("d", jwk)

    def test_nonce_challenge_retries_only_once(self):
        a = auth()
        r = [Response(400, {"error": "use_dpop_nonce"}, {"DPoP-Nonce": "n1"}),
             Response(200, {"request_uri": "urn:example:auth"}, {"DPoP-Nonce": "n2"})]
        with patch.object(oauth.requests, "request", side_effect=r) as req:
            result = oauth._dpop_request("POST", ID["pushed_authorization_request_endpoint"], a, data={})
            self.assertEqual(result["request_uri"], "urn:example:auth")
            self.assertEqual(req.call_count, 2)
            second = req.call_args_list[1].kwargs
            self.assertEqual(json.loads(dec(second["headers"]["DPoP"].split(".")[1]))["nonce"], "n1")
            self.assertFalse(second["allow_redirects"])
            self.assertEqual(a["auth_nonce"], "n2")

    def test_resource_nonce_challenge_retries_with_dpop(self):
        a = auth()
        endpoint = PDS + "/xrpc/com.atproto.repo.createRecord"
        r = [Response(401, {"error": "use_dpop_nonce"}, {"DPoP-Nonce": "n1"}),
             Response(200, {"uri": "at://post"}, {"DPoP-Nonce": "n2"})]
        with patch.object(oauth.requests, "request", side_effect=r) as req:
            self.assertEqual(oauth.request("POST", endpoint, a, json={"repo": DID})["uri"], "at://post")
            self.assertEqual(req.call_count, 2)
            self.assertEqual(req.call_args.kwargs["headers"]["Authorization"], "DPoP old-access")
            self.assertEqual(a["resource_nonce"], "n2")

    def test_never_retry_ambiguous_write(self):
        endpoint = PDS + "/xrpc/com.atproto.repo.createRecord"
        for status in (200, 400, 401, 429, 500, 302):
            response = Response(status, {"error": "other"} if status != 200 else {"uri": "at://post"})
            with self.subTest(status=status), patch.object(oauth.requests, "request", return_value=response) as req:
                with self.assertRaises(ConnectError):
                    oauth.request("POST", endpoint, auth(), json={})
                self.assertEqual(req.call_count, 1)

    def test_block_unexpected_routes_and_headers(self):
        for url in ("https://example.org/upload", ISS + "/xrpc/com.atproto.repo.createRecord",
                    PDS + "/xrpc/com.atproto.server.getSession", PDS + "/xrpc/com.atproto.repo.createRecord?query=1"):
            with self.subTest(url=url), patch.object(oauth.requests, "request") as req:
                with self.assertRaises(ConnectError):
                    oauth.request("POST", url, auth(), json={})
                req.assert_not_called()
        with self.assertRaises(ConnectError):
            oauth.request("POST", PDS + "/xrpc/com.atproto.repo.createRecord", auth(), headers={"authorization": "Bearer bad"})

    def test_scoped_subject_token_and_refresh(self):
        for change in ({"sub": "did:plc:"+"b"*24}, {"token_type": "Bearer"}, {"scope": "atproto"}, {"expires_in": -1}):
            with self.subTest(change=change), self.assertRaises(ConnectError):
                oauth._validate_token(auth(), dict(TOKEN, **change))
        with patch.object(oauth, "_dpop_request", return_value=TOKEN), patch.object(oauth, "vault_put") as save:
            a = oauth.refresh(auth())
            self.assertEqual(a["access"], TOKEN["access_token"])
            self.assertEqual(a["refresh"], TOKEN["refresh_token"])
            save.assert_called_once_with("Bluesky", a)
            self.assertGreater(a["expires_at"], time.time())
        with patch.object(oauth, "_dpop_request") as req:
            self.assertIs(oauth.refresh(a), a)
            req.assert_not_called()

    def test_connect_full_loopback_flow(self):
        """Mock network only; a real browser-redirect-shaped GET reaches our local server."""
        info = {}
        workers = []

        def mocked_dpop(method, url, a, **kw):
            if url == ID["pushed_authorization_request_endpoint"]:
                info.update(kw["data"])
                self.assertEqual(info["scope"], oauth._SCOPE)
                self.assertEqual(info["code_challenge_method"], "S256")
                self.assertIsNotNone(a["dpop_key"])
                return {"request_uri": "urn:ietf:params:oauth:request_uri:fixture"}
            data = kw["data"]
            self.assertEqual(data["code"], "test-code")
            self.assertEqual(oauth._b64(hashlib.sha256(data["code_verifier"].encode()).digest()), info["code_challenge"])
            return TOKEN

        def mocked_open(url):
            self.assertTrue(url.startswith(ID["authorization_endpoint"] + "?"))
            def caller():
                u = urlsplit(info["redirect_uri"])
                conn = http.client.HTTPConnection(u.hostname, u.port, timeout=5)
                conn.request("GET", u.path + "?" + urlencode({"code":"test-code", "state": info["state"], "iss": ISS}))
                result = conn.getresponse()
                info["status"] = result.status
                info["browser_message"] = result.read()
                conn.close()
            t = threading.Thread(target=caller, daemon=True)
            t.start(); workers.append(t)
            return True

        with patch.object(oauth, "discover", return_value=ID) as discovery, \
                patch.object(oauth, "_dpop_request", side_effect=mocked_dpop), \
                patch.object(oauth.webbrowser, "open", side_effect=mocked_open), \
                patch.object(oauth, "vault_put") as save:
            self.assertEqual(oauth.connect(HANDLE), HANDLE)
            for t in workers:
                t.join(5)
            self.assertEqual(info["status"], 200)
            self.assertNotIn(b"test-code", info["browser_message"])
            self.assertEqual(discovery.call_count, 2)
            saved = save.call_args.args[1]
            self.assertEqual(saved["mode"], "oauth")
            self.assertEqual(saved["did"], DID)
            self.assertEqual(saved["access"], "access-value")


if __name__ == "__main__":
    unittest.main()
