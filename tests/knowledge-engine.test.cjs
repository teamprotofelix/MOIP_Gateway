const test=require('node:test'),assert=require('node:assert/strict');
const {normalize,search,preferences}=require('../site/knowledge-engine.js');
const row=(id,title,body,extra={})=>({id,title:{ko:title,en:title,ja:title},summary:{ko:'',en:'',ja:''},category:'Architecture',tags:['TLS'],services:['gateway'],domains:['knowledge'],language:'ko',translations:[],public:true,status:'published',kind:'local',source:{repository:'owner/repo',commit:'abc'},headings:[],sections:[{heading:'doc-one',text:body}],...extra});
const docs=[row('a','서비스 레지스트리','실제 문장: Service Registry'),row('b','サービス監視','Actual original TLS response'),row('c','Other','Service Registry'),row('private','private title','secret term',{public:false}),row('draft','draft title','secret term',{status:'draft'}),row('external','External','',{kind:'external',sections:[],language:null,translations:[]})];
test('NFKC, multilingual and exact-title ordering',()=>{
 assert.equal(normalize('ＡＩ　ＴＬＳ'),'ai tls');
 assert.equal(search(docs,'서비스레지스트리')[0].id,'a');
 assert.equal(search(docs,'サービス監視')[0].id,'b');
 assert.equal(search(docs,'Service Registry')[0].snippet,'실제 문장: Service Registry');
 assert.ok(search(docs,'ＴＬＳ').some(x=>x.id==='b'));
});
test('filter, stable order, private and hostile input',()=>{
 assert.equal(search(docs,'secret term').length,0);
 assert.equal(search(docs,'zzzz <script>').length,0);
 assert.deepEqual(search(docs,'',{kind:'external'}).map(d=>d.id),['external']);
 assert.deepEqual(search(docs,'TLS').map(x=>x.id),search([...docs].reverse(),'TLS').map(x=>x.id));
 assert.ok(search(docs,'x'.repeat(10000)).length===0);
});
test('preferences tolerate corrupt data and missing IDs',()=>{
 const store={getItem:()=>'{bad',setItem:()=>{throw Error('blocked')}};
 const p=preferences(store,['a','b']);
 p.toggle('a');p.toggle('missing');p.visit('b');p.visit('a');p.visit('b');
 assert.deepEqual(p.favorites(),['a']);assert.deepEqual(p.recent(),['b','a']);
 p.clear();assert.deepEqual(p.recent(),[]);
});

test('original, translation and available language are independent',()=>{
 const sample=[row('original','Original',''),row('translated','Translated','',{language:'en',translations:['ja']}),row('external','External','',{kind:'external',language:null})];
 assert.deepEqual(search(sample,'',{language:'ko'}).map(x=>x.id),['original']);
 assert.deepEqual(search(sample,'',{translation:'ko'}),[]);
 assert.deepEqual(search(sample,'',{translation:'ja'}).map(x=>x.id),['translated']);
 assert.deepEqual(search(sample,'',{available:'en'}).map(x=>x.id),['translated']);
 assert.deepEqual(search(sample,'',{available:'ko'}).map(x=>x.id),['original']);
 assert.deepEqual(search(sample,'',{translation:'none'}).map(x=>x.id),['external','original']);
});
