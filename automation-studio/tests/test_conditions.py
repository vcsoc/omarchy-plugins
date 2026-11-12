import sys,unittest
from pathlib import Path
from unittest.mock import patch,MagicMock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app

class ConditionTests(unittest.TestCase):
    def test_no_power_supply_does_not_trigger_battery_actions(self):
        with patch.object(app,'run',return_value='[{"name":"eDP-1"}]'), patch.object(app.Path,'glob',return_value=[]):
            self.assertEqual(app.conditions(),[False,True,False,False])
    def test_external_display_and_ac_are_detected(self):
        supply=MagicMock(); supply.read_text.return_value='1\n'
        with patch.object(app,'run',return_value='[{"name":"eDP-1"},{"name":"DP-1"}]'), patch.object(app.Path,'glob',return_value=[supply]):
            self.assertEqual(app.conditions(),[True,False,False,True])
