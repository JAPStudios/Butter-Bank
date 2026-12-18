import base64
import json
import unittest
from unittest.mock import patch

from column_client import ColumnAPIError, ColumnClient, ColumnConfigurationError


class _Response:
    def __init__(self, payload):
        self.payload = payload
    def __enter__(self):
        return self
    def __exit__(self, *args):
        return False
    def read(self):
        return json.dumps(self.payload).encode("utf-8")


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

    @patch("column_client.urlopen")
    def test_sends_authenticated_get_and_parses_json(self, urlopen):
        urlopen.return_value = _Response({"entities": []})
        client = ColumnClient("test_example")
        result = client.request("GET", "/entities?limit=1")
        self.assertEqual(result, {"entities": []})
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.column.com/entities?limit=1")
        self.assertEqual(request.get_header("Authorization"), client._authorization_header())
        self.assertEqual(urlopen.call_args.kwargs["timeout"], client.TIMEOUT_SECONDS)

    @patch("column_client.urlopen")
    def test_http_error_is_sanitized(self, urlopen):
        from urllib.error import HTTPError
        urlopen.side_effect = HTTPError(
            "https://api.column.com/entities", 401, "Unauthorized", {}, None
        )
        client = ColumnClient("test_example")
        with self.assertRaises(ColumnAPIError) as caught:
            client.request("GET", "/entities?limit=1")
        self.assertEqual(caught.exception.status, 401)
        self.assertNotIn("Unauthorized", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
