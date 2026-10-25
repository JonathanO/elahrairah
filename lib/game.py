#!/usr/bin/env python3
"""The game: the chat, and `warren serve`. See docs/design.md, Playing.

State is files in $WARREN_STATE, written by `warren`: pack, current (the challenge directory),
incident (when it showed, epoch seconds, or "failed"), events ("<epoch> pass|fail" per check),
vendor/ (the world's components' manuals).

`warren serve` listens three times: the learner's web page (localhost:7000); the world's side
(localhost:7001: the chat, the internet and MCP, read-only), which the bastion reaches as http://internet/;
and host actions (localhost:7002), which only hosts whose component declares them can reach.
"""
import json, os, re, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

root = Path(os.environ['ELAHRAIRAH'])
state = Path(os.environ['WARREN_STATE'])


def read(name):
    try:
        return (state / name).read_text().strip()
    except FileNotFoundError:
        return ''


def seconds(s):  # 0, 40s, 3m, 1h
    n, unit = re.fullmatch(r'(\d+)([smh]?)', s).groups()
    return int(n) * {'': 1, 's': 1, 'm': 60, 'h': 3600}[unit]


def script(text):
    """A challenge's chat file: ([(seconds, who, what)], {'fail': [(who, what)], 'pass': [...]})."""
    timed, replies = [], {'fail': [], 'pass': []}
    for line in text.splitlines():
        if not line.strip() or line.startswith('#'):
            continue
        when, who, what = line.split(None, 2)
        if when in replies:
            replies[when].append((who, what))
        else:
            timed.append((seconds(when), who, what))
    return timed, replies


def messages(text, shown, events, now):
    """What the chat shows at `now`, oldest first: [(epoch, who, what)]. Nothing until the incident shows."""
    if shown is None:
        return []
    timed, replies = script(text)
    out = [(shown + d, who, what) for d, who, what in timed]
    used = {'fail': 0, 'pass': 0}
    for t, kind in events:
        r = replies[kind]
        if r and t >= shown:  # each reply in order, then the last repeats
            out.append((t, *r[min(used[kind], len(r) - 1)]))
            used[kind] += 1
    return sorted(m for m in out if m[0] <= now)


def current_chat():
    c, inc = read('current'), read('incident')
    if not c or not (Path(c) / 'chat').is_file():
        return []
    events = [(int(t), k) for t, k in (l.split() for l in read('events').splitlines())]
    return messages((Path(c) / 'chat').read_text(), int(inc) if inc.isdigit() else None, events, time.time())


def chat_lines():
    return [f'{time.strftime("%H:%M", time.localtime(t))} {who}: {what}' for t, who, what in current_chat()]


def chat(follow):
    seen = 0
    while True:
        lines = chat_lines()
        for l in lines[seen:]:
            print(l, flush=True)
        seen = len(lines)
        if read('incident') == 'failed':
            sys.exit('warren: the incident never showed (trigger failed; see ' + str(state / 'trigger.log') + ')')
        if not follow:
            return
        time.sleep(2)


def pack():
    return Path(read('pack')) if read('pack') else None


def internet():
    """The world's internet, {page: file}: the components' vendor manuals and the pack's site/."""
    pages = {f'vendor/{p.name}': p for p in (state / 'vendor').glob('*.md')}
    site = pack() / 'site' if pack() else None
    if site and site.is_dir():
        pages.update({str(p.relative_to(site)): p for p in site.rglob('*.md')})
    return pages


def page(p):
    return ''.join(l for l in p.read_text().splitlines(True) if not l.startswith('<!-- ELAHRAIRAH CANARY'))


def index():
    return '# The internet\n\n' + ''.join(f'- [{k}]({k})\n' for k in sorted(internet())) + \
        '\nThe company chat: [chat](chat)\n'


# The learner's side. One job (start, check, hint, doctor) at a time; its output is shown as it runs.
job = {'cmd': '', 'running': False, 'output': '', 'code': None}


def run(*args):
    def go():
        p = subprocess.Popen([str(root / 'warren'), *args], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             stdin=subprocess.DEVNULL, text=True)
        for line in p.stdout:
            job['output'] += line
        job.update(running=False, code=p.wait())
    job.update(cmd=' '.join(args), running=True, output='', code=None)
    threading.Thread(target=go, daemon=True).start()


