#!/usr/bin/env python3
"""The game: the chat, and `warren serve`. See docs/design.md, Playing.

State is files in $WARREN_STATE, written by `warren`: pack, current (the challenge directory),
incident (when it showed, epoch seconds, or "failed"), events ("<epoch> pass|fail" per check),
vendor/ (the world's components' manuals), actions/<host> (a component's host actions token, then what its
`actions` file declares). Written here: posts (what the world has said in the chat, a JSON object a line),
settings/<host>.json (what a component keeps across resets).

`warren serve` listens three times: the learner's web page (localhost:7000, and the world's web sites as
<name>.localhost:7000, through the bastion); the world's side
(localhost:7001: the chat, the internet and MCP, read-only), which the bastion reaches as http://internet/;
and host actions (localhost:7002), which only hosts whose component declares them can reach.
"""
import html, http.client, json, os, pty, re, select, socket, ssl, subprocess, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import pack as pack_files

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
    """A challenge's chat file: ([(seconds, who, what)], {'fail': [(who, what)], 'pass': [...], 'back': [...]})."""
    timed, replies = [], {'fail': [], 'pass': [], 'back': []}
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
    # Once it's back (people notice, or a check passes), nobody's still ringing about it.
    over = min((t for t, kind in events if kind in ('pass', 'back') and t >= shown), default=None)
    out = [(shown + d, who, what) for d, who, what in timed if over is None or shown + d < over]
    used = {'fail': 0, 'pass': 0, 'back': 0}
    for t, kind in events:
        r = replies[kind]
        if r and t >= shown:  # each reply in order, then the last repeats
            out.append((t, *r[min(used[kind], len(r) - 1)]))
            used[kind] += 1
    return sorted(m for m in out if m[0] <= now)


def posts():
    """What the world has said in the chat since the last reset (host actions, POST /chat): [(epoch, who, what)]."""
    out = []
    for l in read('posts').splitlines():
        try:
            p = json.loads(l)
            out.append((p['t'], p['who'], p['what']))
        except (ValueError, KeyError):
            pass
    return out


def current_chat():
    """[(epoch, who, what, alert)], oldest first: the incident's people, and the world's alerts (also while exploring)."""
    c, inc = read('current'), read('incident')
    text = pack_files.read(c, 'chat') if c else None  # built packs keep it scrambled
    said = []
    if text:
        events = [(int(t), k) for t, k in (l.split() for l in read('events').splitlines())]
        if read('recovered').isdigit():  # people noticed it's back
            events.append((int(read('recovered')), 'back'))
        said = messages(text, int(inc) if inc.isdigit() else None, events, time.time())
    return sorted([(*m, False) for m in said] + [(*p, True) for p in posts()], key=lambda m: m[0])


def chat_lines():
    return [f'{time.strftime("%H:%M", time.localtime(t))} {"[alert] " if alert else ""}{who}: {what}'
            for t, who, what, alert in current_chat()]


POST_RATE, POST_LEN, SETTINGS_MAX = 6, 300, 64 * 1024


def post(host, who, what, now):
    """The world says something in the chat: None, or why not (a string)."""
    if not re.fullmatch(r'[A-Za-z0-9_.-]{1,24}', who or ''):
        return 'who: one word, at most 24 letters, digits, _ . -'
    what = (what or '').strip()
    if not what or '\n' in what or len(what) > POST_LEN:
        return f'what: one line, at most {POST_LEN} characters'
    recent = 0
    for l in read('posts').splitlines():
        try:
            p = json.loads(l)
        except ValueError:
            continue
        recent += p.get('host') == host and p.get('t', 0) > now - 60
    if recent >= POST_RATE:
        return f'too many: at most {POST_RATE} a minute'
    with open(state / 'posts', 'a') as f:
        f.write(json.dumps({'t': int(now), 'host': host, 'who': who, 'what': what}) + '\n')
    return None


def caller(token):
    """(host, what its `actions` file declares) for a host actions token (warren up gives each host its own), or None."""
    if not token:
        return None
    for f in (state / 'actions').glob('*'):
        tok, *declared = f.read_text().split()
        if tok == token:
            return f.name, set(declared)
    return None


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
    return uncanary(p.read_text())


