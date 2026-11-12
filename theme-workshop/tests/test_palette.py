import sys,unittest,tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app

class PaletteTests(unittest.TestCase):
    def test_display_name_is_normalized_for_theme_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            (Path(directory)/'colors.toml').write_text('accent = "#123456"')
            with patch.object(app,'run',return_value=directory) as run:
                self.assertEqual(app.palette('Tokyo Night')['accent'],'#123456')
            run.assert_called_once_with('omarchy','theme','dir','tokyo-night')
