import unittest
from unittest.mock import patch

from scripts.system_info import collect_inventory, command_output


class InventoryTests(unittest.TestCase):
    def test_missing_command_returns_none(self):
        with patch("scripts.system_info.shutil.which", return_value=None):
            self.assertIsNone(command_output(["not-a-real-command"]))

    def test_inventory_contains_required_fields(self):
        with patch("scripts.system_info.command_output", return_value=None):
            inventory = collect_inventory()
        for field in ("captured_at_utc", "platform", "architecture", "python_version"):
            self.assertIn(field, inventory)
            self.assertTrue(inventory[field])
        self.assertNotIn("hostname", inventory)
        self.assertNotIn("environment", inventory)


if __name__ == "__main__":
    unittest.main()