def uncanary(text):
    return ''.join(l for l in text.splitlines(True) if not l.startswith('<!-- ELAHRAIRAH CANARY'))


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


def solved():
    """{challenge: checks it took}: what the learner has solved in this pack (warren keeps it)."""
    f = state / 'solved' / pack().name if pack() else None
    return {c: int(n) for c, n, _ in (l.split() for l in f.read_text().splitlines())} if f and f.is_file() else {}


def order(c):
    """A challenge's place in its pack: challenge.toml's `order = <n>`, then by name."""
    m = re.search(r'^order *= *(\d+)', (c / 'challenge.toml').read_text(), re.M)
    return (int(m[1]) if m else 999999, c.name)


def challenges():
    """The pack's challenge directories in its order. Learners know each by its number (from 1) and title;
    the directory's name, its id, is the author's and can give the incident away."""
    p = pack()
    return sorted((c.parent for c in p.glob('*/challenge.toml')), key=order) if p else []


def numbered(n):
    """Challenge number n (a string from a URL), or None."""
    cs = challenges()
    return cs[int(n) - 1] if n.isdigit() and 1 <= int(n) <= len(cs) else None


def game_state():
    p, cs, done = pack(), challenges(), solved()
    cur = Path(read('current')).name if read('current') else None
    return {
        'pack': p.name if p else None,
        'welcome': bool(p and (p / 'welcome.md').is_file()),
        'challenges': [{'n': i, **{f: field(c, f) for f in ('title', 'level', 'tier')}, 'solved': done.get(c.name)}
                       for i, c in enumerate(cs, 1)],
        'current': next((i for i, c in enumerate(cs, 1) if c.name == cur), None),
        'incident': read('incident') or None,
        'checks': len(read('events').splitlines()),
        'resolved': ' pass' in read('events'),
        'web': [{'port': int(p), 'host': h, 'title': t.replace('_', ' ')}
                for p, h, t in (l.split(None, 2) for l in read('expose').splitlines())],
        'job': job,
    }


def markdown(path):
    """A markdown page's text by its URL path: intro, welcome, postmortem/<number> (once solved); or None."""
    files = {'intro': root / 'docs' / 'playing.md', 'welcome': pack() / 'welcome.md' if pack() else None}
    if files.get(path) and files[path].is_file():
        return page(files[path])
    c = numbered(path[11:]) if path.startswith('postmortem/') else None
    text = pack_files.read(str(c), 'postmortem.md') if c and c.name in solved() else None
    return uncanary(text) if text else None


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


# Browsing the world: http://shop.example.localhost:7000/ is http://shop.example/ as the bastion sees it
# (browsers send *.localhost to this machine, whatever their proxy settings), through the bastion's web
# proxy (127.0.0.1:7099, a CONNECT tunnel per request). A port other than 80 is a label:
# http://db1.port8080.localhost:7000/, and so is https: http://shop.example.https.localhost:7000/ is
# https://shop.example/, with the certificate checked against what the bastion trusts. Links to absolute
# URLs in what comes back are rewritten to match.
PROXY = 7099
serve_port = 7000
HOP = {'connection', 'keep-alive', 'proxy-connection', 'proxy-authorization', 'te', 'trailer', 'transfer-encoding',
       'upgrade', 'accept-encoding', 'content-length'}
# Quoted (href="...", url(...), a script's strings), so text on a page still says what the world says.
WORLD_URL = re.compile(r'(?<=["\'(])(https?)://([A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*)(?::(\d+))?')
# https:// links are rewritten only for names that can't be on the real internet (one label, a reserved or
# private ending) or are the world's hosts: a page's CDN scripts and outside links are left alone.
PRIVATE = ('.example', '.test', '.invalid', '.lan', '.internal', '.local', '.home.arpa', '.incus')


