import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.build import SITE, build
from tools.pages import ROOT, load_locales, route


class LocaleTests(unittest.TestCase):
    def test_incomplete_translation_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / 'locales'
            shutil.copytree(ROOT / 'locales', path)
            japanese = path / 'ja.json'
            messages = json.loads(japanese.read_text())
            del messages['search']
            japanese.write_text(json.dumps(messages), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'ja: missing locale keys.*search'):
                load_locales(path)

    def test_localized_pages_have_matching_routes_translations_and_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            build(SITE, Path(tmp))
            for locale, title in [('ko', '심사사례 관리 시스템'), ('en', 'Case Management'),
                                  ('ja', '審査事例管理システム')]:
                quality = (Path(tmp) / route('quality', locale).lstrip('/')).read_text()
                self.assertIn(f'<html lang="{locale}">', quality)
                self.assertIn(title, quality)
                self.assertIn(f'href="{route("status", locale)}"', quality)
                self.assertIn(f'rel="canonical" href="https://moip.ai.kr{route("quality", locale)}"', quality)
                self.assertNotIn('{{', quality)
