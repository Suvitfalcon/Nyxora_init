"""Polling monitor with explicit roots, bounded reads and visible pause controls."""
from pathlib import Path
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
from .documents import files_in, extract, MAX_FILES, ScanSkipped
from .scanner import public_matches, RULE_MAP
from .system import clipboard_text, foreground_app, foreground_hwnd, Metrics
from .screen import ScreenReader
from .rag import rag
from .keyboard import KeystrokeMonitor
from .screenshot_block import ScreenshotBlocker
from .cloud import CloudSync

class Monitor:
    def __init__(self, store):
        self.store=store
        self.stop_event=threading.Event()
        self.force=threading.Event()
        self.control=threading.RLock()
        self.known={}
        self.last_clip=None
        self.last_app=None
        self.last_screen=None
        self.screen=ScreenReader()
        self.screen_tick=0
        self.screen_warned=False
        self.last_screen_text=''      # raw OCR text of the screen (memory only, never written to disk)
        self.last_screen_text_at=0
        self.alert_cooldown={}
        self.keys=KeystrokeMonitor(store,self.control,self._raise_alert)
        self.shots=ScreenshotBlocker()
        self.cloud=CloudSync(store)
        self.metrics=Metrics()
        self.system=self.metrics.sample()
        self.state={"scanning":False,"files_tracked":0,"limit_reached":False,"last_scan":None,"issue":None}
        self.thread=threading.Thread(target=self.run,daemon=True,name='nyxora-monitor')

    # ---- pop-up alert on detection (spawned as its own process) ----
    def _raise_alert(self, source, matches, app=None, cooldown=20):
        if not matches:
            return
        if not self.store.settings().get('popups', True):
            return
        key=tuple(sorted(m['fingerprint'] for m in matches))
        now=time.time()
        last_source,last_time=self.alert_cooldown.get(key,(None,0))
        if last_source==source and now-last_time < cooldown:   # don't repeat the same finding from the same source too fast
            return
        self.alert_cooldown[key]=(source,now)
        rule_ids=[m['rule'] for m in matches]
        labels, seen = [], set()
        for rid in rule_ids:
            name=RULE_MAP.get(rid,{}).get('name',rid)
            if name not in seen:
                seen.add(name); labels.append(name)
        where={'screen':'on your screen','clipboard':'in your clipboard','files':'in a saved file','screenshot':'in the screenshot you uploaded',
               'keystrokes':'in what you are typing'+(f' ({app})' if app else ''),
               'paste':'in the text you are pasting'+(f' into {app}' if app else '')}.get(source,source)
        body="Do not paste this into ChatGPT, Claude or any AI tool. It has been masked and logged."
        if source=='paste':
            body="You just pasted this. If it went into an AI tool, chat or public page, treat the secret as exposed. It has been masked and logged."
        elif source=='keystrokes':
            body="You are typing a secret. Don't send it to an AI tool or commit it; use an environment variable instead. It has been masked and logged."
        # Freeze the window the secret is in (blocks Enter and all input) until acknowledged.
        # Applies to secrets caught live on screen, in the clipboard, or while typing/pasting —
        # e.g. a screenshot holding a key shown in WhatsApp freezes that window. The dashboard
        # 'screenshot' upload and saved 'files' are never frozen.
        freeze_hwnd=0
        if self.store.settings().get('freeze', True) and source in ('screen','clipboard','keystrokes','paste'):
            freeze_hwnd=foreground_hwnd() or 0
        payload={
            'title': f"{len(matches)} possible secret{'s' if len(matches)!=1 else ''} detected {where}.",
            'body': body,
            'findings': labels,
            'guidance': rag.guidance_for_rules(rule_ids),
            'seconds': 15,
            'freeze_hwnd': freeze_hwnd,
        }
        try:
            fd,path=tempfile.mkstemp(suffix='.json', prefix='nyxora-alert-')
            with os.fdopen(fd,'w',encoding='utf-8') as fh:
                json.dump(payload,fh)
            exe=sys.executable
            if os.name=='nt':
                pyw=exe.replace('python.exe','pythonw.exe')
                if os.path.exists(pyw):
                    exe=pyw
            root=str(Path(__file__).resolve().parent.parent)
            subprocess.Popen([exe,'-m','nyxora.alert',path], cwd=root,
                             creationflags=0x08000000 if os.name=='nt' else 0)
        except Exception:
            pass

    def start(self):
        self.thread.start()
        self.cloud.start()

    def run(self):
        tick=0
        while not self.stop_event.is_set():
            try:
                self.system=self.metrics.sample()
                settings=self.store.settings()
                self.keys.sync(settings['keystrokes'] and not settings['paused'])
                self.shots.sync(settings.get('block_screenshots', False) and not settings['paused'])
                if not settings['paused']:
                    self.poll_files(settings)
                    with self.control:
                        current=self.store.settings()
                        if not current['paused']:
                            self.poll_windows(current)
                else:
                    self.last_clip=None
                    self.last_app=None
                tick+=1
                if tick%150==0:
                    self.store.prune()
            except Exception:
                self.state['issue']='A monitoring cycle failed. Check source access or restart Nyxora.'
                self.store.event('system','monitor error','Monitoring cycle failed; no raw error data logged')
            self.stop_event.wait(2)

    def poll_files(self, settings):
        rescan=self.force.is_set()
        self.force.clear()
        self.state.update(scanning=True,limit_reached=False,issue=None)
        roots=[Path(p) for p in settings['folders']]
        root_strings=set(str(p) for p in roots)
        for key,(root,_) in list(self.known.items()):
            if root not in root_strings:
                self.store.unmonitor(key)
                del self.known[key]
        count=0
        for root in roots:
            if not root.is_dir():
                self.state['issue']='A selected folder is unavailable. Existing findings remain open.'
                continue
            present=set()
            complete=True
            try:
                for path in files_in(root):
                    if self.stop_event.is_set():
                        complete=False
                        break
                    current=self.store.settings()
                    if current['paused'] or str(root) not in current['folders']:
                        complete=False
                        break
                    if count>=MAX_FILES:
                        self.state['limit_reached']=True
                        complete=False
                        break
                    count+=1
                    try:
                        # Resolve each path to prevent a symlink/junction from escaping its approved root.
                        if not path.resolve().is_relative_to(root):
                            continue
                        key=str(path)
                        present.add(key)
                        stat=path.stat()
                        stamp=(stat.st_mtime_ns,stat.st_size)
                        previous=self.known.get(key)
                        if not rescan and previous and previous[1]==stamp:
                            continue
                        action='scanned' if rescan else ('modified' if previous else 'created')
                        label=str(root.name+'/'+str(path.relative_to(root)))
                        try:
                            text=extract(path)
                            matches=public_matches(text,self.store.key)
                            del text
                            with self.control:
                                current=self.store.settings()
                                if current['paused'] or str(root) not in current['folders']:
                                    complete=False
                                    break
                                self.store.apply('files',label,key,matches,action)
                                self._raise_alert('files',matches)
                        except ScanSkipped as exc:
                            self.store.event('files','skipped',label+' — '+str(exc))
                        self.known[key]=(str(root),stamp)
                    except OSError:
                        self.state['issue']='Some files could not be read. Check the activity feed.'
                if complete:
                    for key,(known_root,_) in list(self.known.items()):
                        if known_root==str(root) and key not in present:
                            # Only resolve a confirmed deletion, not an excluded/replaced file.
                            with self.control:
                                if self.store.settings()['paused']:
                                    break
                                if not Path(key).exists() and not Path(key).is_symlink():
                                    self.store.apply('files',root.name+'/'+str(Path(key).relative_to(root)),key,[],'deleted')
                                else:
                                    self.store.unmonitor(key)
                                self.known.pop(key,None)
            except OSError:
                self.state['issue']='Could not enumerate a selected folder.'
        self.state.update(scanning=False,files_tracked=len(self.known),last_scan=time.time())

    def poll_windows(self, settings):
        if settings['clipboard']:
            text=clipboard_text()
            if text is not None:
                digest=self.store.digest(text)
                if digest!=self.last_clip:
                    matches=public_matches(text,self.store.key)
                    self.store.apply('clipboard','Windows clipboard','clipboard',matches,'copied')
                    self._raise_alert('clipboard',matches)
                    self.last_clip=digest
                del text
        else:
            self.last_clip=None
        if settings['app_activity']:
            app=foreground_app()
            if app and app!=self.last_app:
                self.store.event('system','app focused',app)
                self.last_app=app
        else:
            self.last_app=None
        if settings['screen']:
            if self.screen.available():
                self.screen_tick+=1
                # OCR is heavy, so only read the screen about every third cycle (~6 seconds).
                if self.screen_tick%3==0:
                    text=self.screen.read()
                    # Keep the raw words in memory so the dashboard can show what was read.
                    self.last_screen_text=text or ''
                    self.last_screen_text_at=time.time()
                    if text:
                        digest=self.store.digest(text)
                        if digest!=self.last_screen:
                            matches=public_matches(text,self.store.key)
                            self.store.apply('screen','On-screen text','screen',matches,'scanned')
                            self._raise_alert('screen',matches)
                            self.last_screen=digest
                    del text
            elif not self.screen_warned:
                self.store.event('system','screen OCR unavailable',self.screen.reason())
                self.screen_warned=True
        else:
            self.last_screen=None
            self.last_screen_text=''

    def stop(self):
        self.stop_event.set()
        self.keys.shutdown()
        self.shots.stop()
        self.cloud.stop()
        if self.thread.is_alive():
            self.thread.join(timeout=10)