def world_site(host):
    """('shop.example', 80, False) for the Host header shop.example.localhost:7000, ('db1', 8080, False) for
    db1.port8080.localhost, ('shop.example', 443, True) for shop.example.https.localhost (https on another
    port: .https8443); None when it isn't one."""
    h = (host or '').rsplit(':', 1)[0].lower()
    if not h.endswith('.localhost'):
        return None
    m = re.fullmatch(r'(.+)\.(port|https)(\d*)', h[:-10])
    if m and (m[3] or m[2] == 'https'):
        return m[1], int(m[3] or 443), m[2] == 'https'
    return h[:-10], 80, False


def in_world(host):
    h = host.lower()
    return '.' not in h or h.endswith(PRIVATE) or h in world_hosts()


def to_browser(text):
    """Links to http://shop.example/ and http://db1:8080/ in a page (or a Location), as the browser reaches them."""
    def url(m):
        scheme, host, port = m[1], m[2], m[3]
        # ponytail: XML namespaces are the one kind of http:// URL that's a name, not a link; add more if met
        if host.lower() in ('localhost', 'www.w3.org') or host.lower().endswith('.localhost'):
            return m[0]
        if scheme == 'https':
            if not in_world(host):
                return m[0]
            return f'http://{host}.https{port if port and port != "443" else ""}.localhost:{serve_port}'
        return f'http://{host}{f".port{port}" if port and port != "80" else ""}.localhost:{serve_port}'
    return WORLD_URL.sub(url, text)


def from_browser(text):
    """The other way, for Origin and Referer."""
    def url(m):
        name, port, tls = world_site(f'{m[1]}:{serve_port}')
        return f'{"https" if tls else "http"}://{name}{f":{port}" if port != (443 if tls else 80) else ""}'
    return re.sub(rf'http://([A-Za-z0-9.-]+\.localhost):{serve_port}', url, text)


