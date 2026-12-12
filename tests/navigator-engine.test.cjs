const test=require('node:test');
const assert=require('node:assert/strict');
const E=require('../site/navigator-engine.js');
const data={...require('../registry/services.json'),...require('../registry/intents.json')};
const cases=[
['quality','심사품질 진단을 하고 싶습니다','진단관 지원','심사 품질 평가','quality diagnosis','quality assessment','審査品質診断'],
['claims','청구범위의 기재불비를 검토하고 싶어','청구항 검토','청구범위 작성','review patent claims','claim drafting','特許請求の範囲を確認したい'],
['search-agent','특허청구항의 선행기술을 찾고 싶어','선행문헌','유사 특허','Find prior art for patent claims','similar patents','特許の先行技術を調べたい'],
['peq-rule','심사품질 진단 규칙을 확인하고 싶어','진단규칙','심사기준','Explore rule-based diagnosis','rule engine','診断ルール'],
['marie-control','AI 에이전트 활용','마리 AI','마리 관제','AI agent','control center','AIエージェント活用'],
['cases','심사사례 관리','심사 사례','진단사례','case management','examination cases','審査事例管理'],
['prompt-manager','프롬프트 관리','프롬프트 저장','심사 프롬프트','manage prompts','store prompts','プロンプト管理'],
['eqai-skills','AI 진단 스킬은 어떻게 설치하지?','스킬 설치','스킬 이용','Install examination quality AI skills','install skills','AI診断スキルを利用したい'],
['openmodel','오픈 웨이트 모델 활용','오픈 모델','언어 모델 실험','open weights','open model','オープンウェイト'],
['markush','마쿠쉬 청구항을 연구하고 싶습니다','마커시','화학 청구항','Markush','chemical claims','マーカッシュ'],
['moip-harmony','한·일 심사품질 비교 연구','한일 비교','심사품질 조율','MOIP Harmony','comparative examination','韓日審査品質'],
['research','AI 기술 연구 및 체험','AI 연구','진단 고도화','AI research','quality research','AI技術研究']
];
for(const [id,...queries] of cases) for(const q of queries) test(q,()=>assert.equal(E.evaluate(data,q).recommendations[0]?.id,id));
test('mixed and compound intent',()=>{const out=E.evaluate(data,'先行技術 and claim review');assert.ok(out.recommendations.some(x=>x.id==='search-agent'));assert.ok(out.recommendations.some(x=>x.id==='claims'));});
test('full width and case',()=>assert.equal(E.evaluate(data,'ＰＥＱ').recommendations[0].id,'peq-rule'));
test('exact names and IDs',()=>{for(const s of data.services)assert.equal(E.evaluate(data,s.id).recommendations[0].id,s.id);});
test('blank, unknown, injection and long input',()=>{for(const q of ['', 'zzzzzz', '<script>alert(1)</script>', 'z'.repeat(30000)])assert.equal(E.evaluate(data,q).recommendations.length,0);assert.equal(E.evaluate(data,'').results.length,data.services.length);});
test('word boundary and duplicate score',()=>{assert.equal(E.evaluate(data,'unclaimed').recommendations.length,0);const a=E.evaluate(data,'prior art'),b=E.evaluate(data,'prior art prior art');assert.equal(a.recommendations[0].score,b.recommendations[0].score);assert.deepEqual(a,E.evaluate(data,'prior art'));});
test('selected intent and filter',()=>{assert.equal(E.evaluate(data,'','prior-art').recommendations[0].id,'search-agent');assert.ok(E.evaluate(data,'','','partners').results.every(x=>x.service.category==='partners'));});
test('stage access preserved',()=>{const s=E.evaluate(data,'search-agent').recommendations[0].service;assert.equal(s.stage,'beta');assert.equal(s.access,'unspecified');});
test('storage unavailable',()=>{const s=E.storage(undefined,['a','b']);s.toggle('a');s.visit('b');assert.deepEqual(s.favorites(),['a']);assert.deepEqual(s.recent(),['b']);s.clear();assert.deepEqual(s.recent(),[]);});
test('storage corrupt and limit',()=>{const m=new Map([['moip_navigator_favorites','broken'],['moip_navigator_recent','["removed","a","a"]']]);const s=E.storage({getItem:k=>m.get(k),setItem:(k,v)=>m.set(k,v)},['a','b','c','d','e','f']);assert.deepEqual(s.favorites(),[]);assert.deepEqual(s.recent(),['a']);for(const id of ['a','b','c','d','e','f'])s.visit(id);assert.deepEqual(s.recent(),['f','e','d','c','b']);s.toggle('a');s.toggle('a');assert.deepEqual(s.favorites(),[]);});
