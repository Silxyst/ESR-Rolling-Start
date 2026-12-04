#!/usr/bin/env python3
"""ESR race control relay. Python 3.8+; no external dependencies."""
import argparse
import hmac
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

class RaceControl:
    def __init__(self, config):
        self.token = config['admin_token']
        if not isinstance(self.token, str) or len(self.token) < 16 or self.token == 'CHANGE_THIS_TO_A_LONG_RANDOM_TOKEN':
            raise ValueError('Set a private admin_token of at least 16 characters in server_config.json')
        cats = config['categories']
        if not isinstance(cats, list) or not cats or len(set(cats)) != len(cats) or 'ALL' in cats:
            raise ValueError('categories must be unique and nonempty; ALL is reserved')
        self.drivers = config.get('drivers', {})
        self.models = config.get('car_models', {})
        self.grid = config.get('grid', {})
        for cat in list(self.drivers.values()) + list(self.models.values()) + list(self.grid):
            if cat not in cats:
                raise ValueError('Unknown category: ' + cat)
        self.lock = threading.Lock()
        self.revision = 0
        self.categories = {c: {'phase': 'idle', 'limit': False, 'revision': 0, 'formation_id': 0} for c in cats}

    def authorized(self, header):
        return hmac.compare_digest(header.encode('utf-8'), ('Bearer ' + self.token).encode('utf-8'))

    def snapshot(self):
        with self.lock:
            return {'revision': self.revision, 'categories': {k: dict(v) for k,v in self.categories.items()},
                    'drivers': self.drivers, 'car_models': self.models, 'grid': self.grid}

    def command(self, category, action):
        if category != 'ALL' and category not in self.categories:
            raise ValueError('Unknown category')
        if action not in ('formation', 'limit_on', 'limit_off', 'green', 'abort', 'reset'):
            raise ValueError('Unknown action')
        with self.lock:
            targets = list(self.categories) if category == 'ALL' else [category]
            if action == 'green' and any(self.categories[c]['phase'] != 'formation' for c in targets):
                raise ValueError('Start or restart formation before green; select unreleased classes separately')
            self.revision += 1
            for c in targets:
                s = self.categories[c]
                if action == 'formation':
                    s.update(phase='formation', limit=True, formation_id=self.revision)
                elif action == 'limit_on':
                    s['limit'] = True
                elif action == 'limit_off':
                    s['limit'] = False
                elif action == 'green':
                    s.update(phase='green', limit=False)
                elif action == 'abort':
                    # Abort only unreleased classes. Never cancel an already released class.
                    if s['phase'] == 'green':
                        continue
                    s.update(phase='aborted', limit=True)
                elif action == 'reset':
                    s.update(phase='idle', limit=False, formation_id=self.revision)
                s['revision'] = self.revision
        return self.snapshot()

class Handler(BaseHTTPRequestHandler):
    def reply(self, status, data):
        b = json.dumps(data, ensure_ascii=True).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type','application/json')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(b)))
        self.end_headers()
        self.wfile.write(b)
    def do_GET(self):
        path = urlsplit(self.path).path
        if path == '/state':
            self.reply(200,self.server.control.snapshot())
        elif path == '/admin/check':
            self.reply(200 if self.server.control.authorized(self.headers.get('Authorization','')) else 403,
                       {'authorized':self.server.control.authorized(self.headers.get('Authorization',''))})
        else:
            self.reply(404,{'error':'Not found'})
    def do_POST(self):
        if urlsplit(self.path).path != '/admin/command':
            self.reply(404,{'error':'Not found'}); return
        if not self.server.control.authorized(self.headers.get('Authorization','')):
            self.reply(403,{'error':'Unauthorized'}); return
        try:
            n = int(self.headers.get('Content-Length','0'))
            if not 0 < n <= 4096:
                raise ValueError('Invalid body size')
            data = json.loads(self.rfile.read(n).decode('utf-8'))
            result = self.server.control.command(data['category'],data['action'])
            self.reply(200,result)
        except (ValueError, KeyError, TypeError) as e:
            self.reply(400,{'error':str(e)})
    def log_message(self, fmt, *args):
        pass  # avoid logging requests or credentials

def main():
    p=argparse.ArgumentParser(); p.add_argument('--config',default=os.path.join(os.path.dirname(__file__),'server_config.json')); p.add_argument('--bind',default='127.0.0.1'); p.add_argument('--port',type=int,default=8765); args=p.parse_args()
    with open(args.config,encoding='utf-8') as f: cfg=json.load(f)
    server=ThreadingHTTPServer((args.bind,args.port),Handler); server.control=RaceControl(cfg)
    print('ESR control listening on %s:%s' % (args.bind,args.port),flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=='__main__': main()
