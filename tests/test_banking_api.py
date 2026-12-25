import http.client
import json
import tempfile
import threading
import unittest

from banking_api import create_server
from banking_service import BankingService
from financial_ledger import FinancialLedger


class UnsupportedMethodConnectionTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.ledger = FinancialLedger(self.temp_dir.name + "/ledger.sqlite3")
        service = BankingService(self.ledger, lambda credential: "owner-1")
        self.server = create_server(service, port=0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.connection = http.client.HTTPConnection(
            "127.0.0.1", self.server.server_address[1], timeout=3
        )

    def tearDown(self):
        self.connection.close()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.ledger.close()
        self.temp_dir.cleanup()

    def test_get_with_body_is_rejected_and_connection_is_closed(self):
        self.connection.request(
            "GET",
            "/currencies",
            body=json.dumps({"unexpected": "body"}),
            headers={
                "Authorization": "Bearer test-credential",
                "Content-Type": "application/json",
            },
        )
        response = self.connection.getresponse()
        self.assertEqual(response.status, 400)
        self.assertEqual(response.getheader("Connection"), "close")
        response.read()

        self.connection.request(
            "GET",
            "/currencies",
            headers={"Authorization": "Bearer test-credential"},
        )
        next_response = self.connection.getresponse()
        self.assertEqual(next_response.status, 200)
        self.assertEqual(
            json.loads(next_response.read().decode("utf-8"))["currencies"][0]["code"],
            "JPY",
        )

    def test_duplicate_json_fields_are_rejected_without_opening_an_account(self):
        body = '{"currency_code":"USD","currency_code":"EUR"}'
        self.connection.request(
            "POST",
            "/accounts",
            body=body,
            headers={
                "Authorization": "Bearer test-credential",
                "Content-Type": "application/json",
            },
        )
        response = self.connection.getresponse()
        self.assertEqual(response.status, 400)
        self.assertEqual(json.loads(response.read().decode("utf-8")), {
            "error": "invalid_request"
        })
        self.assertEqual(self.ledger.accounts_for_owner("owner-1"), [])

    def test_self_transfer_is_rejected_as_invalid_request(self):
        account_id = self.ledger.create_account("owner-1", "USD")
        body = json.dumps({
            "source_account_id": account_id,
            "destination_account_id": account_id,
            "amount_minor": 1,
            "idempotency_key": "self-transfer",
        })
        self.connection.request(
            "POST",
            "/transfers",
            body=body,
            headers={
                "Authorization": "Bearer test-credential",
                "Content-Type": "application/json",
            },
        )
        response = self.connection.getresponse()
        self.assertEqual(response.status, 400)
        self.assertEqual(json.loads(response.read().decode("utf-8")), {
            "error": "invalid_request"
        })
        self.assertEqual(self.ledger.journal(account_id), [])

    def test_unsupported_methods_close_connection_before_unread_body_can_be_parsed(self):
        for method in ("PUT", "PATCH", "DELETE"):
            with self.subTest(method=method):
                self.connection.request(
                    method,
                    "/accounts",
                    body=json.dumps({"unread": "body"}),
                    headers={
                        "Authorization": "Bearer test-credential",
                        "Content-Type": "application/json",
                    },
                )
                response = self.connection.getresponse()
                self.assertEqual(response.status, 405)
                self.assertEqual(response.getheader("Connection"), "close")
                response.read()

                # The next request must use a fresh connection, not interpret
                # the unsupported method's unread body as an HTTP request line.
                self.connection.request(
                    "GET",
                    "/currencies",
                    headers={"Authorization": "Bearer test-credential"},
                )
                next_response = self.connection.getresponse()
                self.assertEqual(next_response.status, 200)
                self.assertEqual(
                    json.loads(next_response.read().decode("utf-8"))["currencies"][0]["code"],
                    "JPY",
                )


if __name__ == "__main__":
    unittest.main()
