import importlib.util
import tempfile
import unittest
from pathlib import Path

MODULE_PATH = Path(__file__).parents[1] / "configure.py"
SPEC = importlib.util.spec_from_file_location("configure", MODULE_PATH)
configure = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(configure)


class ConfigureTests(unittest.TestCase):
    def test_install_is_idempotent_and_remove_preserves_user_config(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "bindings.lua"
            path.write_text("-- mine\no.bind(\"SUPER + X\", nil, \"app\")\n", encoding="utf-8")
            configure.update(path, True)
            configure.update(path, True)
            installed = path.read_text(encoding="utf-8")
            self.assertEqual(installed.count(configure.START), 1)
            self.assertIn("SHIFT + mouse:272", installed)
            self.assertNotIn("SUPER + ALT + mouse:272", installed)
            configure.update(path, False)
            removed = path.read_text(encoding="utf-8")
            self.assertIn("SUPER + X", removed)
            self.assertNotIn(configure.START, removed)


if __name__ == "__main__":
    unittest.main()
