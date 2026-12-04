# AC Python 3.3-compatible asynchronous polling and command transport.
import json
import time
import threading
import queue
import urllib.request
import urllib.error
import ssl
import os
import urllib.parse

class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class Client:
    def __init__(self, url, token):
        self.url = url.rstrip('/')
        self.token = token
        # Verify certificates even in older embedded Python versions.
        if urllib.parse.urlsplit(self.url).scheme != 'https':
            raise ValueError('Use HTTPS para o Worker')
        cafile = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cacert.pem')
        if hasattr(ssl, 'create_default_context'):
            context = ssl.create_default_context(cafile=cafile)
        else:
            context = ssl.SSLContext(ssl.PROTOCOL_TLSv1_2)
            context.verify_mode = ssl.CERT_REQUIRED
            context.load_verify_locations(cafile)
        self.opener = urllib.request.build_opener(NoRedirect(), urllib.request.HTTPSHandler(context=context, check_hostname=True))
        self.lock = threading.Lock()
        self.commands = queue.Queue(maxsize=1)
        self.state = None
        self.last = 0.
        self.poll_interval = 2.0
        self.authorized = False
        self.message = 'Conectando...'
        self.running = True
        self.thread = threading.Thread(target=self.run)
        self.thread.daemon = True
        self.thread.start()
    def request(self, path, data=None, auth=False):
        headers = {'Accept':'application/json'}
        if auth: headers['Authorization'] = 'Bearer ' + self.token
        body = None
        if data is not None:
            headers['Content-Type'] = 'application/json'
            body = json.dumps(data).encode('utf-8')
        req = urllib.request.Request(self.url+path, data=body, headers=headers)
        with self.opener.open(req, timeout=2.0) as r:
            return json.loads(r.read().decode('utf-8'))
    def send(self, category, action):
        with self.lock:
            if not self.authorized or time.monotonic()-self.last > 3.0:
                self.message='Sem autorização ou conexão'; return False
            self.message='Enviando...'
        try: self.commands.put_nowait((category,action,time.monotonic())); return True
        except queue.Full:
            with self.lock: self.message='Aguarde o comando anterior'
            return False
    def snapshot(self):
        with self.lock:
            return self.state, time.monotonic()-self.last <= self.poll_interval + 2.5, self.authorized, self.message
    def run(self):
        next_check=0.
        while self.running:
            try:
                if self.token and time.monotonic() >= next_check:
                    ok=False
                    try: ok=bool(self.request('/admin/check',auth=True).get('authorized'))
                    except Exception: pass
                    with self.lock: self.authorized=ok
                    next_check=time.monotonic()+5.
                try: command=self.commands.get_nowait()
                except queue.Empty: command=None
                if command:
                    try:
                        if time.monotonic()-command[2]>2.0: raise ValueError('Comando expirado; reenvie')
                        result=self.request('/admin/command',{'category':command[0],'action':command[1]},True)
                        with self.lock:
                            self.state=result; self.last=time.monotonic(); self.message='Comando confirmado'
                    except Exception as e:
                        with self.lock: self.message='Comando não confirmado: '+str(e)[:85]
                result=self.request('/state')
                if not isinstance(result.get('categories'),dict): raise ValueError('Invalid state')
                with self.lock:
                    self.state=result; self.last=time.monotonic()
                    phases=[v.get('phase') for v in result['categories'].values()]
                    self.poll_interval = 1.0 if any(p in ('formation','aborted') for p in phases) or any(v.get('limit') for v in result['categories'].values()) else (5.0 if phases and all(p=='green' for p in phases) else 2.0)
            except Exception:
                with self.lock: self.message='Sem conexão com Race Control'; self.last=0.
            time.sleep(self.poll_interval)
    def close(self): self.running=False
