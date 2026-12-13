import json
import shutil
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
        version = (Path(__file__).resolve().parents[1] / "VERSION").read_text(encoding="utf-8").strip()
        self.assertEqual(audit_release.read(self.root, "version.json")["version"], version)
        for prefix in ("", "en/", "ja/"):
            page = (self.root / (prefix + "index.html")).read_text()
            self.assertIn("Release Candidate", page)
            self.assertIn("Integrated Intelligence Platform", page)
            self.assertIn(f'href="/version.json">v{version}</a>', page)
            reader = (self.root / (prefix + "knowledge/architecture/index.html")).read_text()
            self.assertIn('class="k-related-services"', reader)
            self.assertIn('href="/api/v1/services/gateway.json"', reader)

    def test_later_contract_updates_and_additions(self):
        with tempfile.TemporaryDirectory() as tmp:
            candidate = Path(tmp) / "candidate"
            shutil.copytree(self.root, candidate)
            def modify(path, mutate):
                file = candidate / path.lstrip("/")
                data = json.loads(file.read_text(encoding="utf-8"))
                mutate(data)
                file.write_text(json.dumps(data), encoding="utf-8")
            # Compare the compatibility layer independently: full manifest and
            # cross-reference verification is tested by test_publication_audit.
            modify("version.json", lambda x: x.update(version="1.0.1"))
            modify("api/v1/services/gateway.json", lambda x: x["data"]["description"].update(en="Revised description"))
            modify("api/v1/knowledge/architecture.json", lambda x: x["data"]["metadata"]["summary"].update(en="Revised summary"))
            index = "api/v1/index.json"
            new_route = {"path": "/api/v1/services/new-service.json", "schema": "/api/v1/schemas/service.json", "method": "GET", "dynamic": False}
            modify(index, lambda x: x["data"]["resources"].append(new_route))
            audit_release.compatible(candidate, self.root, "contract")
            # The release identity gate must not accept changed content.
            baseline = Path(tmp) / "release-baseline"
            shutil.copytree(self.root, baseline)
            (baseline / "version.json").write_text(json.dumps({"version": "0.9.0"}))
            with self.assertRaises(ValueError):
                audit_release.compatible(candidate, baseline, "release")
            # Retiring an existing path, changing its discovery metadata,
            # editing an existing schema or violating it must be rejected.
            original_index = (candidate / index).read_bytes()
            for change in (
                lambda x: x["data"]["resources"].pop(0),
                lambda x: x["data"]["resources"][0].update(dynamic=not x["data"]["resources"][0]["dynamic"]),
            ):
                modify(index, change)
                with self.assertRaises(ValueError):
                    audit_release.compatible(candidate, self.root, "contract")
                (candidate / index).write_bytes(original_index)
            schema = "api/v1/schemas/service.json"
            original_schema = (candidate / schema).read_bytes()
            modify(schema, lambda x: x.update(description="Changed existing schema"))
            with self.assertRaises(ValueError):
                audit_release.compatible(candidate, self.root, "contract")
            (candidate / schema).write_bytes(original_schema)
            modify("api/v1/services/gateway.json", lambda x: x["data"].pop("description"))
            from jsonschema import ValidationError
            with self.assertRaises(ValidationError):
                audit_release.compatible(candidate, self.root, "contract")

    def test_release_identity_rejects_data_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            baseline, candidate = Path(tmp) / "base", Path(tmp) / "candidate"
            shutil.copytree(self.root, baseline)
            shutil.copytree(self.root, candidate)
            (baseline / "version.json").write_text(json.dumps({"version": "0.9.0"}))
            (candidate / "version.json").write_text(json.dumps({"version": "1.0.0"}))
            audit_release.compatible(candidate, baseline, "release")
            path = candidate / "api/v1/services/gateway.json"
            data = json.loads(path.read_text(encoding="utf-8"))
            data["data"]["description"]["en"] = "Unapproved release change"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(ValueError):
                audit_release.compatible(candidate, baseline, "release")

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
