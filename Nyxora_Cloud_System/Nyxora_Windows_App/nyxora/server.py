"""Loopback-only dashboard API with separate, scoped companion credentials."""
from __future__ import annotations
import base64
import csv
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import io
import json
import os
from pathlib import Path
import secrets
import threading
import time
from urllib.parse import urlsplit
from .monitor import Monitor
from .scanner import ROOT, RULES, RULE_MAP, public_matches, validate_matches
from .storage import Store, data_directory

class App:
    def __init__(self, directory=None):
        self.store=Store(Path(directory) if directory else data_directory())
        self.monitor=Monitor(self.store)
        self.admin_token=secrets.token_urlsafe(32)
        self.rate={}
        self.rate_lock=threading.Lock()
        self.sequences={}
        self._ensure_login()

    # ---- local sign-in credentials (stored hashed; raw password only shown once) ----
    def _ensure_login(self):
        import hashlib
        if not self.store.get('admin_pass_hash'):
            password=secrets.token_urlsafe(6)
            salt=secrets.token_hex(16)
            self.store.set('admin_user','admin')
            self.store.set('admin_salt',salt)
            self.store.set('admin_pass_hash',hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),120_000).hex())
            try:
                creds=(ROOT/'NYXORA_LOGIN.txt')
                creds.write_text("Nyxora dashboard sign-in\n========================\n"
                                 f"username: admin\npassword: {password}\n\n"
                                 "Change it by deleting the stored database and restarting (a new one is generated).\n",
                                 encoding='utf-8')
            except Exception:
                pass
            print('='*52)
            print('  Nyxora dashboard login   ->   user: admin   password: '+password)
            print('  (also saved to NYXORA_LOGIN.txt)')
            print('='*52)

    def check_login(self, user, password):
        import hashlib
        if not isinstance(user,str) or not isinstance(password,str):
            return False
        salt=self.store.get('admin_salt','')
        want=self.store.get('admin_pass_hash','')
        if not salt or not want:
            return False
        got=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(salt),120_000).hex()
        return secrets.compare_digest(user,self.store.get('admin_user','admin')) and secrets.compare_digest(got,want)

    def state(self):
        data=self.store.snapshot()
        settings=self.store.settings()
        # Folder paths are local configuration, never text-buffer contents.
        data.update(settings=settings,system=self.monitor.system,monitor=self.monitor.state.copy(),
                    rules=RULES,version='2.0.0',paired={s:bool(self.store.get(s+'_token_hash')) for s in ('browser','ide')})
        return data

    def ingest(self, source, body):
        if self.store.settings()['paused'] or not self.store.get(source,False):
            return {"ok":True,"paused":True}
        context=body.get('context'); resource=body.get('resource')
        if not isinstance(context,str) or not 1<=len(context)<=512 or not isinstance(resource,str) or len(resource)>512:
            raise ValueError('Invalid source context.')
        if source=='browser':
            parsed=urlsplit(resource)
            if parsed.scheme not in ('http','https') or not parsed.hostname:
                raise ValueError('Browser source must be a website origin.')
            resource=parsed.scheme+'://'+parsed.hostname  # no URL query, path, password or fragment
        matches=validate_matches(body.get('findings'))
        sequence=body.get('sequence',0)
        if type(sequence) is not int or not 0<=sequence<9_007_199_254_740_991:
            raise ValueError('Invalid scan sequence.')
        with self.monitor.control:
            settings=self.store.settings()
            if settings['paused'] or not settings[source]:
                return {"ok":True,"paused":True}
            seq_key=self.store.digest(source+'\0'+context)
            if sequence and sequence<=self.sequences.get(seq_key,0):
                return {"ok":True,"stale":True,"count":len(matches)}
            if sequence:
                if len(self.sequences)>=10000:
                    self.sequences.pop(next(iter(self.sequences)))
                self.sequences[seq_key]=sequence
            count=self.store.apply(source,resource,context,matches,'edited')
        return {"ok":True,"count":count,"paused":False}

    def settings(self, body):
        if not isinstance(body,dict) or set(body)-{'paused','clipboard','app_activity','browser','ide','screen','keystrokes','popups','freeze','block_screenshots','retention_days'}:
            raise ValueError('Unknown setting.')
        for k,v in body.items():
            if k=='retention_days':
                if type(v) is not int or v not in (1,7,30):
                    raise ValueError('Retention must be 1, 7 or 30 days.')
            elif type(v) is not bool:
                raise ValueError('Settings must be true or false.')
            if k in ('clipboard','app_activity','keystrokes') and v and os.name!='nt':
                raise ValueError('This source requires Windows.')
        with self.monitor.control:
            for k,v in body.items():
                self.store.set(k,v)
            self.store.event('system','settings updated',', '.join(body.keys()))
        return {"ok":True}

    def add_folder(self, value):
        if not isinstance(value,str) or not value.strip():
            raise ValueError('Enter an absolute local folder path.')
        path=Path(value.strip().strip('"')).expanduser()
        if not path.is_absolute() or not path.is_dir() or path.is_symlink() or getattr(path,'is_junction',lambda:False)():
            raise ValueError('Choose an existing absolute folder, not a symbolic link.')
        path=path.resolve()
        if path==Path(path.anchor):
            raise ValueError('Select a project folder rather than a whole drive.')
        if path==self.store.directory.resolve() or path.is_relative_to(self.store.directory.resolve()) or self.store.directory.resolve().is_relative_to(path):
            raise ValueError('Select a project folder outside Nyxora’s application data.')
        with self.monitor.control:
            folders=self.store.get('folders',[])
            if len(folders)>=20:
                raise ValueError('Limit: 20 selected folders.')
            if any(path.is_relative_to(Path(p)) or Path(p).is_relative_to(path) for p in folders):
                raise ValueError('This folder overlaps an existing monitored folder.')
            folders.append(str(path))
            self.store.set('folders',folders)
            self.monitor.force.set()
            self.store.event('system','folder added',path.name)
        return {"ok":True}

    def demo(self):
        # Deliberately synthetic token-shaped strings, never valid credentials.
        fixtures=[('demo-config.py','API_KEY = "NyxoraSyntheticValue987654321"'),
                  ('demo-browser-prompt','ghp_'+'0123456789'*4),
                  ('demo-private-key.txt','-----BEGIN PRIVATE KEY-----')]
        for name,text in fixtures:
            self.store.apply('demo',name,name,public_matches(text,self.store.key),'sample scanned')
        return {"ok":True,"count":3}

    def scan_image(self, image):
        """OCR an uploaded screenshot on-device and block it if it contains a secret.

        The image is read in memory, run through the same on-device OCR as the live
        screen source, and scanned with the local rules. Only masked finding metadata is
        stored; the image bytes and extracted text are discarded immediately. A screenshot
        that holds a secret is reported as blocked so it is never shared onward.
        """
        reader=self.monitor.screen
        if not getattr(reader,'backend',None):
            return {"available":False,"reason":reader.reason() or "No OCR engine installed."}
        raw=image if isinstance(image,str) else ''
        if raw.startswith('data:'):
            raw=raw.split(',',1)[1] if ',' in raw else ''
        try:
            blob=base64.b64decode(raw)
        except Exception:
            raise ValueError('Could not read the image data.')
        if not blob or len(blob)>12_000_000:
            raise ValueError('Image is empty or too large (max 8 MB).')
        try:
            from PIL import Image
            img=Image.open(io.BytesIO(blob))
            img.load()
        except Exception:
            raise ValueError('That file is not a readable image.')
        try:
            text=reader.ocr_image(img) or ''
        finally:
            img.close()
            del img, blob
        matches=public_matches(text,self.store.key)
        chars=len(text)
        del text
        labels,seen=[],set()
        for m in matches:
            name=RULE_MAP.get(m['rule'],{}).get('name',m['rule'])
            if name not in seen:
                seen.add(name); labels.append(name)
        blocked=bool(matches)
        self.store.apply('screenshot','Uploaded screenshot','screenshot',matches,'blocked' if blocked else 'allowed')
        if blocked:
            self.monitor._raise_alert('screenshot',matches,cooldown=0)
        return {"available":True,"blocked":blocked,"count":len(matches),"findings":labels,"chars":chars}

    def close(self):
        self.monitor.stop()
        self.store.close()

