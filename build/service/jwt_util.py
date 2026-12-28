"""
jwt_util.py
Lightweight, hand-rolled JWT-style token helper for ForgeRoot's internal
API. Written in-house instead of pulling in a third-party JWT library so
the service has no extra runtime dependency beyond Flask.

Supports two signing modes:
  - HS256 : normal signed tokens, used for every real login.
  - none  : an unsigned "QA passthrough" mode that was added early in
            development so integration tests didn't need to manage real
            secrets. It was meant to be stripped out before the service
            was ever exposed beyond localhost.

NOTE (eng): the `none` path should have been removed before this went
past the dev sprint. Tracked as FORGE-118, still open.
"""
import base64
import hashlib
import hmac
import json
import time


def _b64url_encode(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _b64url_decode(data: str) -> bytes:
    padding = "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data + padding)


def encode(payload: dict, secret: str, alg: str = "HS256") -> str:
    header = {"alg": alg, "typ": "JWT"}
    header_b64 = _b64url_encode(json.dumps(header, separators=(",", ":")).encode())
    payload_b64 = _b64url_encode(json.dumps(payload, separators=(",", ":")).encode())
    signing_input = f"{header_b64}.{payload_b64}".encode()

    if alg == "HS256":
        sig = hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
        sig_b64 = _b64url_encode(sig)
    elif alg == "none":
        sig_b64 = ""
    else:
        raise ValueError(f"unsupported alg: {alg}")

    return f"{header_b64}.{payload_b64}.{sig_b64}"


def decode(token: str, secret: str):
    """
    Returns the payload dict if the token is structurally valid and
    (for HS256) correctly signed. Returns None otherwise.
    """
    try:
        header_b64, payload_b64, sig_b64 = token.split(".")
        header = json.loads(_b64url_decode(header_b64))
        payload = json.loads(_b64url_decode(payload_b64))
    except Exception:
        return None

    alg = header.get("alg")

    if alg == "none":
        # Dev/QA passthrough: trust the payload as-is, no signature check.
        pass
    elif alg == "HS256":
        signing_input = f"{header_b64}.{payload_b64}".encode()
        expected_sig = hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
        try:
            provided_sig = _b64url_decode(sig_b64)
        except Exception:
            return None
        if not hmac.compare_digest(expected_sig, provided_sig):
            return None
    else:
        return None

    exp = payload.get("exp")
    if exp is not None and time.time() > exp:
        return None

    return payload
