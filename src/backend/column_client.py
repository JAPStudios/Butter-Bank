"""Authenticated HTTP client for Column's banking API.

Credentials are read from COLUMN_API_KEY at runtime and are never stored in
source control. Use a Column Sandbox key (test_...) until the integration has
been reviewed and approved for production.
"""
from __future__ import annotations

import base64
import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


class ColumnConfigurationError(RuntimeError):
    """Column credentials or configuration are missing or invalid."""


class ColumnAPIError(RuntimeError):
    """A sanitized Column API failure."""

    def __init__(self, status: int | None, message: str):
        self.status = status
        super().__init__(message)


class _RejectRedirectHandler(HTTPRedirectHandler):
    """Reject redirects so authenticated requests cannot forward credentials."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise HTTPError(req.full_url, code, msg, headers, fp)


class ColumnClient:
    """Small standard-library client for Column's HTTPS API."""

    BASE_URL = "https://api.column.com"
    TIMEOUT_SECONDS = 20
    MAX_RESPONSE_BYTES = 1024 * 1024

    def __init__(self, api_key: str | None = None):
        key = api_key if api_key is not None else os.environ.get("COLUMN_API_KEY")
        if not isinstance(key, str) or not key.strip():
            raise ColumnConfigurationError(
                "COLUMN_API_KEY is not configured in the runtime environment"
            )
        key = key.strip()
        if not (key.startswith("test_") or key.startswith("live_")):
            raise ColumnConfigurationError(
                "Column API key must be a test_ or live_ key"
            )
        self._api_key = key

    def _authorization_header(self) -> str:
        token = base64.b64encode((":" + self._api_key).encode("utf-8")).decode("ascii")
        return "Basic " + token

    def request(self, method: str, path: str, payload: dict | None = None,
                idempotency_key: str | None = None) -> dict:
        """Send one authenticated request to a relative Column API path."""
        if not isinstance(method, str) or method.upper() not in {
            "GET", "POST", "PUT", "PATCH", "DELETE"
        }:
            raise ValueError("Unsupported HTTP method")
        if not isinstance(path, str) or not path.startswith("/") or path.startswith("//"):
            raise ValueError("Column path must begin with one slash and omit /api")
        parsed = urlsplit(path)
        if parsed.scheme or parsed.netloc or parsed.fragment or "\\" in path:
            raise ValueError("Column path must be a relative API path")
        if payload is not None and not isinstance(payload, dict):
            raise ValueError("JSON payload must be an object")
        if idempotency_key is not None and (
            not isinstance(idempotency_key, str) or not idempotency_key.strip()
        ):
            raise ValueError("Idempotency key must be a non-empty string")

        headers = {
            "Authorization": self._authorization_header(),
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        if idempotency_key:
            headers["Idempotency-Key"] = idempotency_key.strip()

        body = None if payload is None else json.dumps(
            payload, separators=(",", ":"), ensure_ascii=False
        ).encode("utf-8")
        request = Request(
            self.BASE_URL + path,
            data=body,
            headers=headers,
            method=method.upper(),
        )

        try:
            opener = build_opener(_RejectRedirectHandler())
            with opener.open(request, timeout=self.TIMEOUT_SECONDS) as response:
                raw = response.read(self.MAX_RESPONSE_BYTES + 1)
            if len(raw) > self.MAX_RESPONSE_BYTES:
                raise ColumnAPIError(
                    None, "Column API response exceeds the permitted size"
                )
        except HTTPError as exc:
            # Do not include response bodies: they may contain financial data.
            raise ColumnAPIError(exc.code, f"Column API returned HTTP {exc.code}") from None
        except (URLError, TimeoutError, OSError):
            raise ColumnAPIError(None, "Column API request failed") from None

        if not raw:
            return {}
        try:
            result = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ColumnAPIError(None, "Column API returned an invalid JSON response") from None
        if not isinstance(result, dict):
            raise ColumnAPIError(None, "Column API returned an unexpected response")
        return result
