import json
import shutil
import tempfile
import unittest
from pathlib import Path

from tools.build import PREVIEW, SITE, build
from tools import registry


class BuildTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)

    def test_review_metadata_and_production_isolation(self):
        production = self.root / 'production'
        preview = self.root / 'preview'
        build(dist=production)
        build(dist=preview, preview=True)
        for page in ('index.html', 'quality.html', 'status.html'):
            live_html = (production / page).read_text()
            review_html = (preview / page).read_text()
            self.assertNotIn('noindex', live_html)
            self.assertIn('content="noindex, nofollow"', review_html)
            if page != 'status.html':
                self.assertIn(PREVIEW, review_html)
            self.assertNotIn(PREVIEW, live_html)
        self.assertEqual(json.loads((preview / 'version.json').read_text())['environment'], 'preview')
        self.assertEqual(json.loads((production / 'version.json').read_text())['environment'], 'production')
        self.assertNotEqual((preview / 'sw.js').read_bytes(), (production / 'sw.js').read_bytes())

    def test_worker_revision_responds_to_asset_changes(self):
        site = self.root / 'site'
        dist = self.root / 'dist'
        shutil.copytree(SITE, site)
        build(site, dist)
        initial = (dist / 'sw.js').read_text()
        self.assertIn('"quality.html"', initial)
        self.assertIn('"images/ai-diagnosis-process.webp"', initial)
        build(site, dist)
        self.assertEqual(initial, (dist / 'sw.js').read_text())
        index = site / 'index.html'
        index.write_text(index.read_text() + '\n')
        build(site, dist)
        self.assertNotEqual(initial, (dist / 'sw.js').read_text())

    def test_missing_dynamic_card_asset_fails_build(self):
        site = self.root / 'site'
        shutil.copytree(SITE, site)
        (site / 'consultation.jpg').unlink()
        with self.assertRaisesRegex(ValueError, 'cases: missing service image consultation.jpg'):
            build(site, self.root / 'dist')

    def test_removed_routes_are_invalid_in_directory(self):
        site = self.root / 'site'
        shutil.copytree(SITE, site)
        quality = site / 'quality.html'
        quality.write_text(quality.read_text().replace('{{service:openmodel:url}}', 'https://moip.ai.kr/contest/'))
        with self.assertRaisesRegex(ValueError, 'quality.html → https://moip.ai.kr/contest/ missing'):
            build(site, self.root / 'dist')


if __name__ == '__main__':
    unittest.main()
