import json
import unittest
from pathlib import Path


class WixProjectConfigurationTests(unittest.TestCase):
    def test_project_targets_the_butter_bank_site(self):
        config_path = Path(__file__).resolve().parents[1] / "wix.config.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        self.assertEqual(config["siteId"], "ce29091d-3fe0-438f-8491-6adde9826b2b")
        self.assertEqual(set(config), {"siteId", "uiVersion"})
        self.assertTrue(config.get("uiVersion"))
        self.assertRegex(str(config["uiVersion"]), r"^\\d+$")


if __name__ == "__main__":
    unittest.main()