# What the browser shows when the bastion can't get there: like a browser's own error page.
UNREACHABLE = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{site} can't be reached</title><style>body{{margin:0;font:15px/1.6 system-ui,sans-serif;color:#3c4043;background:#fff}}
main{{max-width:36rem;margin:18vh auto 0;padding:0 1.5rem}} .icon{{font-size:3rem;color:#9aa0a6}} h1{{font-size:1.6rem;font-weight:500;margin:.5rem 0}}
.why{{color:#70757a;font-size:.85rem;margin-top:2rem}}</style></head><body><main><div class="icon">&#9888;</div>
<h1>This site can't be reached</h1><p><b>{site}</b> didn't answer on port {port}, as seen from the bastion.</p>
<p>Is the name right? Is the host up, and is something listening?</p><p class="why">From the bastion's proxy: {why}</p></main></body></html>'''


# An https site that the bastion wouldn't trust: like a browser's warning, with no way past it.
UNTRUSTED = '''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Privacy error</title><style>body{{margin:0;font:15px/1.6 system-ui,sans-serif;color:#3c4043;background:#fff}}
main{{max-width:36rem;margin:18vh auto 0;padding:0 1.5rem}} .icon{{font-size:3rem;color:#d93025}} h1{{font-size:1.6rem;font-weight:500;margin:.5rem 0}}
.why{{color:#70757a;font-size:.85rem;margin-top:2rem}}</style></head><body><main><div class="icon">&#9888;</div>
<h1>Your connection is not private</h1><p>The certificate <b>{site}</b> presented can't be trusted, so this isn't a secure connection to it.</p>
<p class="why">NET::ERR_CERT_INVALID, as the bastion sees it: {why}</p></main></body></html>'''
trust = {'at': 0, 'ctx': None}


def tls_context():
    """What the bastion trusts (its CA bundle, which has the world's own CAs), fetched now and then."""
    if time.time() - trust['at'] > 60:
        ctx = ssl.create_default_context()
        pem = incus('exec', read('bastion'), '--', 'cat', '/etc/ssl/certs/ca-certificates.crt').stdout if read('bastion') else ''
        if 'BEGIN CERTIFICATE' in pem:
            ctx = ssl.create_default_context(cadata=pem)
        trust.update(at=time.time(), ctx=ctx)
    return trust['ctx']


def tunnel(site, port):
    s = socket.create_connection(('127.0.0.1', PROXY), timeout=60)
    s.sendall(f'CONNECT {site}:{port} HTTP/1.1\r\nHost: {site}:{port}\r\n\r\n'.encode())
    head = b''
    while b'\r\n\r\n' not in head:
        b = s.recv(1)
        if not b:
            break
        head += b
    status = head.split(b'\r\n', 1)[0].decode(errors='replace')
    if ' 200' not in status:
        s.close()
        raise OSError(status or 'no answer')
    return s


class Learner(Handler):
    def browse(self, site, port, tls=False):
        # Other sites can link here, but not post: a cross-site request has an Origin that isn't ours.
        origin = self.headers.get('Origin')
        if self.command not in ('GET', 'HEAD') and origin and not world_site(origin.split('//')[-1]) and \
                origin.split('//')[-1].split(':')[0] not in self.names:
            return self.send({'error': 'forbidden'}, code=403)
        headers = {k: from_browser(v) for k, v in self.headers.items() if k.lower() not in HOP | {'host'}}
        headers['Host'] = site if port == (443 if tls else 80) else f'{site}:{port}'
        try:
            s = tunnel(site, port)
            if tls:
                s = tls_context().wrap_socket(s, server_hostname=site)
        except ssl.SSLCertVerificationError as e:
            return self.send(UNTRUSTED.format(site=html.escape(site), why=html.escape(e.verify_message or str(e))), 'text/html', 502)
        except OSError as e:
            return self.send(UNREACHABLE.format(site=html.escape(site), port=port, why=html.escape(str(e))), 'text/html', 502)
        if self.headers.get('Upgrade'):  # a websocket: hand over the request, then copy both ways
            s.settimeout(None)
            req = [f'{self.command} {self.path} HTTP/1.1', *(f'{k}: {v}' for k, v in headers.items()),
                   f'Connection: Upgrade', f'Upgrade: {self.headers["Upgrade"]}', '', '']
            s.sendall('\r\n'.join(req).encode())
            def copy(a, b):
                try:
                    while d := a.recv(65536):
                        b.sendall(d)
                except OSError:
                    pass
                for x in (a, b):
                    try:
                        x.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
            t = threading.Thread(target=copy, args=(s, self.connection), daemon=True)
            t.start()
            copy(self.connection, s)
            t.join()
            self.close_connection = True
            return
        n = int(self.headers.get('Content-Length') or 0)
        body = self.rfile.read(n) if n else None
        conn = http.client.HTTPConnection(site, port, timeout=60)
        conn.sock = s
        conn.request(self.command, self.path, body, headers)
        r = conn.getresponse()
        self.send_response(r.status, r.reason)
        for k, v in r.getheaders():
            if k.lower() in HOP:
                continue
            if k.lower() == 'location':
                v = to_browser(f'"{v}"')[1:-1]
            if k.lower() == 'set-cookie':
                v = re.sub(r';\s*domain=[^;]*', '', v, flags=re.I)  # host-only: the browser's name differs
            self.send_header(k, v)
        ctype = r.getheader('Content-Type', '')
        if re.match(r'text/|application/(javascript|json|xml|xhtml)', ctype):
            data = to_browser(r.read().decode('utf-8', 'surrogateescape')).encode('utf-8', 'surrogateescape')
            self.send_header('Content-Length', str(len(data)))
            self.end_headers()
            if self.command != 'HEAD':
                self.wfile.write(data)
        else:
            self.end_headers()  # HTTP/1.0: the body runs to the end of the connection
            while self.command != 'HEAD' and (d := r.read(65536)):
                self.wfile.write(d)
        conn.close()

    def handle_one_request(self):
        # A world site takes any method; the game's own page only GET and POST.
        self.raw_requestline = self.rfile.readline(65537)
        if not self.raw_requestline or not self.parse_request():
            self.close_connection = True
            return
        site = world_site(self.headers.get('Host'))
        if site:
            self.browse(*site)
        elif self.command in ('GET', 'POST'):
            getattr(self, 'do_' + self.command)()
        else:
            self.send({'error': 'method not allowed'}, code=405)
        self.wfile.flush()

    def do_GET(self):
        if not self.local():
            return self.send({'error': 'forbidden'}, code=403)
        path = self.path.split('?')[0].strip('/')
        if path == '':
            return self.send((Path(__file__).parent / 'web' / 'index.html').read_bytes(), 'text/html')
        if path == 'api/state':
            return self.send(game_state())
        if path == 'api/chat':
            return self.send([{'t': t, 'who': w, 'what': m, 'alert': a} for t, w, m, a in current_chat()])
        if path.startswith('md/'):
            text = markdown(path[3:])
            if text:
                return self.send(text, 'text/markdown')
        self.send({'error': 'not found'}, code=404)

    def do_POST(self):
        # A custom header needs a CORS preflight we never answer, so other sites can't post here.
        if not self.local() or self.headers.get('X-Warren') != '1':
            return self.send({'error': 'forbidden'}, code=403)
        path = self.path.strip('/').split('/')
        if job['running']:
            return self.send({'error': 'busy: ' + job['cmd']}, code=409)
        if path[:2] == ['api', 'start'] and len(path) == 3 and numbered(path[2]):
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
        if path == 'chat':
            return self.send(''.join(l + '\n' for l in chat_lines()), 'text/plain')
        if path != '' and path not in internet():
            return self.send('not found\n', 'text/plain', 404)
        text = index() if path == '' else page(internet()[path])
        if 'text/html' not in self.headers.get('Accept', ''):
            return self.send(text, 'text/markdown')
        # A browser (or w3m): the markdown in a page, rendered where scripts run.
        title = next((l[2:] for l in text.splitlines() if l.startswith('# ')), path)
        self.send(f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title><style>body{{font:16px/1.6 system-ui,sans-serif;max-width:48rem;margin:2rem auto;padding:0 1rem;color:#222}}
pre{{white-space:pre-wrap;background:#f4f4f4;padding:.8rem}} table{{border-collapse:collapse}} td,th{{border:1px solid #ddd;padding:.3rem .6rem}}</style>
<script src="https://cdn.jsdelivr.net/npm/marked@12.0.2/marked.min.js"></script></head><body><pre id="md">{html.escape(text)}</pre>
<script>if (window.marked) {{ const m = document.getElementById('md'); m.outerHTML = '<main>' + marked.parse(m.textContent) + '</main>'; }}</script></body></html>''', 'text/html')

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
    """A fixed list, for components that act on the world from outside it (a PDU, a cloud console).
    Never a general way out: only the world's own hosts, and nothing a learner couldn't do at the rack.

      GET  /instances                      the world's hosts: name, state, type, cpu, memory, address
      GET  /power/<host>                   on|off
      POST /power/<host>/off|on|cycle      hard
      POST /power/<host>/shutdown          graceful (ACPI, or SIGPWR for a container), in the background
      GET  /console-log/<host>             what the console has printed
      GET  /console/<host>                 with Upgrade: console, the serial console as a raw byte stream
      POST /feeds/<host>                   "host,host": what this host powers
      GET  /control-plane/<host>           a Kubernetes control plane (component=k8s): version, each component's flags
      GET  /control-plane/<host>/logs/<c>  the last 500 lines of one component's log

    With the host's token (Authorization: Bearer, in /etc/host-actions.token), and only if its component's
    `actions` file declares it:

      POST /chat                           {"who": "...", "what": "..."}: says it in the chat, marked as an alert
      GET  /settings                       this host's settings, kept across resets ({} at first)
      PUT  /settings                       replace them: a JSON object, at most 64 KB

    Powering a host off powers off what it feeds, and so on down; powering it on brings back what that
    turned off.
    """
    names = ('host-actions',)

    def target(self, kind):
        path = self.path.strip('/').split('/')
        if not self.local() or len(path) < 2 or path[0] != kind or path[1] not in world_hosts():
            return None
        return path

    def me(self, needs):
        """The calling host, if its token is good and its component declares `needs`; else answers and None."""
        auth = self.headers.get('Authorization', '')
        who = caller(auth[7:].strip() if auth.startswith('Bearer ') else '') if self.local() else None
        if not who or needs not in who[1]:
            self.send({'error': f'needs a host actions token for a component that declares {needs}'}, code=403)
            return None
        return who[0]

    def body(self):
        n = int(self.headers.get('Content-Length') or 0)
        return self.rfile.read(n) if 0 < n <= SETTINGS_MAX else None

    def do_PUT(self):
        if self.path != '/settings':
            return self.send('not found\n', 'text/plain', 404)
        h = self.me('settings')
        if not h:
            return
        try:
            data = json.loads(self.body() or b'')
        except ValueError:
            data = None
        if not isinstance(data, dict):
            return self.send({'error': 'a JSON object, at most 64 KB'}, code=400)
        (state / 'settings').mkdir(exist_ok=True)
        tmp = state / 'settings' / f'.{h}.json'
        tmp.write_text(json.dumps(data))
        tmp.replace(state / 'settings' / f'{h}.json')
        self.send({'ok': True})

    def do_GET(self):
        if self.path == '/settings':
            h = self.me('settings')
            if h:
                f = state / 'settings' / f'{h}.json'
                self.send(json.loads(f.read_text()) if f.is_file() else {})
            return
        if self.local() and self.path == '/instances':
            return self.send(instances())
        path = self.target('power')
        if path and len(path) == 2:
            return self.send('on\n' if running(path[1]) else 'off\n', 'text/plain')
        path = self.target('console-log')
        if path and len(path) == 2:
            return self.send(incus('console', path[1], '--show-log').stdout, 'text/plain')
        path = self.target('console')
        if path and len(path) == 2 and self.headers.get('Upgrade') == 'console':
            return self.console(path[1])
        path = self.target('control-plane')
        if path and path[1] in control_planes():
            if len(path) == 2 and (cp := control_plane(path[1])):
                return self.send(cp)
            if len(path) == 4 and path[2] == 'logs' and path[3] in CONTROL_PLANE:
                return self.send(control_plane_log(path[1], path[3]), 'text/plain')
        self.send('not found\n', 'text/plain', 404)

    def console(self, h):
        """Relay the console until either side hangs up."""
        self.send_response(101)
        self.send_header('Upgrade', 'console')
        self.send_header('Connection', 'Upgrade')
        self.end_headers()
        self.wfile.flush()
        master, slave = pty.openpty()
        # --force: a session that ended badly (a closed browser tab) would otherwise hold the console.
        proc = subprocess.Popen(['incus', 'console', '--force', h], stdin=slave, stdout=slave, stderr=slave, start_new_session=True)
        os.close(slave)
        sock = self.connection
        try:
            while proc.poll() is None:
                r, _, _ = select.select([sock, master], [], [], 1)
                if sock in r:
                    data = sock.recv(4096)
                    if not data:
                        break
                    os.write(master, data)
                if master in r:  # without incus's own hint: the world's consoles aren't incus's
                    os.write(sock.fileno(), os.read(master, 4096).replace(b'To detach from the console, press: <ctrl>+a q\n\r', b''))
        except OSError:
            pass
        finally:
            proc.kill()
            os.close(master)
        self.close_connection = True

    def do_POST(self):  # /power/<host>/off|on|cycle, /feeds/<host>, /chat
        if self.path == '/chat':
            h = self.me('chat')
            if not h:
                return
            try:
                msg = json.loads(self.body() or b'')
                err = post(h, msg.get('who'), msg.get('what'), time.time()) if isinstance(msg, dict) else 'a JSON object'
            except ValueError:
                err = 'a JSON object'
            return self.send({'error': err} if err else {'ok': True}, code=429 if err and err.startswith('too many') else 400 if err else 200)
        path = self.target('feeds')
        if path and len(path) == 2:
            body = self.rfile.read(int(self.headers.get('Content-Length', 0))).decode()
            fed = [h for h in body.strip().split(',') if h in world_hosts()]
            (state / 'feeds').mkdir(exist_ok=True)
            (state / 'feeds' / path[1]).write_text('\n'.join(fed))
            return self.send('ok\n', 'text/plain')
        path = self.target('power')
        if path and len(path) == 3 and path[2] == 'shutdown':
            threading.Thread(target=incus, args=('stop', '--timeout', '120', path[1]), daemon=True).start()
            return self.send('shutting down\n', 'text/plain', 202)
        if not path or len(path) != 3 or path[2] not in ('off', 'on', 'cycle'):
            return self.send('not found\n', 'text/plain', 404)
        err = power_off(path[1]) if path[2] != 'on' else None
        err = err or power_on(path[1]) if path[2] != 'off' else err
        self.send(err or 'ok\n', 'text/plain', 500 if err else 200)


def instances():
    out = []
    for i in json.loads(incus('list', '-f', 'json').stdout or '[]'):
        if i['name'] not in world_hosts():
            continue
        nets = (i.get('state') or {}).get('network') or {}
        addr = next((a['address'] for n, d in nets.items() if n != 'lo' for a in d.get('addresses', [])
                     if a['family'] == 'inet'), None)
        out.append({'name': i['name'], 'state': 'running' if i['status'] == 'Running' else 'stopped',
                    'type': i['type'], 'cpu': i['config'].get('limits.cpu', ''),
                    'memory': i['config'].get('limits.memory', ''), 'address': addr})
    return out


CONTROL_PLANE = ('kube-apiserver', 'kube-controller-manager', 'kube-scheduler', 'etcd')


def control_planes():
    hosts = pack() / 'world' / 'hosts' if pack() else None
    return [w[0] for w in (l.split() for l in hosts.read_text().splitlines() if not l.startswith('#'))
            if 'component=k8s' in w and 'K8S_ROLE=control-plane' in w] if hosts else []


def control_plane(h):
    """Version and each component's flags, from the static pod manifests (what a provider shows of its own)."""
    out = {'version': '', 'components': {}}
    for c in CONTROL_PLANE:
        m = incus('exec', h, '--', 'cat', f'/etc/kubernetes/manifests/{c}.yaml')
        if m.returncode:
            return None
        out['components'][c] = re.findall(r'^\s*- (--.*\S)', m.stdout, re.M)
        if c == 'kube-apiserver':
            out['version'] = (re.findall(r'image: \S+:(v\S+)', m.stdout) or [''])[0]
    return out


def control_plane_log(h, c):
    log = incus('exec', h, '--', 'sh', '-c', f'f=$(ls -t /var/log/pods/kube-system_{c}-*/{c}/*.log | head -1) && tail -n 500 "$f"').stdout
    return re.sub(r'^(\S+) std\w+ [FP] ', r'\1 ', log, flags=re.M)  # CRI log lines: time, stream, tag, message


def running(h):
    return incus('list', f'^{h}$', '-c', 's', '-f', 'csv').stdout.strip() == 'RUNNING'


def lines(path):
    return path.read_text().split() if path.is_file() else []


def power_off(h):
    """Hard off, and everything it feeds that's on (remembered, for power_on)."""
    for f in lines(state / 'feeds' / h):
        if running(f):
            (state / 'fed-off').mkdir(exist_ok=True)
            with open(state / 'fed-off' / h, 'a') as out:
                out.write(f + '\n')
            power_off(f)
    res = incus('stop', '--force', h)
    return None if res.returncode == 0 or 'already' in res.stderr else res.stderr


def power_on(h):
    res = incus('start', h)
    if res.returncode and 'already' not in res.stderr:
        return res.stderr
    for f in lines(state / 'fed-off' / h):
        power_on(f)
    (state / 'fed-off' / h).unlink(missing_ok=True)
    return None


def serve(port):
    global serve_port
    serve_port = port
    for p, h in ((7001, World), (7002, Actions)):
        threading.Thread(target=ThreadingHTTPServer(('127.0.0.1', p), h).serve_forever, daemon=True).start()
    print(f'The game, in your browser: http://localhost:{port}/  (Ctrl-C to stop)\nYour workstation: warren shell', flush=True)
    ThreadingHTTPServer(('127.0.0.1', port), Learner).serve_forever()


if __name__ == '__main__':
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == 'chat':
        chat('-f' in args)
    elif cmd == 'serve':
        serve(int(args[0]) if args else 7000)
