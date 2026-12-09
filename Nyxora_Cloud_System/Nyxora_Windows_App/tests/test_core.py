import http.client
import json
from pathlib import Path
import tempfile
import threading
import unittest
from nyxora.scanner import scan_text, public_matches, sanitize, MAX_TEXT
from nyxora.storage import Store
from nyxora.documents import extract, eligible, ScanSkipped
from nyxora.server import App, make_server

FICTIONAL='NyxoraSyntheticValue987654321'

class ScannerTests(unittest.TestCase):
    def test_provider_patterns_and_deduplication(self):
        cases=[('github','ghp_'+'A1b2C3d4'*5),('aws','AKIA'+'A1'*8),
               ('stripe','sk_test_'+'N9y8x7o6'*4),('google','AIza'+'A'*35),
               ('openai','sk-proj-'+'N9y8x7o6'*4),('anthropic','sk-ant-'+'N9y8x7o6'*4),
               ('slack','xoxb-012345678901-012345678901-fictional'),
               ('database','postgres://user:NyxoraSyntheticPassword@localhost/db'),
               ('private-key','-----BEGIN PRIVATE KEY-----'),
               ('jwt','eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.NyxoraSyntheticSignature')]
        for kind,value in cases:
            with self.subTest(kind=kind):
                result=scan_text('API_KEY = "'+value+'"')
                self.assertEqual([x.rule for x in result],[kind])

    def test_json_env_camelcase_and_positions(self):
        for text in ['API_KEY="'+FICTIONAL+'"','{"api_key": "'+FICTIONAL+'"}',"accessToken = '"+FICTIONAL+"'"]:
            self.assertEqual(scan_text(text)[0].value,FICTIONAL)
        result=scan_text('\nAPI_KEY="'+FICTIONAL+'"')[0]
        self.assertEqual((result.line,result.column),(2,10))

    def test_placeholders_and_environment_references(self):
        for value in ['${API_KEY}','YOUR_API_KEY','process.env.API_KEY','os.environ["API_KEY"]','os.getenv("API_KEY")','settings.api_key','config.token']:
            self.assertEqual(scan_text('API_KEY = '+value),[],value)
        self.assertEqual(scan_text('print("ordinary text")'),[])

    def test_limits_and_sanitization(self):
        with self.assertRaises(ValueError): scan_text('x'*(MAX_TEXT+1))
        self.assertNotIn(FICTIONAL,sanitize('API_KEY='+FICTIONAL))
        records=public_matches('API_KEY='+FICTIONAL,b'private-test-key')
        self.assertNotIn(FICTIONAL,json.dumps(records))
        self.assertEqual(len(records[0]['fingerprint']),64)

class StoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.directory=Path(self.temp.name)
        self.store=Store(self.directory)
    def tearDown(self):
        self.store.close();self.temp.cleanup()
    def matches(self):return public_matches('API_KEY='+FICTIONAL,self.store.key)

    def test_raw_values_absent_from_database_responses_and_disk(self):
        self.store.apply('files','config.py','config.py',self.matches())
        snapshot=json.dumps(self.store.snapshot())
        self.assertNotIn(FICTIONAL,snapshot)
        for path in self.directory.iterdir():
            if path.is_file():self.assertNotIn(FICTIONAL.encode(),path.read_bytes())

    def test_dedup_resolve_reopen_ignore(self):
        for _ in range(3):self.store.apply('ide','config.py','id',self.matches())
        state=self.store.snapshot()
        self.assertEqual(len(state['findings']),1)
        self.assertEqual(state['stats']['open'],1)
        fid=state['findings'][0]['id']
        self.store.ignore(fid,True)
        self.store.apply('ide','config.py','id',self.matches())
        self.assertEqual(self.store.snapshot()['findings'][0]['status'],'ignored')
        self.store.apply('ide','config.py','id',[])
        self.assertEqual(self.store.snapshot()['findings'][0]['status'],'resolved')
        self.store.apply('ide','config.py','id',self.matches())
        self.assertEqual(self.store.snapshot()['findings'][0]['status'],'open')

    def test_demo_separation(self):
        self.store.apply('demo','demo','demo',self.matches())
        snapshot=self.store.snapshot()
        self.assertEqual(snapshot['stats']['open'],0)
        self.assertEqual(snapshot['stats']['scans'],0)
        self.store.clear(True)
        self.assertEqual(self.store.snapshot()['findings'],[])

    def test_scoped_pairing_and_revocation(self):
        token=self.store.pair('ide')
        self.assertTrue(self.store.check_token('ide',token))
        self.assertFalse(self.store.check_token('browser',token))
        self.assertNotIn(token,(self.directory/'nyxora.db').read_bytes().decode('latin1'))
        self.store.revoke('ide')
        self.assertFalse(self.store.check_token('ide',token))

