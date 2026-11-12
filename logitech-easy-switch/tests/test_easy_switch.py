import importlib.util
from pathlib import Path
import tempfile
import unittest

MODULE_PATH = Path(__file__).parents[1] / "easy_switch.py"
SPEC = importlib.util.spec_from_file_location("easy_switch", MODULE_PATH)
easy_switch = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(easy_switch)

SHOW = """Solaar version 1.1.20

LIFT VERTICAL ERGONOMIC MOUSE
     Device path  : /dev/hidraw3
     USB id       : 046d:B031
     Kind         : mouse
     Model ID:      B03100000000
     Unit ID:       AAAAAAAA
        10: CHANGE HOST            {1814} V1
            Change Host        : 2:laptop
        11: HOSTS INFO             {1815} V2
            Host 0 (paired): desktop
            Host 1 (paired): laptop
            Host 2 (paired): work
     Battery: 95%, discharging.

MX Keys Mini
     Device path  : /dev/hidraw4
     USB id       : 046d:B369
     Kind         : keyboard
     Model ID:      B36900000000
     Unit ID:       BBBBBBBB
         9: CHANGE HOST            {1814} V2
            Change Host        : 1:laptop
        10: HOSTS INFO             {1815} V2
            Host 0 (paired): laptop
            Host 1 (paired): work
            Host 2 (paired): desktop
         0: Host Switch Channel 1     , default: Hostswitch Channel 1
     Battery: 75%, discharging.
"""


class EasySwitchTests(unittest.TestCase):
    def test_parse_and_match_hosts_by_name(self):
        devices = easy_switch.parse_devices(SHOW)
        keyboard = easy_switch.pick_device(devices, None, "keyboard")
        mouse = easy_switch.pick_device(devices, None, "mouse")
        state = easy_switch.build_state(keyboard, mouse)
        self.assertEqual(
            [(m["keyboardChannel"], m["mouseChannel"], m["host"]) for m in state["mappings"]],
            [(0, 1, "laptop"), (1, 2, "work"), (2, 0, "desktop")],
        )

    def test_managed_block_preserves_other_rules(self):
        state = easy_switch.build_state(
            easy_switch.pick_device(easy_switch.parse_devices(SHOW), None, "keyboard"),
            easy_switch.pick_device(easy_switch.parse_devices(SHOW), None, "mouse"),
        )
        original = "%YAML 1.3\n---\n- Feature: CROWN\n...\n"
        first = easy_switch.replace_managed_block(original, easy_switch.yaml_block(state))
        second = easy_switch.replace_managed_block(first, easy_switch.yaml_block(state))
        self.assertIn("Feature: CROWN", second)
        self.assertEqual(second.count(easy_switch.BEGIN_MARKER), 1)
        self.assertIn("TestBytes: [1, 2, 0, 0]", second)
        self.assertIn("Set: [AAAAAAAA, change-host, 1]", second)

    def test_remove_only_managed_configuration(self):
        old_config, old_state, old_rules = easy_switch.CONFIG_DIR, easy_switch.STATE_FILE, easy_switch.RULES_FILE
        try:
            with tempfile.TemporaryDirectory() as temp:
                easy_switch.CONFIG_DIR = Path(temp)
                easy_switch.STATE_FILE = Path(temp) / "easy-switch.json"
                easy_switch.RULES_FILE = Path(temp) / "rules.yaml"
                easy_switch.STATE_FILE.write_text("{}")
                easy_switch.RULES_FILE.write_text(
                    "keep\n" + easy_switch.BEGIN_MARKER + "\nmanaged\n" + easy_switch.END_MARKER + "\n"
                )
                result = easy_switch.remove_configuration()
                self.assertTrue(result["removed"])
                self.assertEqual(easy_switch.RULES_FILE.read_text(), "keep\n")
                self.assertFalse(easy_switch.STATE_FILE.exists())
        finally:
            easy_switch.CONFIG_DIR, easy_switch.STATE_FILE, easy_switch.RULES_FILE = old_config, old_state, old_rules


if __name__ == "__main__":
    unittest.main()
