import copy
import json
import tempfile
import unittest
from pathlib import Path
from tools import navigator, registry
from tools.build import SITE, build

class NavigatorTests(unittest.TestCase):
    def test_intent_references(self):
        services = registry.load_registry(SITE)['services']
        data = navigator.load_intents(services)
        for field, value in [('primaryServices', ['missing']), ('workflow', ['gateway']), ('priority', -1), ('keywords', {'ko': ['']})]:
            with self.subTest(field=field), tempfile.TemporaryDirectory() as tmp:
                modified = copy.deepcopy(data)
                modified['intents'][0][field] = value
                p = Path(tmp) / 'intents.json'
                p.write_text(json.dumps(modified))
                with self.assertRaises(ValueError):
                    navigator.load_intents(services, p)

    def test_build_routes_and_precache(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist = Path(tmp) / 'dist'
            build(dist=dist, preview=True)
            worker = (dist / 'sw.js').read_text()
            for name in ('navigator.html', 'en/navigator.html', 'ja/navigator.html', 'navigator-data.js', 'navigator-engine.js', 'navigator.css', 'navigator.js'):
                self.assertTrue((dist / name).is_file())
                self.assertIn(json.dumps(name), worker)
            for name in ('navigator.html', 'en/navigator.html', 'ja/navigator.html'):
                self.assertIn('https://gateway-pr.moip.ai.kr/', (dist / name).read_text())
