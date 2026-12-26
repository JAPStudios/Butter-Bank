import base64
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request

from column_client import (
    ColumnAPIError,
    ColumnClient,
    ColumnConfigurationError,
    _RejectRedirectHandler,
)


class _Response:
    def __init__(self, payload):
        self.payload = payload
        self.read_sizes = []

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size=-1):
        self.read_sizes.append(size)
        raw = self.payload if isinstance(self.payload, bytes) else json.dumps(
            self.payload
        ).encode("utf-8")
        return raw if size < 0 else raw[:size]


class ColumnClientTests(unittest.TestCase):
    def test_rejects_missing_key(self):
        with patch.dict("os.environ", {}, clear=True):
            with self.assertRaises(ColumnConfigurationError):
                ColumnClient()

    def test_rejects_unknown_key_prefix(self):
        with self.assertRaises(ColumnConfigurationError):
            ColumnClient("not-a-column-key")

    def test_basic_auth_uses_blank_username_and_key_as_password(self):
        client = ColumnClient("test_example")
        expected = base64.b64encode(b":test_example").decode("ascii")
        self.assertEqual(client._authorization_header(), "Basic " + expected)

    def test_rejects_absolute_or_network_path(self):
        client = ColumnClient("test_example")
        for path in ("https://api.column.com/entities", "//evil.example/path", "entities"):
            with self.subTest(path=path):
                with self.assertRaises(ValueError):
                    client.request("GET", path)

    def test_redirect_handler_rejects_external_redirect_without_following_it(self):
        handler = _RejectRedirectHandler()
        request = Request("https://api.column.com/entities")
        with self.assertRaises(HTTPError) as caught:
            handler.redirect_request(
                request,
                None,
                302,
                "Found",
                {},
                "https://attacker.example/collect",
            )
        self.assertEqual(caught.exception.code, 302)
        self.assertEqual(caught.exception.geturl(), "https://api.column.com/entities")

    @patch("column_client.build_opener")
    def test_sends_authenticated_get_and_parses_json(self, build_opener):
        opener = build_opener.return_value
        opener.open.return_value = _Response({"entities": []})
        client = ColumnClient("test_example")
        result = client.request("GET", "/entities?limit=1")
        self.assertEqual(result, {"entities": []})
        request = opener.open.call_args.args[0]
        self.assertIsInstance(build_opener.call_args.args[0], _RejectRedirectHandler)
        self.assertEqual(request.full_url, "https://api.column.com/entities?limit=1")
        self.assertEqual(request.get_header("Authorization"), client._authorization_header())
        self.assertEqual(opener.open.call_args.kwargs["timeout"], client.TIMEOUT_SECONDS)

    @patch("column_client.build_opener")
    def test_rejects_response_larger_than_configured_limit(self, build_opener):
        client = ColumnClient("test_example")
        response = _Response(b"x" * (client.MAX_RESPONSE_BYTES + 1))
        build_opener.return_value.open.return_value = response

        with self.assertRaisesRegex(
            ColumnAPIError, "response exceeds the permitted size"
        ) as caught:
            client.request("GET", "/entities?limit=1")

        self.assertIsNone(caught.exception.status)
        self.assertEqual(response.read_sizes, [client.MAX_RESPONSE_BYTES + 1])

    @patch("column_client.build_opener")
    def test_http_error_is_sanitized(self, build_opener):
        opener = build_opener.return_value
        opener.open.side_effect = HTTPError(
            "https://api.column.com/entities", 401, "Unauthorized", {}, None
        )
        client = ColumnClient("test_example")
        with self.assertRaises(ColumnAPIError) as caught:
            client.request("GET", "/entities?limit=1")
        self.assertEqual(caught.exception.status, 401)
        self.assertNotIn("Unauthorized", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
