#!/usr/bin/env python3
# python3 lib/pack_test.py: a built pack round-trips, leaves out solutions, bundles library components, and
# refuses unsafe archives.
import io, os, tarfile, tempfile
import pack

src = tempfile.mkdtemp()
os.makedirs(f'{src}/demo/world')
os.makedirs(f'{src}/demo/c1/hints')
os.makedirs(f'{src}/demo/c1/solution')
for path, text in {'world/hosts': 'web1 container\n', 'c1/challenge.toml': 'title = "Down"\n', 'c1/chat': '0 Sam Down?\n',
                   'c1/break': '#!/bin/sh\necho the secret cause\n', 'c1/hints/1.md': 'Look at nginx.\n',
                   'c1/solution/solve.sh': 'fix\n', 'c1/.notes': 'private\n'}.items():
    open(f'{src}/demo/{path}', 'w').write(text)
os.chmod(f'{src}/demo/c1/break', 0o755)

out = os.path.join(src, 'demo.warren')
pack.build(f'{src}/demo', out)
with tarfile.open(out) as t:
    names = t.getnames()
    everything = b''.join(t.extractfile(m).read() for m in t.getmembers() if m.isfile())
c1 = pack.opaque('demo', 'c1')
assert sorted(names) == [f'demo/{c1}/challenge.toml', f'demo/{c1}/secret', 'demo/world/hosts'], names
assert b'c1' not in ''.join(names).replace(c1, '').encode()  # the id is nowhere in the names
assert b'secret cause' not in everything and b'nginx' not in everything  # scrambled

packs = tempfile.mkdtemp()
assert pack.add(out, packs) == 'demo' and pack.add(out, packs) == 'demo'  # a second add replaces the first
c = f'{packs}/demo/{c1}'
assert pack.read(c, 'chat') == '0 Sam Down?\n' and pack.read(c, 'hints/1.md') == 'Look at nginx.\n'
assert pack.read(c, 'solution/solve.sh') is None and pack.read(c, '.notes') is None
dest = tempfile.mkdtemp()
pack.unpack(c, f'{dest}/c1')
assert sorted(os.listdir(f'{dest}/c1')) == ['break', 'chat', 'hints'] and os.access(f'{dest}/c1/break', os.X_OK)
assert pack.read(f'{src}/demo/c1', 'chat') == '0 Sam Down?\n'  # a source pack reads the same way

# From a URL too.
import http.server, threading
srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), lambda *a: type('Quiet', (http.server.SimpleHTTPRequestHandler,), {'log_message': lambda *b: None})(*a, directory=src))
threading.Thread(target=srv.serve_forever, daemon=True).start()
web = tempfile.mkdtemp()
assert pack.add(f'http://127.0.0.1:{srv.server_port}/demo.warren', web) == 'demo' and os.path.isfile(f'{web}/demo/{c1}/secret')
srv.shutdown()

# Library components the world uses are bundled; the pack's own and the framework's aren't.
lib, fw = tempfile.mkdtemp(), tempfile.mkdtemp()
for d, c in ((lib, 'logbox'), (lib, 'mine'), (fw, 'bastion'), (f'{src}/demo/components', 'mine')):
    os.makedirs(f'{d}/{c}/__pycache__')
    open(f'{d}/{c}/install.sh', 'w').write(f'echo {d}\n')
open(f'{src}/demo/world/hosts', 'w').write('web1 container\nlogs container component=logbox  # component=nope\n'
                                           'b container component=bastion\nm container component=mine\n')
pack.build(f'{src}/demo', out, fw, lib)
with tarfile.open(out) as t:
    names = t.getnames()
assert [n for n in names if '/components/' in n] == ['demo/components/logbox/install.sh', 'demo/components/mine/install.sh'], names
open(f'{src}/demo/world/hosts', 'a').write('x container component=nope\n')
try:
    pack.build(f'{src}/demo', out, fw, lib)
    raise AssertionError('an unknown component was accepted')
except ValueError:
    pass

bad = os.path.join(src, 'bad.warren')
with tarfile.open(bad, 'w:gz') as t:
    info = tarfile.TarInfo('demo/../../escape')
    t.addfile(info, io.BytesIO(b''))
try:
    pack.add(bad, packs)
    raise AssertionError('an archive escaping its directory was accepted')
except ValueError:
    pass
# Some incidents only: --include (default all) minus --exclude, by id or glob; the world is whole either way.
open(f'{src}/demo/world/hosts', 'w').write('web1 container\n')
for c in ('c2', 'd1'):
    os.makedirs(f'{src}/demo/{c}')
    open(f'{src}/demo/{c}/challenge.toml', 'w').write('title = "x"\n')
    open(f'{src}/demo/{c}/chat', 'w').write('0 Sam x\n')


def ids(**kw):
    built = pack.build(f'{src}/demo', out, fw, lib, **kw)
    with tarfile.open(out) as t:
        names = t.getnames()
    assert 'demo/world/hosts' in names
    assert sorted(n.split('/')[1] for n in names if n.endswith('/secret')) == sorted(pack.opaque('demo', b) for b in built)
    return sorted(built)


assert ids() == ['c1', 'c2', 'd1']
# Without an `order`, the list goes by name; a built pack's names are opaque, so it gets an order that keeps the place.
open(f'{src}/demo/c2/challenge.toml', 'a').write('order = 3\n')
pack.build(f'{src}/demo', out, fw, lib, exclude=['c1'])
with tarfile.open(out) as t:
    card = lambda c: t.extractfile(f"demo/{pack.opaque('demo', c)}/challenge.toml").read().decode()
    assert 'order = 3' in card('c2') and card('c2').count('order') == 1 and 'order = 1000001' in card('d1')  # c1 held back: d1 keeps its place
assert ids(include=['c*']) == ['c1', 'c2'] and ids(exclude=['c2']) == ['c1', 'd1']
assert ids(include=['c*', 'd1'], exclude=['c1']) == ['c2', 'd1']
for bad in ({'include': ['nope']}, {'exclude': ['typo*']}, {'include': ['c1'], 'exclude': ['c*']}):
    try:
        ids(**bad)
        raise AssertionError(bad)
    except ValueError:
        pass
print('ok')