class Server(ThreadingHTTPServer):
    daemon_threads=True
    allow_reuse_address=False
    request_queue_size=32

def make_server(app, port=8765):
    class Handler(BaseHTTPRequestHandler):
        server_version='Nyxora'
        sys_version=''

        def setup(self):
            super().setup()
            self.connection.settimeout(10)

        def log_message(self, *_):
            pass  # No request paths, bodies or authorization values enter a log.

        def valid_host(self):
            port=self.server.server_port
            return self.headers.get('Host','') in (f'127.0.0.1:{port}',f'localhost:{port}')

        def origin_allowed(self, companion=False):
            origin=self.headers.get('Origin')
            if not origin:
                return True
            port=self.server.server_port
            if origin in (f'http://127.0.0.1:{port}',f'http://localhost:{port}'):
                return True
            return companion and origin.startswith('chrome-extension://') and len(origin)==len('chrome-extension://')+32

        def respond(self, status, body, content_type='application/json; charset=utf-8'):
            data=json.dumps(body,ensure_ascii=True).encode() if not isinstance(body,bytes) else body
            self.send_response(status)
            self.send_header('Content-Type',content_type)
            self.send_header('Content-Length',str(len(data)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('X-Frame-Options','DENY')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
            origin=self.headers.get('Origin')
            if origin and self.origin_allowed(companion=True):
                self.send_header('Access-Control-Allow-Origin',origin)
                self.send_header('Vary','Origin')
                self.send_header('Access-Control-Allow-Headers','Content-Type, Authorization')
                self.send_header('Access-Control-Allow-Methods','GET, POST, OPTIONS')
            self.end_headers()
            try:
                self.wfile.write(data)
            except (BrokenPipeError,ConnectionResetError):
                pass

        def authorize(self, companion=False):
            if not self.valid_host() or not self.origin_allowed(companion):
                self.respond(403,{"error":"Origin or Host is not allowed."})
                return None
            header=self.headers.get('Authorization','')
            token=header[7:] if header.startswith('Bearer ') and len(header)<256 else ''
            if not companion and token.isascii() and secrets.compare_digest(token,app.admin_token):
                return 'admin'
            if companion:
                for source in ('browser','ide'):
                    if app.store.check_token(source,token):
                        with app.rate_lock:
                            now=time.monotonic()
                            previous,count=app.rate.get(source,(now,0))
                            if now-previous>1:
                                previous,count=now,0
                            app.rate[source]=(previous,count+1)
                            if count>=25:
                                self.respond(429,{"error":"Too many requests; retry shortly."})
                                return None
                        return source
            self.respond(401,{"error":"Pair with the running Nyxora app first."})
            return None

        def do_OPTIONS(self):
            if not self.valid_host() or not self.origin_allowed(True):
                return self.respond(403,{"error":"Origin not allowed."})
            self.respond(204,b'')

        def do_GET(self):
            route=urlsplit(self.path).path
            if not self.valid_host():
                return self.respond(403,{"error":"Host not allowed."})
            if route.startswith('/api/'):
                source=self.authorize(route=='/api/ping')
                if not source:
                    return
                if route=='/api/ping':
                    app.store.seen(source)
                    settings=app.store.settings()
                    return self.respond(200,{"ok":True,"paused":settings['paused'] or not settings[source]})
                if route=='/api/state':
                    return self.respond(200,app.state())
                if route=='/api/screen_text':
                    m=app.monitor
                    return self.respond(200,{"enabled":app.store.settings()['screen'],
                        "available":m.screen.available(),"reason":m.screen.reason(),
                        "text":m.last_screen_text,"at":m.last_screen_text_at})
                if route=='/api/export':
                    snapshot=app.store.snapshot()
                    return self.respond(200,{"version":"2.0.0","exported_at":time.time(),"total":snapshot['findings_total'],"limit":2000,"findings":snapshot['findings']})
                if route=='/api/export.csv':
                    output=io.StringIO(newline='')
                    writer=csv.writer(output)
                    fields=['source','resource','name','severity','line','status','masked']
                    writer.writerow(fields)
                    for f in app.store.snapshot()['findings']:
                        row=[]
                        for k in fields:
                            v=str(f[k])
                            row.append("'"+v if v.lstrip().startswith(('=','+','-','@','\t','\r')) else v)
                        writer.writerow(row)
                    return self.respond(200,output.getvalue().encode('utf-8-sig'),'text/csv; charset=utf-8')
                return self.respond(404,{"error":"Route not found."})
            # Public sign-in assets (no token needed to view the login page).
            public={'/login':('login.html','text/html; charset=utf-8'),'/login.css':('login.css','text/css; charset=utf-8'),
                    '/login.js':('login.js','text/javascript; charset=utf-8'),'/logo.svg':('logo.svg','image/svg+xml')}
            if route in public:
                a=public[route]
                return self.respond(200,(ROOT/'web'/a[0]).read_bytes(),a[1])
            # The dashboard itself is gated: without a valid session cookie, show the login page.
            if route=='/' and not self._has_session():
                return self.respond(200,(ROOT/'web'/'login.html').read_bytes(),'text/html; charset=utf-8')
            assets={'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8'),'/logo.svg':('logo.svg','image/svg+xml')}
            asset=assets.get(route)
            if not asset:
                return self.respond(404,b'Not found','text/plain')
            self.respond(200,(ROOT/'web'/asset[0]).read_bytes(),asset[1])

        def _has_session(self):
            cookie=self.headers.get('Cookie','')
            for part in cookie.split(';'):
                if part.strip().startswith('nyx_auth='):
                    val=part.strip()[len('nyx_auth='):]
                    return val.isascii() and secrets.compare_digest(val,app.admin_token)
            return False

        def do_POST(self):
            route=urlsplit(self.path).path
            # Sign-in is public (it is the thing that grants the token). Loopback host check still applies.
            if route=='/api/login':
                if not self.valid_host() or not self.origin_allowed(False):
                    return self.respond(403,{"error":"Origin or Host is not allowed."})
                try:
                    length=int(self.headers.get('Content-Length','0'))
                    if not 0<length<=4096 or self.headers.get('Content-Type','').split(';')[0]!='application/json':
                        return self.respond(400,{"error":"Invalid request."})
                    body=json.loads(self.rfile.read(length))
                except Exception:
                    return self.respond(400,{"error":"Invalid request."})
                time.sleep(0.3)
                if not isinstance(body,dict) or not app.check_login(body.get('username'),body.get('password')):
                    return self.respond(401,{"error":"Invalid username or password."})
                # Hand back the API token and set a session cookie that gates the dashboard page.
                data=json.dumps({"token":app.admin_token}).encode()
                self.send_response(200)
                self.send_header('Content-Type','application/json; charset=utf-8')
                self.send_header('Content-Length',str(len(data)))
                self.send_header('Set-Cookie','nyx_auth='+app.admin_token+'; Path=/; HttpOnly; SameSite=Strict; Max-Age=86400')
                self.end_headers()
                try: self.wfile.write(data)
                except Exception: pass
                return
            source=self.authorize(route=='/api/ingest')
            if not source:
                return
            try:
                if self.headers.get('Transfer-Encoding'):
                    return self.respond(400,{"error":"Chunked bodies are not supported."})
                length=int(self.headers.get('Content-Length','0'))
                max_len=15_000_000 if route=='/api/scan_image' else 1_100_000
                if not 0<length<=max_len:
                    return self.respond(413,{"error":"Request size limit exceeded."})
                if self.headers.get('Content-Type','').split(';')[0]!='application/json':
                    return self.respond(415,{"error":"Use application/json."})
                body=json.loads(self.rfile.read(length))
                if not isinstance(body,dict):
                    raise ValueError('Expected a JSON object.')
                if route=='/api/ingest':
                    return self.respond(200,app.ingest(source,body))
                if route=='/api/settings':
                    return self.respond(200,app.settings(body))
                if route=='/api/folders/add':
                    return self.respond(200,app.add_folder(body.get('path')))
                if route=='/api/folders/remove':
                    with app.monitor.control:
                        folders=app.store.get('folders',[])
                        if body.get('path') not in folders:
                            raise ValueError('Folder not found.')
                        folders.remove(body['path'])
                        app.store.set('folders',folders)
                        app.monitor.force.set()
                    return self.respond(200,{"ok":True})
                if route=='/api/rescan':
                    if app.store.settings()['paused']:
                        raise ValueError('Resume monitoring before scanning folders.')
                    app.monitor.force.set()
                    return self.respond(200,{"ok":True})
                if route=='/api/scan':
                    text=body.get('text')
                    if not isinstance(text,str):
                        raise ValueError('Provide text to scan.')
                    count=app.store.apply('manual','Quick scan','manual',public_matches(text,app.store.key))
                    return self.respond(200,{"ok":True,"count":count})
                if route=='/api/scan_image':
                    return self.respond(200,app.scan_image(body.get('image')))
                if route=='/api/rag/ask':
                    from .rag import rag
                    q=body.get('question')
                    if not isinstance(q,str) or not 1<=len(q)<=1000:
                        raise ValueError('Ask a question (1-1000 characters).')
                    return self.respond(200,rag.ask(q))
                if route=='/api/pair':
                    target=body.get('source')
                    if target not in ('browser','ide'):
                        raise ValueError('Unknown companion.')
                    token=app.store.pair(target)
                    app.store.set(target,True)
                    return self.respond(200,{"token":token})
                if route=='/api/revoke':
                    target=body.get('source')
                    if target not in ('browser','ide'):
                        raise ValueError('Unknown companion.')
                    app.store.revoke(target)
                    app.store.set(target,False)
                    return self.respond(200,{"ok":True})
                if route=='/api/finding':
                    if type(body.get('ignored')) is not bool or not app.store.ignore(str(body.get('id')),body['ignored']):
                        raise ValueError('This finding can no longer be changed.')
                    return self.respond(200,{"ok":True})
                if route=='/api/demo':
                    return self.respond(200,app.demo())
                if route=='/api/clear':
                    if body.get('confirm')!='clear':
                        raise ValueError('Explicit confirmation required.')
                    with app.monitor.control:
                        app.store.clear(body.get('demo_only') is True)
                        if not body.get('demo_only'):
                            app.monitor.known.clear()
                            app.monitor.last_clip=None
                            app.monitor.force.set()
                    return self.respond(200,{"ok":True})
                self.respond(404,{"error":"Route not found."})
            except (ValueError,TypeError,KeyError,UnicodeError):
                # Validation details are fixed messages; never echo request bodies or OS errors.
                self.respond(400,{"error":"Request could not be accepted. Check the path, source, size, or setting and try again."})
            except Exception:
                self.respond(500,{"error":"Local operation failed. Check source access and try again."})
    return Server(('127.0.0.1',port),Handler)
