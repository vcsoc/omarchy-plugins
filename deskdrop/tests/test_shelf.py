import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app

class ShelfTests(unittest.TestCase):
    def test_long_clipboard_text_is_not_treated_as_filename(self):
        self.assertFalse(app.is_file('a'*10000))
        self.assertFalse(app.is_file('text\0with null'))
    def test_only_existing_files_are_openable(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'file.txt'; path.write_text('text')
            self.assertTrue(app.is_file(str(path)))
            self.assertFalse(app.is_file(directory))
