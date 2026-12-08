import hashlib
import hmac
import json
import os
import secrets
import time

import requests


def signed_json_request(session, base_url, path, payload):
    key = os.environ.get("DOOR_AUTHENTICATOR_API_KEY")
    if not key or len(key.encode("utf-8")) < 32:
        raise RuntimeError("Terminal authentication not configured")

    body = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    timestamp = str(int(time.time()))
    nonce = secrets.token_hex(16)
    content_type = "application/json"
    body_hash = hashlib.sha256(body).hexdigest()
    url = f"{base_url.rstrip('/')}{path}"
    prepared_request = session.prepare_request(
        requests.Request(
            "POST",
            url,
            data=body,
            headers={"Content-Type": content_type},
        )
    )
    cookie = prepared_request.headers.get("Cookie", "")
    message = "\n".join(
        ("POST", path, "", content_type, cookie, timestamp, nonce, body_hash)
    )
    signature = hmac.new(
        key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
    ).hexdigest()

    prepared_request.headers["X-Auth-Timestamp"] = timestamp
    prepared_request.headers["X-Auth-Nonce"] = nonce
    prepared_request.headers["X-Auth-Signature"] = signature
    return session.send(prepared_request)
