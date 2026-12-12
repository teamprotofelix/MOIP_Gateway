const test=require('node:test'),assert=require('node:assert/strict'),E=require('../site/observatory-engine.js');
const at='2026-01-01T00:00:00+00:00',now=Date.parse(at),config={environment:'preview',targets:[{monitorId:'x'}]};
test('freshness boundaries and future',()=>{assert.equal(E.freshness(at,now+7200000),'fresh');assert.equal(E.freshness(at,now+7200001),'delayed');assert.equal(E.freshness(at,now+21600001),'stale');assert.equal(E.freshness(at,now-1),'not_checked');});
test('offline and excluded never current',()=>{assert.equal(E.status({enabled:true},{status:'reachable',observedAt:at},now,true),'historical');assert.equal(E.status({enabled:false},null,now),'excluded');});
test('stats exclude restricted and failures from latency',()=>{const s=E.stats([{status:'reachable',responseMs:10},{status:'degraded',responseMs:30},{status:'unavailable',responseMs:null},{status:'restricted',responseMs:99}]);assert.equal(s.median,20);assert.equal(s.valid,3);assert.equal(s.p95,null);});
test('TLS boundaries',()=>{assert.equal(E.tls({state:'verified',expiresAt:at},now),'expired');assert.equal(E.tls({state:'verified',expiresAt:new Date(now+14*86400000).toISOString()},now),'critical');});
test('invalid or cross-environment snapshots rejected',()=>{const d={schemaVersion:1,environment:'preview',runs:[],incidents:[],daily:[],lastSuccessfulRunAt:null};assert.equal(E.validate(d,config,now),d);assert.throws(()=>E.validate({...d,environment:'production'},config,now));assert.throws(()=>E.validate({...d,runs:[{id:'bad',at,rows:[]}]},config,now));});
test('missing slots not zero',()=>{assert.deepEqual(E.slots([],3,now),[null,null,null]);});

const fixtures=require('./observatory-evidence-fixtures.json'),policy=require('../registry/monitoring.json');
for(const c of fixtures.cases)test('evidence contract: '+c.name,()=>{const check=()=>E.validate(c.snapshot,{environment:'preview',targets:policy.targets},Date.parse(fixtures.now));if(c.expected)assert.equal(check(),c.snapshot);else assert.throws(check);});
