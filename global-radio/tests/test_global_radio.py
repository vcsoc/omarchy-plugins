import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest import mock

MODULE = Path(__file__).parents[1] / "global_radio.py"
SPEC = importlib.util.spec_from_file_location("global_radio", MODULE)
global_radio = importlib.util.module_from_spec(SPEC)
assert SPEC.loader
SPEC.loader.exec_module(global_radio)


class GlobalRadioTests(unittest.TestCase):
    def test_normalize_limits_and_converts_fields(self):
        station = global_radio.normalize(
            {
                "stationuuid": "abc",
                "name": "  Example   Radio \n",
                "url_resolved": "https://radio.example/stream",
                "countrycode": "us",
                "bitrate": "128",
                "geo_lat": "40.2",
                "geo_long": "-73.9",
            }
        )
        self.assertEqual(station["name"], "Example Radio")
        self.assertEqual(station["countryCode"], "US")
        self.assertEqual(station["bitrate"], 128)
        self.assertEqual(station["latitude"], 40.2)

    def test_private_stream_is_rejected(self):
        with mock.patch.object(global_radio.socket, "getaddrinfo", return_value=[(2, 1, 6, "", ("127.0.0.1", 80))]):
            with self.assertRaises(global_radio.RadioError):
                global_radio.validate_stream("http://example.test/radio")

    def test_selecting_station_resumes_playback_and_restores_mute(self):
        station = {"uuid": "station-1", "name": "One", "url": "https://example.test/one"}
        with mock.patch.object(global_radio, "validate_stream", return_value=station["url"]), \
             mock.patch.object(global_radio, "load_state", return_value={"volume": 55, "muted": True}), \
             mock.patch.object(global_radio, "start_player") as start_player, \
             mock.patch.object(global_radio, "mpv_command") as mpv_command, \
             mock.patch.object(global_radio, "save_station"), \
             mock.patch.object(global_radio, "api_get", side_effect=global_radio.RadioError("offline")):
            global_radio.play(station)
        start_player.assert_called_once_with(55)
        self.assertIn(mock.call(["set_property", "pause", False]), mpv_command.call_args_list)
        self.assertIn(mock.call(["set_property", "mute", True]), mpv_command.call_args_list)

    def test_geometry_capture_uses_coordinates_not_unstable_monitor_id(self):
        client = {"monitor": 0, "at": [3300, 361], "size": [1312, 867]}
        monitors = [
            {"id": 0, "name": "eDP-1", "x": -65, "y": 464, "width": 1920, "height": 1080},
            {"id": 1, "name": "HDMI-A-1", "x": 1919, "y": 0, "width": 3840, "height": 2160},
        ]
        selected = global_radio.monitor_for_client(client, monitors)
        self.assertIsNotNone(selected)
        self.assertEqual(selected["name"], "HDMI-A-1")

    def test_window_position_round_trip_preserves_radio_state(self):
        old_data, old_state = global_radio.DATA_DIR, global_radio.STATE_FILE
        try:
            with tempfile.TemporaryDirectory() as directory:
                global_radio.DATA_DIR = Path(directory)
                global_radio.STATE_FILE = Path(directory) / "state.json"
                global_radio.atomic_json(global_radio.STATE_FILE, {"favorites": [{"uuid": "one"}], "volume": 42})
                saved = global_radio.window_position({"screen": "HDMI-A-1", "x": 123, "y": 45})
                self.assertEqual(saved, {"screen": "HDMI-A-1", "x": 123, "y": 45})
                state = json.loads(global_radio.STATE_FILE.read_text())
                self.assertEqual(state["favorites"], [{"uuid": "one"}])
                self.assertEqual(state["volume"], 42)
        finally:
            global_radio.DATA_DIR, global_radio.STATE_FILE = old_data, old_state

    def test_favorites_toggle_without_destroying_history(self):
        old_data, old_state = global_radio.DATA_DIR, global_radio.STATE_FILE
        try:
            with tempfile.TemporaryDirectory() as directory:
                global_radio.DATA_DIR = Path(directory)
                global_radio.STATE_FILE = Path(directory) / "state.json"
                global_radio.atomic_json(global_radio.STATE_FILE, {"favorites": [], "history": [{"uuid": "old"}], "volume": 55})
                station = {"uuid": "station-1", "name": "One", "url": "https://example.test/one"}
                self.assertEqual(len(global_radio.favorites(station)), 1)
                self.assertEqual(global_radio.favorites(station), [])
                saved = json.loads(global_radio.STATE_FILE.read_text())
                self.assertEqual(saved["history"], [{"uuid": "old"}])
                self.assertEqual(saved["volume"], 55)
        finally:
            global_radio.DATA_DIR, global_radio.STATE_FILE = old_data, old_state


if __name__ == "__main__":
    unittest.main()
