import sys
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import app


class GalleryTests(unittest.TestCase):
    def test_css_rejects_non_hex_color_values(self):
        for value in ('red; } * { color: red',{},None,'#12345g'):
            self.assertEqual(app.safe_color(value,'#111111'),'#111111')
        self.assertEqual(app.safe_color('#Ab12FF','#111111'),'#Ab12FF')
    def test_theme_names_are_not_interpolated_into_css(self):
        ident,css=app.css_for_theme({'name':'bad } * {','colors':{'accent':'red; }'}})
        self.assertNotIn('bad',css)
        self.assertNotIn('red;',css)
        self.assertTrue(ident.startswith('tw-'))
    def test_user_palette_overlays_stock_colors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); stock=root/'themes/demo'; stock.mkdir(parents=True)
            (stock/'colors.toml').write_text('background = "#112233"\naccent = "#ffffff"')
            user=root/'user'; user.mkdir(); (user/'colors.toml').write_text('accent = "#778899"')
            with patch.object(app,'theme_directory',return_value=user),patch.dict(app.os.environ,{'OMARCHY_PATH':str(root)}):
                colors=app.palette('Demo')
            self.assertEqual(colors,{'background':'#112233','accent':'#778899'})
    def test_preview_prefers_user_and_finds_stock_background(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp); stock=root/'themes/demo'; (stock/'backgrounds').mkdir(parents=True)
            (stock/'backgrounds/a.jpg').write_bytes(b'')
            user=root/'user'; user.mkdir(); (user/'preview.png').write_bytes(b'')
            with patch.object(app,'theme_directory',return_value=user),patch.dict(app.os.environ,{'OMARCHY_PATH':str(root),'XDG_CONFIG_HOME':str(root/'config')}):
                preview,backgrounds=app.preview_assets('Demo')
            self.assertEqual(preview,user/'preview.png')
            self.assertEqual(backgrounds,[stock/'backgrounds/a.jpg'])

if __name__=='__main__': unittest.main()
