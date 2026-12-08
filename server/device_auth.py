import hashlib
import hmac
import re
import threading
import time
from functools import wraps

from flask import current_app, request


MAX_CLOCK_SKEW_SECONDS = 300
_seen_nonces = {}
_nonce_lock = threading.Lock()


def request_signature(
    method, path, query, content_type, cookie, timestamp, nonce, body, key
):
    body_hash = hashlib.sha256(body).hexdigest()
    message = "\n".join(
        (
            method.upper(),
            path,
            query,
            content_type,
            cookie,
            timestamp,
            nonce,
            body_hash,
        )
    )
    return hmac.new(key, message.encode("utf-8"), hashlib.sha256).hexdigest()


def _consume_nonce(nonce, expires_at, now):
    with _nonce_lock:
        expired_nonces = [
            seen_nonce
            for seen_nonce, expiry in _seen_nonces.items()
            if expiry < now
        ]
        for seen_nonce in expired_nonces:
            del _seen_nonces[seen_nonce]

        if nonce in _seen_nonces:
            return False
        _seen_nonces[nonce] = expires_at
        return True


def require_terminal_signature(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        key = current_app.config.get("DOOR_AUTHENTICATOR_API_KEY")
        if not key or len(key.encode("utf-8")) < 32:
            return "Terminal authentication not configured", 503

        timestamp = request.headers.get("X-Auth-Timestamp", "")
        nonce = request.headers.get("X-Auth-Nonce", "")
        signature = request.headers.get("X-Auth-Signature", "")

        if not timestamp.isascii() or not timestamp.isdigit():
            return "Unauthorized", 401
        if not re.fullmatch(r"[a-f0-9]{32,64}", nonce):
            return "Unauthorized", 401
        if not re.fullmatch(r"[a-f0-9]{64}", signature):
            return "Unauthorized", 401

        request_time = int(timestamp)
        now = int(time.time())
        if abs(now - request_time) > MAX_CLOCK_SKEW_SECONDS:
            return "Unauthorized", 401

        body = request.get_data(cache=True)
        expected_signature = request_signature(
            request.method,
            request.path,
            request.query_string.decode("ascii"),
            request.headers.get("Content-Type", ""),
            request.headers.get("Cookie", ""),
            timestamp,
            nonce,
            body,
            key.encode("utf-8"),
        )
        if not hmac.compare_digest(expected_signature, signature):
            return "Unauthorized", 401

        if not _consume_nonce(
            nonce, request_time + MAX_CLOCK_SKEW_SECONDS, now
        ):
            return "Unauthorized", 401

        return view(*args, **kwargs)

    return wrapped
