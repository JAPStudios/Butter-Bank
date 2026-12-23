import http.client
import json
import tempfile
import threading
import unittest
from datetime import date
from pathlib import Path

import dashboard_api
from financial_ledger import FinancialLedger


class DashboardServerBindingTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.db_path = str(Path(self.temp_dir.name) / "ledger.sqlite3")

    def test_server_accepts_ipv4_loopback(self):
        server = dashboard_api.create_server(self.db_path, port=0)
        try:
            self.assertEqual(server.server_address[0], "127.0.0.1")
        finally:
            server.server_close()

    def test_server_rejects_non_loopback_hosts(self):
        for host in ("0.0.0.0", "192.0.2.1", "::1"):
            with self.subTest(host=host):
                with self.assertRaises(ValueError):
                    dashboard_api.create_server(self.db_path, host=host, port=0)


class DashboardRequestValidationTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.db_path = str(Path(self.temp_dir.name) / "ledger.sqlite3")
        ledger = FinancialLedger(self.db_path)
        try:
            dashboard_api.seed_demo(ledger, self.db_path, today=date(2026, 12, 22))
        finally:
            ledger.close()
        self.server = dashboard_api.create_server(self.db_path, port=0)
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

    def test_money_action_rejects_simple_text_plain_request(self):
        self.connection.request(
            "POST",
            "/api/transfer",
            body=json.dumps({"from": "checking", "to": "savings", "amount_minor": 1000}),
            headers={"Content-Type": "text/plain"},
        )
        response = self.connection.getresponse()
        self.assertEqual(response.status, 400)
        self.assertEqual(json.loads(response.read().decode("utf-8")), {
            "error": "invalid_request"
        })


if __name__ == "__main__":
    unittest.main()