class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.base=Path(self.temp.name)
        self.root=self.base/'project';self.root.mkdir()
        self.app=App(self.base/'state')
        self.app.add_folder(str(self.root))
    def tearDown(self):self.app.close();self.temp.cleanup()
    def poll(self):self.app.monitor.poll_files(self.app.store.settings())

    def test_saved_edit_fix_and_delete_lifecycle(self):
        path=self.root/'app.py';path.write_text('API_KEY='+FICTIONAL)
        self.poll();self.assertEqual(self.app.state()['stats']['open'],1)
        path.write_text('API_KEY = os.environ["MY_API_KEY"]')
        self.poll();self.assertEqual(self.app.state()['stats']['resolved'],1)
        path.write_text('API_KEY='+FICTIONAL)
        self.poll();path.unlink();self.poll()
        self.assertEqual(self.app.state()['stats']['open'],0)

    def test_skipped_file_does_not_resolve_prior_finding(self):
        path=self.root/'app.py';path.write_text('API_KEY='+FICTIONAL)
        self.poll();path.write_text('x'*1_000_001);self.poll()
        self.assertEqual(self.app.state()['stats']['open'],1)
        self.assertEqual(self.app.state()['activity'][0]['action'],'skipped')

    def test_pause_and_disabled_root(self):
        path=self.root/'app.py';path.write_text('API_KEY='+FICTIONAL)
        self.app.settings({'paused':True});self.poll()
        self.assertEqual(self.app.state()['stats']['open'],0)
        self.app.settings({'paused':False});self.poll()
        self.app.store.set('folders',[]);self.poll()
        self.assertEqual(self.app.state()['findings'][0]['status'],'unmonitored')

    def test_exclusions_and_utf16(self):
        ignored=self.root/'node_modules';ignored.mkdir()
        (ignored/'token.js').write_text('API_KEY='+FICTIONAL)
        path=self.root/'.env.development';path.write_text('API_KEY='+FICTIONAL,encoding='utf-16')
        self.poll();self.assertEqual(self.app.state()['stats']['open'],1)
        self.assertTrue(eligible(path));self.assertIn(FICTIONAL,extract(path))

    def test_symlink_is_not_followed(self):
        outside=self.base/'outside.py';outside.write_text('API_KEY='+FICTIONAL)
        try:(self.root/'link.py').symlink_to(outside)
        except OSError:self.skipTest('Symbolic links unavailable')
        self.poll();self.assertEqual(self.app.state()['stats']['open'],0)

    def test_overlapping_folders_rejected(self):
        child=self.root/'child';child.mkdir()
        with self.assertRaises(ValueError):self.app.add_folder(str(child))

    def test_docx_extraction(self):
        try:from docx import Document
        except ImportError:self.skipTest('Optional DOCX package unavailable')
        doc=Document();doc.add_paragraph('API_KEY='+FICTIONAL)
        path=self.root/'config.docx';doc.save(path)
        self.assertEqual(scan_text(extract(path))[0].value,FICTIONAL)

    def test_image_only_pdf_is_skipped(self):
        try:from pypdf import PdfWriter
        except ImportError:self.skipTest('Optional PDF package unavailable')
        writer=PdfWriter();writer.add_blank_page(width=100,height=100)
        path=self.root/'blank.pdf'
        with path.open('wb') as output:writer.write(output)
        with self.assertRaises(ScanSkipped):extract(path)

class HTTPTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.app=App(Path(self.temp.name)/'state')
        self.server=make_server(self.app,0);self.port=self.server.server_port
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
    def tearDown(self):
        self.server.shutdown();self.server.server_close();self.thread.join();self.app.close();self.temp.cleanup()
    def req(self,path,body=None,token='admin',headers=None):
        connection=http.client.HTTPConnection('127.0.0.1',self.port,timeout=5)
        hs={'Content-Type':'application/json'}
        if token:hs['Authorization']='Bearer '+(self.app.admin_token if token=='admin' else token)
        hs.update(headers or {})
        connection.request('GET' if body is None else 'POST',path,body=None if body is None else json.dumps(body),headers=hs)
        response=connection.getresponse();status=response.status;data=response.read();connection.close()
        try:data=json.loads(data)
        except ValueError:pass
        return status,data
    def pair(self,source='ide'):
        return self.req('/api/pair',{'source':source})[1]['token']
    def payload(self):
        return {'context':'test-doc','resource':'config.py','findings':public_matches('API_KEY='+FICTIONAL,b'test-key')}

    def test_unauthorized_and_cross_origin_access(self):
        self.assertEqual(self.req('/api/state',token=None)[0],401)
        self.assertEqual(self.req('/api/state',headers={'Origin':'https://evil.example'})[0],403)
        self.assertEqual(self.req('/api/state',headers={'Host':'evil.example'})[0],403)
        self.assertEqual(self.req('/api/state')[0],200)

    def test_companion_scope_cannot_read_dashboard_or_change_settings(self):
        token=self.pair()
        self.assertEqual(self.req('/api/state',token=token)[0],401)
        self.assertEqual(self.req('/api/settings',{'clipboard':True},token=token)[0],401)
        self.assertEqual(self.req('/api/ingest',self.payload(),token=token)[0],200)
        self.assertEqual(self.req('/api/state')[1]['stats']['open'],1)

    def test_pause_and_revoke(self):
        token=self.pair();self.req('/api/settings',{'paused':True})
        response=self.req('/api/ingest',self.payload(),token=token)[1]
        self.assertTrue(response['paused']);self.assertEqual(self.app.state()['stats']['open'],0)
        self.req('/api/revoke',{'source':'ide'})
        self.assertEqual(self.req('/api/ingest',self.payload(),token=token)[0],401)

    def test_invalid_payload_rejected_and_extra_raw_fields_discarded(self):
        token=self.pair();payload=self.payload()
        payload['findings'][0]['rule']='unknown'
        self.assertEqual(self.req('/api/ingest',payload,token=token)[0],400)
        payload=self.payload();payload['findings'][0]['value']=FICTIONAL
        self.assertEqual(self.req('/api/ingest',payload,token=token)[0],200)
        self.assertNotIn(FICTIONAL,json.dumps(self.app.state()))

    def test_manual_scan_export_and_browser_origin_privacy(self):
        self.assertEqual(self.req('/api/scan',{'text':'API_KEY='+FICTIONAL})[1]['count'],1)
        self.assertNotIn(FICTIONAL,json.dumps(self.req('/api/export')[1]))
        token=self.pair('browser');payload=self.payload()
        payload['resource']='https://user:password@example.com/prompt?token=private#fragment'
        self.req('/api/ingest',payload,token=token)
        row=next(f for f in self.app.state()['findings'] if f['source']=='browser')
        self.assertEqual(row['resource'],'https://example.com')

    def test_stale_scan_cannot_reopen_newer_clean_result(self):
        token=self.pair();payload=self.payload();payload['sequence']=1
        self.req('/api/ingest',payload,token=token)
        self.req('/api/ingest',{**payload,'sequence':3,'findings':[]},token=token)
        self.req('/api/ingest',{**payload,'sequence':2},token=token)
        self.assertEqual(self.app.state()['stats']['open'],0)

    def test_static_assets_and_clear_confirmation(self):
        for path in ['/','/app.js','/style.css','/logo.svg']:
            self.assertEqual(self.req(path,token=None)[0],200)
        self.assertEqual(self.req('/../../nyxora/storage.py',token=None)[0],404)
        self.assertEqual(self.req('/api/clear',{})[0],400)

if __name__=='__main__':unittest.main(verbosity=2)
