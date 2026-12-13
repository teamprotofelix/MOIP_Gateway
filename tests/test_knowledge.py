import copy
import json
import tempfile
import unittest
from pathlib import Path

from tools import knowledge, registry
from tools.build import build, SITE

class KnowledgeTests(unittest.TestCase):
    def setUp(self):
        self.ids = [s['id'] for s in registry.load_registry(SITE)['services']]
        self.rows, self.bodies = knowledge.read_catalog(service_ids=self.ids)
        self.local = next(d for d in self.rows if d['kind']=='local')

    def test_registry_sources_and_language(self):
        self.assertEqual(len(self.bodies), 7)
        self.assertEqual(len(self.rows)-len(self.bodies), 11)
        for d in self.rows:
            if d['kind']=='local':
                self.assertEqual(knowledge.sha(self.bodies[d['id']].encode()),d['source']['sha256'])
                self.assertEqual(d['translations'],[])
            else:
                self.assertFalse(d['translations'])
                self.assertNotIn(d['id'],self.bodies)

    def test_headings_table_and_injection(self):
        text='# 한글\n\n## 日本語\n\n## 日本語\n\n| A | B |\n| --- | --- |\n| 1 | 2 |\n\n<script>alert(1)</script>\n\n[bad](javascript:alert%281%29)\n\n```js\n<script>literal</script>\n```\n'
        toc=knowledge.headings(knowledge.parser().parse(text))
        anchors={self.local['source']['path']:{h['id'] for h in toc}}
        html, headings, segments=knowledge.render_markdown(self.local,text,[self.local],'ko',SITE,anchors)
        self.assertIn('<table>',html)
        self.assertIn('id="doc-日本語-2"',html)
        self.assertIn('&lt;script&gt;',html)
        self.assertNotIn('<script>',html)
        self.assertNotIn('href="javascript:',html)
        self.assertTrue(any('literal' in s['text'] for s in segments))
        self.assertEqual(len({h['id'] for h in headings}),3)

    def test_comments_fail_closed(self):
        for text in ('# Public\n\n<!-- INTERNAL_REVIEW_NOTE -->',
                     'Inline <!-- multi\nline --> note',
                     '<!-- unclosed', '```html\n<!-- literal -->\n```'):
            with self.subTest(text=text):
                with self.assertRaisesRegex(ValueError, 'HTML comment opener'):
                    knowledge.render_markdown(self.local,text,[self.local],'ko',SITE,{})
        # Explicitly escaped examples are ordinary reviewed text.
        html, _, _ = knowledge.render_markdown(self.local,'&lt;!-- example --&gt;',[self.local],'ko',SITE,{})
        self.assertIn('&lt;!-- example --&gt;',html)

    def test_unavailable_links_are_not_anchors(self):
        own = self.local['source']['path']
        text = '[missing](../migration/legacy-lock.json) [fragment](#absent) [good](#present) [external](https://example.org/)'
        for lang, note in [('ko','발행되지 않은 자료'),('en','Unavailable in this publication'),('ja','未公開の資料')]:
            html, _, _ = knowledge.render_markdown(self.local,text,[self.local],lang,SITE,{own:{'doc-present'}})
            self.assertEqual(html.count('class="k-unavailable-link"'),2)
            self.assertEqual(html.count(note),2)
            self.assertNotIn('href="#"',html)
            self.assertIn('#doc-present"',html)
            self.assertIn('href="https://example.org/"',html)

    def test_path_escape_and_symlink(self):
        with tempfile.TemporaryDirectory() as p:
            root=Path(p)
            (root/'file.md').write_text('safe')
            (root/'alias.md').symlink_to(root/'file.md')
            for name in ('../file.md','/file.md','alias.md','docs\\secret.md','./file.md'):
                with self.assertRaises(ValueError):
                    knowledge.checked_path(root,name)

    def test_unapproved_image(self):
        with self.assertRaisesRegex(ValueError,'Unapproved knowledge image'):
            knowledge.render_markdown(self.local,'![x](https://example.org/secret.png)',[self.local],'ko',SITE,{})

    def test_published_build_and_provenance(self):
        with tempfile.TemporaryDirectory() as p:
            dist=Path(p)
            build(dist=dist,preview=True)
            index=json.loads((dist/'data/knowledge/search-index.json').read_text())
            publication=json.loads((dist/'data/knowledge/publication.json').read_text())
            self.assertEqual(index['publication'],publication['publication'])
            self.assertEqual(knowledge.sha((dist/'data/knowledge/search-index.json').read_bytes()),publication['searchIndexSha256'])
            for path, digest in publication['htmlSha256'].items():
                file=dist/path.strip('/')/'index.html'
                self.assertEqual(knowledge.sha(file.read_bytes()),digest)
                html=file.read_text()
                self.assertIn('noindex, nofollow',html)
                self.assertIn('data-publication="'+index['publication']+'"',html)
            self.assertIn('href="/ja/knowledge/architecture/" lang="ja"',(dist/'knowledge/architecture/index.html').read_text())
            self.assertIn('lang="ko"',(dist/'ja/knowledge/architecture/index.html').read_text())
            self.assertIn('class="k-unavailable-link"',(dist/'knowledge/migration/index.html').read_text())
            self.assertIn('발행되지 않은 자료',(dist/'knowledge/migration/index.html').read_text())
            self.assertTrue(all(not d['translations'] for d in index['documents']))
            self.assertNotIn('docs/ARCHITECTURE.md', [str(x.relative_to(dist)) for x in dist.rglob('*')])
            self.assertIn('"knowledge/architecture/index.html"',(dist/'sw.js').read_text())

    def test_compact_provenance_preserves_full_values(self):
        import re
        with tempfile.TemporaryDirectory() as p:
            dist=Path(p)
            build(dist=dist,preview=True)
            catalog=json.loads((dist/'data/knowledge/catalog.json').read_text())['documents']
            for lang in knowledge.LANGS:
                prefix='' if lang=='ko' else lang+'/'
                html=(dist/(prefix+'knowledge.html')).read_text()
                panels=re.findall(r'<details class="k-details k-provenance-panel"><summary>',html)
                self.assertEqual(len(panels),11)
                self.assertNotIn('class="k-details k-provenance-panel" open',html)
                for row in catalog:
                    if row['kind']=='local':
                        text=(dist/(prefix+'knowledge/'+row['id']+'/index.html')).read_text()
                    else:
                        text=html
                    for key in ('commit','sha256'):
                        value=row['source'][key]
                        self.assertIn('<code>'+value[:12]+'…</code>',text)
                        self.assertIn('<code class="k-hash-full">'+value+'</code>',text)
                    self.assertIn(row['source']['url'],text)
                self.assertIn('class="k-hash-copy" type="button"',html.replace('class="button k-hash-copy"','class="k-hash-copy"'))

    def test_draft_and_hash_rejection(self):
        with tempfile.TemporaryDirectory() as p:
            root=Path(p)
            (root/'registry').mkdir()
            (root/'schemas').mkdir()
            (root/'docs').mkdir()
            (root/'schemas/knowledge.schema.json').write_bytes((knowledge.ROOT/'schemas/knowledge.schema.json').read_bytes())
            d=copy.deepcopy(self.local)
            d['related']=[]
            d['public']=False
            d['status']='draft'
            (root/'registry/knowledge.json').write_text(json.dumps({'schemaVersion':1,'documents':[d]}))
            self.assertEqual(knowledge.read_catalog(root,self.ids),([],{}))
            d['public']=True
            d['status']='published'
            (root/d['source']['path']).write_text('modified')
            (root/'registry/knowledge.json').write_text(json.dumps({'schemaVersion':1,'documents':[d]}))
            with self.assertRaisesRegex(ValueError,'SHA-256'):
                knowledge.read_catalog(root,self.ids)
            body = b'<!-- INTERNAL_REVIEW_NOTE -->'
            (root/d['source']['path']).write_bytes(body)
            d['source']['sha256'] = knowledge.sha(body)
            (root/'registry/knowledge.json').write_text(json.dumps({'schemaVersion':1,'documents':[d]}))
            with self.assertRaisesRegex(ValueError,'HTML comment opener'):
                knowledge.read_catalog(root,self.ids)
            d['translations'] = [d['language']]
            (root/'registry/knowledge.json').write_text(json.dumps({'schemaVersion':1,'documents':[d]}))
            with self.assertRaisesRegex(ValueError,'Invalid local knowledge source'):
                knowledge.read_catalog(root,self.ids)

if __name__=='__main__':
    unittest.main()
