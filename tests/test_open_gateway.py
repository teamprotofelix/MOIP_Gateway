import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from jsonschema import Draft202012Validator, FormatChecker
from tools.build import build
from tools.open_gateway import encoded, safe_url
from tools import monitoring, registry, ecosystem
from tools.build import SITE

class PublicApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.root=Path(cls.tmp.name)/'dist'
        build(dist=cls.root,preview=True)
    def read(self,p):
        return json.loads((self.root/p.lstrip('/')).read_bytes())
    def test_contract_and_manifest(self):
        index=self.read('/api/v1/index.json')['data']
        paths={r['path'] for r in index['resources']}
        actual={'/'+p.relative_to(self.root).as_posix() for p in (self.root/'api/v1').rglob('*.json')}
        self.assertEqual(paths,actual)
        self.assertEqual(index['gateway']['baseUrl'],'https://gateway-pr.moip.ai.kr')
        self.assertFalse(index['gateway']['supportsRemoteExecution'])
        for r in index['resources']:
            self.assertEqual(r['method'],'GET')
            if r['schema']:
                Draft202012Validator(self.read(r['schema']),format_checker=FormatChecker()).validate(self.read(r['path']))
        for name in ('manifest','observatory/manifest'):
            path='/api/v1/'+name+'.json'
            manifest=self.read(path)['data']
            entries=manifest['entries']
            self.assertEqual(manifest['publicationId'],hashlib.sha256(encoded(entries)).hexdigest())
            self.assertNotIn(path,{e['path'] for e in entries})
            for e in entries:
                raw=(self.root/e['path'].lstrip('/')).read_bytes()
                self.assertEqual(e['sha256'],hashlib.sha256(raw).hexdigest())
                self.assertEqual(e['bytes'],len(raw))
                self.assertEqual(e['path'].startswith('/api/v1/observatory/'),name.startswith('observatory/'))
    def test_service_legacy_and_capabilities(self):
        services=self.read('/api/v1/services.json')['data']
        legacy=self.read('/api/services.json')['services']
        self.assertEqual({s['id'] for s in services},{s['id'] for s in legacy})
        for s in services:
            self.assertEqual(s,self.read('/api/v1/services/'+s['id']+'.json')['data'])
            self.assertFalse(s['execution']['supportedByGateway'])
        caps=self.read('/api/v1/capabilities.json')['data']
        intents={i['id']:i for i in self.read('/api/v1/intents.json')['data']}
        for cap in caps:
            self.assertEqual(cap['serviceIds'],intents[cap['id']]['primaryServices'])
            self.assertFalse(cap['supportedByGateway'])
    def test_knowledge_and_ecosystem(self):
        docs=self.read('/api/v1/knowledge.json')['data']
        self.assertEqual(sum(d['bodyAvailable'] for d in docs),9)
        self.assertIn('open-gateway',{d['id'] for d in docs})
        self.assertEqual({d['id'] for d in docs},{d['id'] for d in self.read('/data/knowledge/catalog.json')['documents']})
        for d in docs:
            detail=self.read('/api/v1/knowledge/'+d['id']+'.json')['data']
            self.assertEqual(detail['metadata'],d)
            if d['kind']=='external':
                self.assertFalse(d['bodyAvailable'])
                self.assertEqual(detail['sections'],[])
        eco=self.read('/api/v1/ecosystem.json')['data']
        self.assertEqual(len(eco['services']),29)
        self.assertEqual(sum(m['mappingStatus']=='unresolved' for m in eco['mappings']),0)
        self.assertEqual(len(self.read('/api/v1/relationships.json')['data']),59)
    def test_marie_current_endpoint(self):
        url='https://marie-control-center.inwardis.chatgpt.site/'
        service=self.read('/api/v1/services/marie-control.json')['data']
        self.assertEqual(service['url'],url)
        self.assertEqual(service['monitorIds'],['g-marie-control-v2'])
        legacy=next(s for s in self.read('/api/services.json')['services'] if s['id']=='marie-control')
        self.assertEqual(legacy['url'],url)
        for prefix in ('','en/','ja/'):
            for page in ('index.html','ecosystem.html'):
                html=(self.root/(prefix+page)).read_text()
                self.assertIn(url,html)
                self.assertNotIn('https://agent.moip.ai.kr/',html)
        obs=self.read('/api/v1/observatory/latest.json')['data']
        marie=[t for t in obs['targets'] if t['id']=='g-marie-control-v2']
        self.assertEqual(len(marie),1)
        self.assertIsNone(marie[0]['latest'])

    def test_observation_and_cache(self):
        obs=self.read('/api/v1/observatory/latest.json')['data']
        self.assertEqual(obs['enabledCount'],6)
        self.assertTrue(all(t['latest'] is None for t in obs['targets']))
        self.assertEqual(obs['freshnessPolicy']['freshMaxSeconds'],7200)
        sw=(self.root/'sw.js').read_text()
        self.assertIn('"api/v1/index.json"',sw)
        self.assertIn('"api/v1/schemas/discovery.json"',sw)
        self.assertIn('"api/v1/schemas/services.json"',sw)
        self.assertNotIn('"api/v1/observatory/latest.json"',sw)
        self.assertNotIn('"api/v1/knowledge/architecture.json"',sw)
    def test_excluded_retained_history_is_not_current_api_evidence(self):
        services=registry.load_registry(SITE)['services']
        eco,mappings,_=ecosystem.load(services)
        targets=monitoring.policy(services,eco,mappings)['targets']
        active=next(t for t in targets if t['enabled'])
        excluded=next(t for t in targets if not t['enabled'])
        history=monitoring.empty('preview')
        for hour in (0,1):
            at=f'2026-01-01T{hour:02}:17:00+00:00'
            rows=[]
            for target in (active,excluded):
                code=503 if target==excluded else 200
                rows.append(dict(monitorId=target['monitorId'],observedAt=at,
                    status='unavailable' if code==503 else 'reachable',attempts=2 if code==503 else 1,
                    httpStatus=code,responseMs=100,error=None,redirects=0,finalUrl=target['endpoint'],
                    certificate=dict(state='verified',expiresAt='2027-01-01T00:00:00+00:00',issuer='Test CA')))
            monitoring.append(history,dict(id=at[:13],at=at,rows=rows))
        monitoring.validate(history,'preview',targets)
        path=Path(self.tmp.name)/'historical.json'
        monitoring.write(path,history)
        original=path.read_bytes()
        dest=Path(self.tmp.name)/'historical-build'
        build(dist=dest,preview=True,observations=path)
        projected=json.loads((dest/'api/v1/observatory/latest.json').read_bytes())['data']
        by_id={t['id']:t for t in projected['targets']}
        disabled=by_id[excluded['monitorId']]
        self.assertEqual(disabled['measurement'],'excluded')
        self.assertIsNone(disabled['latest'])
        self.assertIsNone(disabled['latestIncident'])
        self.assertEqual(disabled['statistics'],monitoring.stats([]))
        self.assertEqual(disabled['coverage'],dict(retainedRuns=0,sampledRuns=0,percent=None))
        enabled=by_id[active['monitorId']]
        self.assertEqual(enabled['measurement'],'observed')
        self.assertEqual(enabled['statistics']['samples'],2)
        self.assertEqual(enabled['coverage']['percent'],100)
        self.assertEqual(path.read_bytes(),original)
        self.assertEqual(json.loads((dest/'monitoring/latest.json').read_bytes()),history)
    def test_schema_rejects_private_and_invalid_values(self):
        s=self.read('/api/v1/services/gateway.json')
        validator=Draft202012Validator(self.read('/api/v1/schemas/service.json'))
        s['data']['privateKey']='not allowed'
        self.assertFalse(validator.is_valid(s))
        del s['data']['privateKey']
        s['data']['execution']['supportedByGateway']=True
        self.assertFalse(validator.is_valid(s))
    def test_reject_unsafe_urls(self):
        for u in ('javascript:alert(1)','https://127.0.0.1/','https://moip.ai.kr@evil.test/','https://moip.ai.kr/%2e%2e/private','https://moip.ai.kr/?token=secret','https://moip.ai.kr:444/'):
            with self.subTest(url=u), self.assertRaises(ValueError):
                safe_url(u,'https://moip.ai.kr')
    def test_deterministic(self):
        second=Path(self.tmp.name)/'second'
        build(dist=second,preview=True)
        for p in (self.root/'api/v1').rglob('*.json'):
            self.assertEqual(p.read_bytes(),(second/p.relative_to(self.root)).read_bytes())
