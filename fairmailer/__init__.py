from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union


class FairMailerError(Exception):
    def __init__(self, status: int, body: Mapping[str, Any], retry_after: Optional[int] = None) -> None:
        err = body.get("error") if isinstance(body, Mapping) else {}
        if not isinstance(err, Mapping):
            err = {}
        super().__init__(str(err.get("message") or "API request failed"))
        self.status = status
        self.code = err.get("code")
        self.request_id = err.get("request_id")
        self.retry_after = retry_after


def _normalize_body(body: Mapping[str, Any]) -> Dict[str, Any]:
    out = dict(body)
    atts = out.get("attachments")
    if isinstance(atts, list):
        norm = []
        for att in atts:
            if isinstance(att, Mapping) and isinstance(att.get("content"), (bytes, bytearray)):
                item = dict(att)
                item["content"] = base64.b64encode(bytes(att["content"])).decode("ascii")
                norm.append(item)
            else:
                norm.append(att)
        out["attachments"] = norm
    return out


class _Emails:
    def __init__(self, client: "FairMailer") -> None:
        self._c = client

    def send(self, body: Mapping[str, Any], *, idempotency_key: Optional[str] = None) -> Dict[str, Any]:
        return self._c.request("POST", "emails", _normalize_body(body), idempotency_key=idempotency_key)

    def send_batch(
        self, messages: Sequence[Mapping[str, Any]], *, idempotency_key: Optional[str] = None
    ) -> Dict[str, Any]:
        payload = [_normalize_body(m) for m in messages]
        return self._c.request("POST", "emails/batch", payload, idempotency_key=idempotency_key)

    def get(self, email_id: str) -> Dict[str, Any]:
        return self._c.request("GET", f"emails/{urllib.parse.quote(email_id, safe='')}")

    def list(
        self,
        *,
        after: Optional[str] = None,
        status: Optional[str] = None,
        to: Optional[str] = None,
        tag: Optional[str] = None,
    ) -> Dict[str, Any]:
        params = {k: v for k, v in (("after", after), ("status", status), ("to", to), ("tag", tag)) if v}
        qs = urllib.parse.urlencode(params)
        return self._c.request("GET", f"emails?{qs}" if qs else "emails")

    def events(self, email_id: str) -> Dict[str, Any]:
        return self._c.request("GET", f"emails/{urllib.parse.quote(email_id, safe='')}/events")


class _Templates:
    def __init__(self, client: "FairMailer") -> None:
        self._c = client

    def list(self) -> Dict[str, Any]:
        return self._c.request("GET", "templates")

    def get(self, template_id: str) -> Dict[str, Any]:
        return self._c.request("GET", f"templates/{urllib.parse.quote(template_id, safe='')}")

    def create(self, body: Mapping[str, Any]) -> Dict[str, Any]:
        return self._c.request("POST", "templates", dict(body))

    def update(self, template_id: str, body: Mapping[str, Any]) -> Dict[str, Any]:
        return self._c.request("PATCH", f"templates/{urllib.parse.quote(template_id, safe='')}", dict(body))

    def delete(self, template_id: str) -> Dict[str, Any]:
        return self._c.request("DELETE", f"templates/{urllib.parse.quote(template_id, safe='')}")


class _Suppressions:
    def __init__(self, client: "FairMailer") -> None:
        self._c = client

    def list(self) -> Dict[str, Any]:
        return self._c.request("GET", "suppressions")

    def add(self, email: str, *, reason: str = "manual") -> Dict[str, Any]:
        return self._c.request("POST", "suppressions", {"email": email, "reason": reason})

    def remove(self, email: str) -> Dict[str, Any]:
        return self._c.request("DELETE", f"suppressions/{urllib.parse.quote(email, safe='')}")


class _Domains:
    def __init__(self, client: "FairMailer") -> None:
        self._c = client

    def list(self) -> Dict[str, Any]:
        return self._c.request("GET", "domains")

    def add(self, name: str) -> Dict[str, Any]:
        return self._c.request("POST", "domains", {"name": name})

    def verify(self, name: str) -> Dict[str, Any]:
        return self._c.request("POST", f"domains/{urllib.parse.quote(name, safe='')}/verify", {})

    def delete(self, name: str) -> Dict[str, Any]:
        return self._c.request("DELETE", f"domains/{urllib.parse.quote(name, safe='')}")


class FairMailer:
    def __init__(
        self,
        api_key: Optional[str] = None,
        origin: Optional[str] = None,
        *,
        timeout: float = 10.0,
    ) -> None:
        self.api_key = api_key or os.environ.get("FAIRMAILER_API_KEY") or os.environ.get("EMAIL_KEY") or ""
        raw_origin = origin or os.environ.get("FAIRMAILER_API") or os.environ.get("EMAIL_API") or "https://fairmailer.com"
        if not self.api_key or not raw_origin:
            raise ValueError("Set FAIRMAILER_API_KEY or pass api_key to FairMailer()")
        self.origin = raw_origin.rstrip("/")
        self.timeout = timeout
        self.emails = _Emails(self)
        self.templates = _Templates(self)
        self.suppressions = _Suppressions(self)
        self.domains = _Domains(self)

    def usage(self) -> Dict[str, Any]:
        return self.request("GET", "usage")

    def request(
        self,
        method: str,
        path: str,
        body: Optional[Union[Dict[str, Any], List[Dict[str, Any]]]] = None,
        *,
        idempotency_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        idem = idempotency_key or str(uuid.uuid4())
        url = f"{self.origin}/v1/{path.lstrip('/')}"
        raw_body = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
            "User-Agent": "fairmailer-python/0.2.0",
        }
        if method.upper() == "POST":
            headers["Idempotency-Key"] = idem

        for attempt in range(3):
            req = urllib.request.Request(url, data=raw_body, headers=headers, method=method.upper())
            try:
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    return json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as e:
                text = e.read().decode("utf-8", errors="replace")
                try:
                    parsed = json.loads(text)
                except Exception:
                    parsed = {"error": {"message": text or f"HTTP {e.code}"}}
                ra_hdr = e.headers.get("Retry-After") if e.headers else None
                retry_after = int(ra_hdr) if ra_hdr and ra_hdr.isdigit() else None
                err = FairMailerError(e.code, parsed, retry_after=retry_after)
                retryable = e.code >= 500 or (e.code == 429 and retry_after is not None and retry_after <= 5)
                if attempt == 2 or not retryable:
                    raise err from None
                wait = float(retry_after) if retry_after else 0.2 * (2 ** attempt)
                time.sleep(wait)
            except urllib.error.URLError:
                if attempt == 2:
                    raise
                time.sleep(0.2 * (2 ** attempt))
        raise RuntimeError("Request retries exhausted")


def verify_webhook(
    secret: str,
    headers: Mapping[str, str],
    body: Union[str, bytes],
    *,
    now_ts: Optional[int] = None,
) -> bool:
    norm = {k.lower(): v for k, v in headers.items()}
    msg_id = norm.get("webhook-id", "")
    ts_str = norm.get("webhook-timestamp", "")
    sig = norm.get("webhook-signature", "")
    if not msg_id or not ts_str.isdigit():
        return False
    current = int(time.time()) if now_ts is None else int(now_ts)
    if abs(current - int(ts_str)) > 300:
        return False
    raw = body.encode("utf-8") if isinstance(body, str) else body
    expected = hmac.new(
        secret.encode("utf-8"),
        f"{msg_id}.{ts_str}.".encode("utf-8") + raw,
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, sig)


__all__ = ["FairMailer", "FairMailerError", "verify_webhook"]