def field(c, name):
    m = re.search(rf'^{name} *= *"(.*)"', (c / 'challenge.toml').read_text(), re.M)
    return m[1] if m else ''


def game_state():
    p = pack()
    cs = sorted(c.parent for c in p.glob('*/challenge.toml')) if p else []
    return {
        'pack': p.name if p else None,
        'welcome': bool(p and (p / 'welcome.md').is_file()),
        'site': sorted(internet()),
        'challenges': [{'id': c.name, **{f: field(c, f) for f in ('title', 'level', 'tier')}} for c in cs],
        'current': Path(read('current')).name if read('current') else None,
        'incident': read('incident') or None,
        'checks': len(read('events').splitlines()),
        'web': [{'port': int(p), 'host': h, 'title': t.replace('_', ' ')}
                for p, h, t in (l.split(None, 2) for l in read('expose').splitlines())],
        'job': job,
    }


def markdown(path):
    """A markdown page by its URL path: intro, welcome, site/<page>."""
    if path == 'intro':
        return root / 'docs' / 'playing.md'
    if pack() and path == 'welcome':
        return pack() / 'welcome.md'
    if path.startswith('site/'):
        return internet().get(path[5:])
    return None


class Handler(BaseHTTPRequestHandler):
    names = ('localhost', '127.0.0.1')

    def send(self, body, ctype='application/json', code=200):
        if ctype == 'application/json':
            body = json.dumps(body)
        body = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header('Content-Type', ctype + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def local(self):  # no DNS rebinding: only our own names
        return self.headers.get('Host', '').split(':')[0] in self.names

    def log_message(self, *args):
        pass


class Learner(Handler):
    def do_GET(self):
        if not self.local():
            return self.send({'error': 'forbidden'}, code=403)
        path = self.path.split('?')[0].strip('/')
        if path == '':
            return self.send((Path(__file__).parent / 'web' / 'index.html').read_bytes(), 'text/html')
        if path == 'api/state':
            return self.send(game_state())
        if path == 'api/chat':
            return self.send([{'t': t, 'who': w, 'what': m} for t, w, m in current_chat()])
        if path.startswith('md/'):
            p = markdown(path[3:])
            if p and p.is_file():
                return self.send(page(p), 'text/markdown')
        self.send({'error': 'not found'}, code=404)

    def do_POST(self):
        # A custom header needs a CORS preflight we never answer, so other sites can't post here.
        if not self.local() or self.headers.get('X-Warren') != '1':
            return self.send({'error': 'forbidden'}, code=403)
        path = self.path.strip('/').split('/')
        if job['running']:
            return self.send({'error': 'busy: ' + job['cmd']}, code=409)
        if path[:2] == ['api', 'start'] and len(path) == 3 and path[2] in [c['id'] for c in game_state()['challenges']]:
            run('start', path[2])
        elif path[:2] == ['api', 'do'] and len(path) == 3 and path[2] in ('check', 'hint', 'doctor'):
            run(path[2])
        else:
            return self.send({'error': 'not found'}, code=404)
        self.send(job)


# MCP tools for the learner's agent: what the learner can see from the bastion, nothing more.
TOOLS = [
    {'name': 'chat', 'description': 'The company chat: what colleagues have said, oldest first.',
     'inputSchema': {'type': 'object', 'properties': {}}},
    {'name': 'internet', 'description': 'Read a page on the internet (vendor documentation and the like). '
     'Without a page, lists them.',
     'inputSchema': {'type': 'object', 'properties': {'page': {'type': 'string', 'description': 'e.g. vendor/foo.md'}}}},
]


def mcp(req):
    """One JSON-RPC request, its response (None for a notification)."""
    method, params = req.get('method'), req.get('params') or {}
    if 'id' not in req:
        return None
    if method == 'initialize':
        result = {'protocolVersion': params.get('protocolVersion', '2025-06-18'), 'capabilities': {'tools': {}},
                  'serverInfo': {'name': 'internet', 'version': '1'}}
    elif method == 'ping':
        result = {}
    elif method == 'tools/list':
        result = {'tools': TOOLS}
    elif method == 'tools/call':
        name, args = params.get('name'), params.get('arguments') or {}
        if name == 'chat':
            text = '\n'.join(chat_lines()) or 'Nothing yet: all quiet.'
        elif name == 'internet':
            p = internet().get(args.get('page') or '')
            text = page(p) if p else index()
        else:
            return {'jsonrpc': '2.0', 'id': req['id'], 'error': {'code': -32602, 'message': f'no tool {name}'}}
        result = {'content': [{'type': 'text', 'text': text}]}
    else:
        return {'jsonrpc': '2.0', 'id': req['id'], 'error': {'code': -32601, 'message': f'no method {method}'}}
    return {'jsonrpc': '2.0', 'id': req['id'], 'result': result}


class World(Handler):
    names = Handler.names + ('internet',)

    def do_GET(self):
        if not self.local():
            return self.send('forbidden\n', 'text/plain', 403)
        path = self.path.split('?')[0].strip('/')
        if path == '':
            return self.send(index(), 'text/markdown')
        if path == 'chat':
            return self.send(''.join(l + '\n' for l in chat_lines()), 'text/plain')
        if path in internet():
            return self.send(page(internet()[path]), 'text/markdown')
        self.send('not found\n', 'text/plain', 404)

    def do_POST(self):  # MCP, streamable HTTP with plain JSON responses
        if not self.local() or self.path.split('?')[0] != '/mcp':
            return self.send('not found\n', 'text/plain', 404)
        try:
            req = json.loads(self.rfile.read(int(self.headers.get('Content-Length', 0))))
        except ValueError:
            return self.send({'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'parse error'}})
        res = [r for r in map(mcp, req) if r] if isinstance(req, list) else mcp(req)
        if not res:
            self.send_response(202)
            self.send_header('Content-Length', '0')
            return self.end_headers()
        self.send(res)


def world_hosts():
    hosts = pack() / 'world' / 'hosts' if pack() else None
    return [l.split()[0] for l in hosts.read_text().splitlines() if l.strip() and not l.startswith('#')] if hosts else []


def incus(*args):
    return subprocess.run(['incus', *args], capture_output=True, text=True, stdin=subprocess.DEVNULL)


class Actions(Handler):
    """A fixed list, for components that act on the world from outside it (a PDU): power a host off,
    on, or cycle it. Never a general way out."""
    names = ('host-actions',)

    def target(self):
        path = self.path.strip('/').split('/')
        if not self.local() or len(path) < 2 or path[0] != 'power' or path[1] not in world_hosts():
            return None
        return path

    def do_GET(self):  # /power/<host>: on|off
        path = self.target()
        if not path or len(path) != 2:
            return self.send('not found\n', 'text/plain', 404)
        st = incus('list', f'^{path[1]}$', '-c', 's', '-f', 'csv').stdout.strip()
        self.send('on\n' if st == 'RUNNING' else 'off\n', 'text/plain')

    def do_POST(self):  # /power/<host>/off|on|cycle
        path = self.target()
        cmd = {'off': ['stop', '--force'], 'on': ['start'], 'cycle': ['restart', '--force']}.get(path[2]) \
            if path and len(path) == 3 else None
        if not cmd:
            return self.send('not found\n', 'text/plain', 404)
        res = incus(*cmd, path[1])
        if res.returncode and cmd[0] == 'restart':  # cycling an outlet that's off just turns it on
            res = incus('start', path[1])
        ok = res.returncode == 0 or 'already' in res.stderr
        self.send('ok\n' if ok else res.stderr, 'text/plain', 200 if ok else 500)


def serve(port):
    for p, h in ((7001, World), (7002, Actions)):
        threading.Thread(target=ThreadingHTTPServer(('127.0.0.1', p), h).serve_forever, daemon=True).start()
    print(f'http://localhost:{port}/  (Ctrl-C to stop)')
    ThreadingHTTPServer(('127.0.0.1', port), Learner).serve_forever()


if __name__ == '__main__':
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == 'chat':
        chat('-f' in args)
    elif cmd == 'serve':
        serve(int(args[0]) if args else 7000)
