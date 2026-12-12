import copy
import tempfile
import unittest
from pathlib import Path
from tools import ecosystem, registry
from tools.build import SITE, build

class EcosystemTests(unittest.TestCase):
    def setUp(self):
        self.services=registry.load_registry(SITE)['services']
        self.data,self.mappings,self.meta=ecosystem.load(self.services)
    def test_public_subset(self):
        self.assertEqual(len(self.data['domains']),6)
        self.assertNotIn('logos-01',{s['id'] for s in self.data['services']})
        self.assertTrue(all(e['verification']!='proposed' for e in self.data['relations']))
        self.assertEqual(next(m for m in self.mappings['mappings'] if m['gatewayServiceId']=='marie-control')['mappingStatus'],'unresolved')
    def test_hash_rejects_tampering(self):
        d=copy.deepcopy(self.data);d['services'][0]['summaryKo']='changed'
        with self.assertRaises(ValueError): ecosystem.validate(d,self.mappings,self.meta,self.services)
    def test_duplicate_mapping(self):
        m=copy.deepcopy(self.mappings);m['mappings'].append(m['mappings'][0])
        with self.assertRaises(ValueError): ecosystem.validate(self.data,m,self.meta,self.services)
    def test_preview_routes(self):
        with tempfile.TemporaryDirectory() as tmp:
            dist=Path(tmp)/'dist';build(dist=dist,preview=True)
            for p in ('ecosystem.html','en/ecosystem.html','ja/ecosystem.html','ecosystem.js','ecosystem.css','ecosystem-data.js'):
                self.assertTrue((dist/p).is_file());self.assertIn('"'+p+'"',(dist/'sw.js').read_text())
            self.assertIn('gateway-pr.moip.ai.kr',(dist/'ecosystem.html').read_text())
            self.assertIn('id="ecosystem"',(dist/'index.html').read_text())
    def test_bad_reference_even_with_recomputed_hash(self):
        d=copy.deepcopy(self.data);d['relations'][0]['target']='domain:unknown'
        m=copy.deepcopy(self.meta);m['snapshotSha256']=ecosystem.digest(ecosystem.canonical(d))
        with self.assertRaises(ValueError): ecosystem.validate(d,self.mappings,m,self.services)
    def test_display_translation_completeness(self):
        translations=ecosystem.display_data(self.data)
        self.assertEqual(len(translations),len(self.data['services']))
    def test_stale_verified_url_rejected(self):
        gateway=copy.deepcopy(self.services)
        next(s for s in gateway if s['id']=='quality')['url']='https://example.invalid/'
        with self.assertRaises(ValueError):ecosystem.validate(self.data,self.mappings,self.meta,gateway)
