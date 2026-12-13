import copy
import json
from datetime import datetime, timezone
import socket
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools import monitoring as M, monitor, registry, ecosystem
from tools.build import SITE, build

class ObservatoryTests(unittest.TestCase):
    def setUp(self):
        self.services=registry.load_registry(SITE)['services']
        e,m,_=ecosystem.load(self.services)
        self.targets=M.policy(self.services,e,m)['targets']
        self.target=next(t for t in self.targets if t['enabled'])
    def test_coverage_and_exclusions(self):
        self.assertEqual(len(self.targets),35)
        self.assertEqual(sum(t['enabled'] for t in self.targets),6)
        marie=[t for t in self.targets if t['gatewayServiceId']=='marie-control' or t['ecosystemServiceId']=='marie-control']
        self.assertEqual(len(marie),1)
        self.assertEqual(marie[0]['endpoint'],'https://marie-control-center.inwardis.chatgpt.site/')
        self.assertEqual(marie[0]['monitorId'],'g-marie-control-v2')
        self.assertEqual(marie[0]['ecosystemServiceId'],'marie-control')
        self.assertTrue(marie[0]['enabled'])
    def test_url_policy(self):
        for url in ('http://example.org/','https://localhost/','https://127.0.0.1/','https://[::1]/','https://user:secret@example.org/','https://example.org/?token=x','file:///tmp'):
            with self.subTest(url=url), self.assertRaises(ValueError): monitor.endpoint(url)
        with self.assertRaises(ValueError): monitor.allowed_redirect('https://example.org/','https://example.org/','https://evil.example/')
        with self.assertRaises(ValueError): monitor.allowed_redirect('https://example.org/','https://example.org/','/login')
        for malformed in ('https://[::1','https://example.org:bad/'):
            with self.assertRaises(monitor.PolicyError): monitor.allowed_redirect('https://example.org/','https://example.org/',malformed)
    def test_dns_private_and_rebinding(self):
        for ip in ('127.0.0.1','10.0.0.1','169.254.169.254','::1','fc00::1','fe80::1','::ffff:8.8.8.8'):
            with patch('socket.getaddrinfo',return_value=[(0,0,0,'',(ip,443))]),self.assertRaises(monitor.PolicyError):monitor.public_addresses('example.org')
        with patch('socket.getaddrinfo',return_value=[(0,0,0,'',('8.8.8.8',443)),(0,0,0,'',('10.0.0.1',443))]),self.assertRaises(monitor.PolicyError):monitor.public_addresses('example.org')
        with patch('socket.create_connection') as conn,patch('ssl.SSLContext.wrap_socket'):
            monitor.PinnedHTTPS('example.org','8.8.8.8',1).connect()
            self.assertEqual(conn.call_args.args[0],('8.8.8.8',443))
    def test_classification(self):
        for code,ms,want in [(200,10,'reachable'),(200,3000,'degraded'),(401,10,'restricted'),(403,10,'restricted'),(404,10,'unknown'),(429,10,'rate_limited'),(500,10,'unavailable'),(503,10,'unavailable')]:
            self.assertEqual(monitor.classify(dict(httpStatus=code,responseMs=ms,error=None),self.target),want)
        for err in ('dns','timeout','connection','tls','policy'):
            self.assertEqual(monitor.classify(dict(httpStatus=None,responseMs=None,error=err),self.target),'unknown' if err=='policy' else 'unavailable')
    def test_retry(self):
        failure=dict(httpStatus=503,responseMs=10,error=None)
        ok=dict(httpStatus=200,responseMs=10,error=None)
        with patch('tools.monitor.probe',return_value=ok) as p: self.assertEqual(monitor.observe(self.target,p)['attempts'],1)
        with patch('tools.monitor.probe',side_effect=[failure,ok]) as p: self.assertEqual(monitor.observe(self.target,p)['status'],'reachable')
        with patch('tools.monitor.probe',return_value=failure) as p: self.assertEqual(monitor.observe(self.target,p)['attempts'],2)
    def row(self,h,status):
        at=f'2026-01-01T{h:02}:17:00+00:00'
        row=dict(monitorId=self.target['monitorId'],observedAt=at,status=status,attempts=2 if status=='unavailable' else 1,httpStatus=503 if status=='unavailable' else 200,responseMs=100,error=None,redirects=0,finalUrl=self.target['endpoint'],certificate=dict(state='verified',expiresAt='2027-01-01T00:00:00+00:00',issuer='Test CA'))
        return dict(id=at[:13],at=at,rows=[row])
    def test_incidents_and_gap(self):
        d=M.empty('preview')
        for h,s,w in [(0,'unavailable','suspected'),(2,'unavailable','suspected'),(3,'unavailable','confirmed'),(4,'reachable','recovering'),(5,'reachable','resolved')]:
            run=self.row(h,s);self.assertTrue(M.append(d,run));self.assertFalse(M.append(d,run));self.assertEqual(d['incidents'][-1]['incidentState'],w)
        M.validate(d,'preview',self.targets)
    def test_marie_endpoint_history_migration(self):
        current=next(t for t in self.targets if t['monitorId']=='g-marie-control-v2')
        data=M.empty('preview')
        for h in (0,1):
            run=self.row(h,'reachable')
            for mid,endpoint in [('g-marie-control','https://agent.moip.ai.kr/'),('e-marie-control',current['endpoint'])]:
                run['rows'].append(dict(run['rows'][0],monitorId=mid,finalUrl=endpoint,
                    status='unavailable',attempts=2,httpStatus=503))
            M.append(data,run)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'history.json';M.write(path,data);original=path.read_bytes()
            migrated=M.load(path,'preview',self.targets)
            self.assertEqual(path.read_bytes(),original)
            self.assertEqual(len(migrated['runs']),2)
            self.assertEqual(len(migrated['daily']),1)
            self.assertEqual(migrated['incidents'],[])
            self.assertTrue(all(len(run['rows'])==1 and run['rows'][0]['monitorId']==self.target['monitorId'] for run in migrated['runs']))
            run=self.row(2,'reachable')
            run['rows'].append(dict(run['rows'][0],monitorId=current['monitorId'],finalUrl=current['endpoint']))
            M.append(migrated,run);M.validate(migrated,'preview',self.targets)
            M.write(path,migrated)
            self.assertEqual(M.load(path,'preview',self.targets),migrated)
            data['runs'][0]['rows'][1]['finalUrl']='https://evil.example/'
            M.write(path,data)
            with self.assertRaises(ValueError): M.load(path,'preview',self.targets)

    def test_stats(self):
        rows=[{'status':'reachable','responseMs':v} for v in (10,20,30,40,50)]+[{'status':'unavailable','responseMs':10000},{'status':'restricted','responseMs':1000}]
        s=M.stats(rows);self.assertEqual((s['medianMs'],s['p95Ms'],s['valid']),(30,50,6))
        self.assertIsNone(M.stats([])['successRate'])
    def test_bad_history(self):
        d=M.empty('preview');M.append(d,self.row(0,'reachable'))
        bad=copy.deepcopy(d);bad['runs'][0]['rows']*=2
        with self.assertRaises(ValueError):M.validate(bad,'preview',self.targets)
        with self.assertRaises(ValueError):M.validate(d,'production',self.targets)
        bad=copy.deepcopy(d);bad['runs'][0]['rows'][0]['finalUrl']='https://evil.example/'
        with self.assertRaises(ValueError):M.validate(bad,'preview',self.targets)
    def test_certificate_and_allowed_redirect(self):
        cert={'notAfter':'Jan  2 00:00:00 2027 GMT','issuer':((('commonName','Example CA'),),)}
        self.assertEqual(monitor.certificate(cert)['expiresAt'],'2027-01-02T00:00:00+00:00')
        self.assertEqual(monitor.allowed_redirect('https://example.org/path','https://example.org/path','/path/'),'https://example.org/path/')
    def test_worker_stable_across_data_updates(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);d=M.empty('preview');M.append(d,self.row(0,'reachable'));M.write(p/'data.json',d)
            build(dist=p/'a',preview=True);build(dist=p/'b',preview=True,observations=p/'data.json')
            self.assertEqual((p/'a/sw.js').read_bytes(),(p/'b/sw.js').read_bytes())
            self.assertNotEqual((p/'a/monitoring/latest.json').read_bytes(),(p/'b/monitoring/latest.json').read_bytes())
            self.assertNotIn('monitoring/latest.json',(p/'a/sw.js').read_text())
            self.assertEqual((p/'a/api/v1/manifest.json').read_bytes(),(p/'b/api/v1/manifest.json').read_bytes())
            self.assertNotEqual((p/'a/api/v1/observatory/manifest.json').read_bytes(),(p/'b/api/v1/observatory/manifest.json').read_bytes())
            self.assertNotEqual((p/'a/api/v1/observatory/latest.json').read_bytes(),(p/'b/api/v1/observatory/latest.json').read_bytes())

    def test_shared_evidence_contract(self):
        fixture=json.loads((Path(__file__).parent/'observatory-evidence-fixtures.json').read_text())
        now=datetime.fromisoformat(fixture['now'])
        for case in fixture['cases']:
            with self.subTest(case=case['name']):
                if case['expected']: M.validate(case['snapshot'],'preview',self.targets,now=now)
                else:
                    with self.assertRaises(ValueError): M.validate(case['snapshot'],'preview',self.targets,now=now)
