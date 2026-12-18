"""Lightweight stdlib HTTP JSON/form helper with timeouts and safe error parsing."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any


class IntegrationHTTPError(ValueError):
    def __init__(self, message: str, *, status_code: int | None = None, body: Any = None):
        super().__init__(message)
        self.status_code = status_code
        self.body = body


def http_request_json(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    json_body: dict[str, Any] | list[Any] | None = None,
    form_body: dict[str, Any] | None = None,
    query: dict[str, Any] | None = None,
    timeout: int = 20,
) -> tuple[int, dict[str, Any]]:
    """Perform an outbound HTTP request and return (status_code, parsed_json_dict)."""
    full_url = url
    if query:
        sep = "&" if "?" in full_url else "?"
        full_url = f"{full_url}{sep}{urllib.parse.urlencode(query)}"

    req_headers = {"Accept": "application/json", **(headers or {})}
    data: bytes | None = None
    if json_body is not None:
        data = json.dumps(json_body).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")
    elif form_body is not None:
        data = urllib.parse.urlencode(form_body).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/x-www-form-urlencoded")

    request = urllib.request.Request(
        full_url,
        data=data,
        method=method.upper(),
        headers=req_headers,
    )
    max_response_bytes = 2 * 1024 * 1024  # 2 MiB cap
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(max_response_bytes).decode("utf-8", errors="replace")
            status_code = getattr(response, "status", 200)
            parsed = _safe_parse_json(raw)
            return status_code, parsed
    except urllib.error.HTTPError as exc:
        raw = ""
        try:
            raw = exc.read(max_response_bytes).decode("utf-8", errors="replace")
        except Exception:
            pass
        parsed = _safe_parse_json(raw)
        raw_err = parsed.get("error")
        nested_err = raw_err.get("message") if isinstance(raw_err, dict) else raw_err
        detail = (
            parsed.get("message")
            or parsed.get("error_description")
            or parsed.get("statusMessage")
            or nested_err
            or raw[:240]
            or str(exc)
        )
        raise IntegrationHTTPError(
            f"HTTP {exc.code}: {detail}",
            status_code=exc.code,
            body=parsed,
        ) from exc
    except urllib.error.URLError as exc:
        raise IntegrationHTTPError(f"Network error: {exc.reason}") from exc


def _safe_parse_json(raw: str) -> dict[str, Any]:
    if not raw or not raw.strip():
        return {}
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
        return {"data": parsed}
    except ValueError:
        return {"raw": raw[:500]}
