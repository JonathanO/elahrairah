#!/usr/bin/env python3
"""The game: the chat, and the learner's web page (`warren serve`). See docs/design.md, Playing.

State is files in $WARREN_STATE, written by `warren`: pack, current (the challenge directory),
incident (when it showed, epoch seconds, or "failed"), events ("<epoch> pass|fail" per check).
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


def chat(follow):
    seen = 0
    while True:
        msgs = current_chat()
        for t, who, what in msgs[seen:]:
            print(f'{time.strftime("%H:%M", time.localtime(t))} {who}: {what}', flush=True)
        seen = len(msgs)
        if read('incident') == 'failed':
            sys.exit('warren: the incident never showed (trigger failed; see ' + str(state / 'trigger.log') + ')')
        if not follow:
            return
        time.sleep(2)


# The web page. One job (start, check, hint, doctor) at a time; its output is shown as it runs.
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
    pack = Path(read('pack')) if read('pack') else None
    cs = sorted(c.parent for c in pack.glob('*/challenge.toml')) if pack else []
    site = pack / 'site' if pack else None
    return {
        'pack': pack.name if pack else None,
        'welcome': bool(pack and (pack / 'welcome.md').is_file()),
        'site': sorted(str(p.relative_to(site)) for p in site.rglob('*.md')) if site and site.is_dir() else [],
        'challenges': [{'id': c.name, **{f: field(c, f) for f in ('title', 'level', 'tier')}} for c in cs],
        'current': Path(read('current')).name if read('current') else None,
        'incident': read('incident') or None,
        'job': job,
    }


def markdown(path):
    """A markdown page by its URL path: intro, welcome, site/<page>."""
    pack = Path(read('pack')) if read('pack') else None
    if path == 'intro':
        return root / 'docs' / 'playing.md'
    if pack and path == 'welcome':
        return pack / 'welcome.md'
    if pack and path.startswith('site/'):
        site = (pack / 'site').resolve()
        p = (site / path[5:]).resolve()
        if p.is_relative_to(site) and p.suffix == '.md':
            return p
    return None


class Handler(BaseHTTPRequestHandler):
    def send(self, body, ctype='application/json', code=200):
        if ctype == 'application/json':
            body = json.dumps(body)
        body = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header('Content-Type', ctype + '; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def local(self):  # no DNS rebinding: only our own name
        return self.headers.get('Host', '').split(':')[0] in ('localhost', '127.0.0.1')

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
                text = ''.join(l for l in p.read_text().splitlines(True) if not l.startswith('<!-- ELAHRAIRAH CANARY'))
                return self.send(text, 'text/markdown')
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

    def log_message(self, *args):
        pass


def serve(port):
    print(f'http://localhost:{port}/  (Ctrl-C to stop)')
    ThreadingHTTPServer(('127.0.0.1', port), Handler).serve_forever()


if __name__ == '__main__':
    cmd, args = sys.argv[1], sys.argv[2:]
    if cmd == 'chat':
        chat('-f' in args)
    elif cmd == 'serve':
        serve(int(args[0]) if args else 7000)
