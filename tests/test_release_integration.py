import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from tools.build import build
from tools import audit_release
from tools.verify_preview import read_remote

class ReleaseIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root = Path(cls.tmp.name) / "preview"
        build(dist=cls.root, preview=True)

    def test_publication_audit(self):
        audit_release.api(self.root)
        audit_release.cross_references(self.root)
        audit_release.internal_links(self.root)
        audit_release.precache(self.root)
        audit_release.static_safety(self.root)

    def test_complete_determinism(self):
        other = Path(self.tmp.name) / "repeat"
        build(dist=other, preview=True)
        self.assertEqual(audit_release.files(self.root), audit_release.files(other))

    def test_manifest_rejects_missing_entry(self):
        path = self.root / "api/v1/manifest.json"
        original = path.read_bytes()
        try:
            value = json.loads(original)
            value["data"]["entries"].pop()
            path.write_text(json.dumps(value))
            with self.assertRaises(ValueError):
                audit_release.api(self.root)
        finally:
            path.write_bytes(original)

    def test_precache_rejects_dynamic_observations(self):
        path = self.root / "sw.js"
        original = path.read_bytes()
        try:
            path.write_text(original.decode().replace('const PRECACHE_FILES = [', 'const PRECACHE_FILES = ["monitoring/latest.json",'))
            with self.assertRaises(ValueError):
                audit_release.precache(self.root)
        finally:
            path.write_bytes(original)

    def test_release_state_and_service_links(self):
        for prefix in ("", "en/", "ja/"):
            page = (self.root / (prefix + "index.html")).read_text()
            self.assertIn("Release Candidate", page)
            self.assertIn("Integrated Intelligence Platform", page)
            self.assertIn("v1.0.0", page)
            reader = (self.root / (prefix + "knowledge/architecture/index.html")).read_text()
            self.assertIn('class="k-related-services"', reader)
            self.assertIn('href="/api/v1/services/gateway.json"', reader)

    def test_preview_reader_limits_bytes_and_redirects(self):
        from unittest.mock import MagicMock
        response = MagicMock()
        response.__enter__.return_value = response
        response.status = 200
        response.geturl.return_value = "https://gateway-pr.moip.ai.kr/index.html?gateway_verify=x"
        response.read.return_value = b"1234"
        with patch("tools.verify_preview.OPENER.open", return_value=response):
            with self.assertRaises(ValueError):
                read_remote("index.html", "x", 3)
            response.read.assert_called_once_with(4)
        from tools.verify_preview import NoRedirect
        with self.assertRaises(ValueError):
            NoRedirect().redirect_request(None, None, 302, "", {}, "https://example.com")

    def test_schema_mapping_and_duplicate_json_rejection(self):
        schemas = {"/api/v1/schemas/" + name + ".json": spec for name, spec in audit_release.contracts().items()}
        self.assertEqual(audit_release.expected_schema("/api/v1/services/gateway.json", schemas), "/api/v1/schemas/service.json")
        with self.assertRaises(ValueError):
            audit_release.expected_schema("/api/v1/unregistered.json", schemas)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            for text in ('{"a":1,"a":2}', '{"a":NaN}'):
                (path / "x.json").write_text(text)
                with self.assertRaises(ValueError):
                    audit_release.read(path, "x.json")

    def test_static_safety_negative_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            page = root / "index.html"
            base = '<html lang="ko"><a href="#main">Skip</a><main id="main"><h1>Title</h1>{}</main></html>'
            page.write_text(base.format('<img src="/x.png" alt="">'))
            audit_release.static_safety(root)
            for item in ('<img src="/x.png">', '<button onclick="test()">Run</button>',
                         '<a href="java&#x09;script:test()">Link</a>',
                         '<script src="//example.com/x.js"></script>', '<iframe src="/x"></iframe>'):
                with self.subTest(item=item):
                    page.write_text(base.format(item))
                    with self.assertRaises(ValueError):
                        audit_release.static_safety(root)
            page.write_text(base.format(""))
            (root / "example.json").write_text(json.dumps({"fixture": "gh" + "p_" + "x"*36}))
            with self.assertRaises(ValueError):
                audit_release.static_safety(root)
