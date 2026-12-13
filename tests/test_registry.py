import copy
import json
import re
import tempfile
import unittest
from html import escape
from pathlib import Path

from tools import pages, registry
from tools.build import PRODUCTION, SITE, build


class RegistryTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.root = Path(scratch.name)
        self.source = registry.load_registry(SITE)

    def validate(self, data):
        path = self.root / 'services.json'
        path.write_text(json.dumps(data), encoding='utf-8')
        return registry.load_registry(SITE, path)

    def test_invalid_fields_are_rejected_by_schema(self):
        for field, value in [
            ('stage', 'online'), ('access', 'private'), ('image', '../secret.png'),
            ('url', 'javascript:alert(1)'), ('title', {'ko': 'English missing'}),
        ]:
            with self.subTest(field=field):
                data = copy.deepcopy(self.source)
                data['services'][1][field] = value
                with self.assertRaisesRegex(ValueError, r'\$\.services\[1\]'):
                    self.validate(data)

    def test_duplicate_ids_and_equivalent_urls_are_rejected(self):
        data = copy.deepcopy(self.source)
        service = copy.deepcopy(data['services'][1])
        data['services'].append(service)
        with self.assertRaisesRegex(ValueError, 'Duplicate service ID'):
            self.validate(data)
        service['id'] = 'another-id'
        service['url'] = service['url'].rstrip('/')
        with self.assertRaisesRegex(ValueError, 'Duplicate service URL'):
            self.validate(data)

    def test_duplicate_json_keys_are_rejected(self):
        path = self.root / 'services.json'
        path.write_text('{"schemaVersion": 1, "schemaVersion": 1}', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'Duplicate JSON key'):
            registry.load_registry(SITE, path)

    def test_templates_escape_catalog_content_and_propagate_links(self):
        services = copy.deepcopy(self.source['services'])
        home = next(s for s in services if 'home' in s)
        home['title']['ko'] = '<strong>검토 & "인용"</strong>'
        home['url'] = 'https://example.org/?test=1&next=2'
        directory = next(s for s in services if s['id'] == 'quality')
        directory['url'] = 'https://example.org/diagnosis'
        rendered = dict(pages.render_pages(SITE, services, origin=PRODUCTION))
        for name in ('index.html', '404.html'):
            self.assertIn(escape(home['title']['ko']), rendered[name])
            self.assertIn(escape(home['url']), rendered[name])
        self.assertEqual(rendered['quality.html'].count(directory['url']), 2)

    def test_cards_omit_redundant_address_but_keep_links_and_audience(self):
        locales = pages.load_locales()
        services = self.source['services']
        from urllib.parse import urlsplit
        for lang, messages in locales.items():
            for kind in ('home', 'research', '404', 'directory'):
                entries = [s for s in services if (
                    'directory' in s if kind == 'directory' else
                    s['category'] == 'research' and 'home' not in s if kind == 'research' else
                    'home' in s)]
                self.assertTrue(entries)
                for service in entries:
                    with self.subTest(lang=lang, kind=kind, service=service['id']):
                        card = pages.render_card(service, lang, messages, kind)
                        url = escape(pages.service_url(service, lang))
                        self.assertIn(f'href="{url}"', card)
                        self.assertIn('aria-label=', card)
                        self.assertIn(escape(service['description'][lang]), card)
                        if kind == 'directory':
                            audience = escape(service['directory']['audience'][lang])
                            self.assertIn(f'<p class="muted">{audience}</p>', card)
                            self.assertIn('target="_blank" rel="noopener noreferrer"', card)
                        else:
                            self.assertNotIn('<p class="muted">', card)
                            host = urlsplit(service['url']).hostname
                            if host:
                                self.assertNotIn(f'>{escape(host)}<', card)

    def test_build_outputs_follow_the_catalog(self):
        dist = self.root / 'dist'
        build(dist=dist)
        services = self.source['services']
        self.assertEqual(self.source, json.loads((dist / 'api/services.json').read_text()))
        self.assertEqual((dist / 'services.md').read_bytes(), registry.SERVICE_DOC.read_bytes())
        for name, entries in [
            ('index.html', [s for s in services if 'home' in s]),
            ('quality.html', sorted((s for s in services if 'directory' in s), key=lambda s: s['stage'] != 'live')),
        ]:
            page = (dist / name).read_text()
            self.assertEqual(re.findall(r'data-service-id="([^"]+)"', page), [s['id'] for s in entries])
            self.assertNotIn('{{service:', page)
        status = (dist / 'status.html').read_text()
        for service in services:
            self.assertIn(f'href="{escape(service["url"])}"', status)
        worker = (dist / 'sw.js').read_text()
        for route in ('api/services.json', 'services.md', 'status.html'):
            self.assertIn(json.dumps(route), worker)
