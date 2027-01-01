#!/usr/bin/env python3
"""Built packs: a pack as one file for learners (warren pack build, warren pack add).

The library components its world uses go in too, as the pack's own components/, so a learner needs only
the framework. Each challenge's directory gets an opaque name in place of its id, and keeps challenge.toml readable (its title, level, tier, order); everything else (break, check, chat,
hints, postmortem, its files) goes into one `secret` file, scrambled, and solution/ is left out: learners never need
it. warren unpacks a challenge's secret into a private temporary directory only while it runs it.

Scrambled, not encrypted: the key is in this file. It stops a glance, a grep or a careless agent, not a determined
learner; anything warren runs on the learner's machine, they can read.

  pack.py build <pack dir> <file> <framework components> <library components> [--include <ids>] [--exclude <ids>]
  pack.py add <file|url> <packs dir>    install one: <packs dir>/<name>, replacing an older copy
  pack.py unpack <challenge dir> <dir>  a built challenge's files, into <dir>
"""
import fnmatch, hashlib, io, os, re, shutil, sys, tarfile, tempfile, urllib.request

MAGIC = b'WARREN1\n'
SKIP = {'.git', '__pycache__', 'solution'}


def stream(nonce, n):
    blocks = (hashlib.sha256(b'elahrairah pack' + nonce + i.to_bytes(8, 'big')).digest() for i in range((n + 31) // 32))
    return b''.join(blocks)[:n]


def scramble(data):
    nonce = os.urandom(16)
    return MAGIC + nonce + xor(data, stream(nonce, len(data)))


def unscramble(blob):
    if not blob.startswith(MAGIC):
        raise ValueError('not a built challenge')
    nonce, data = blob[len(MAGIC):len(MAGIC) + 16], blob[len(MAGIC) + 16:]
    return xor(data, stream(nonce, len(data)))


def xor(a, b):
    return (int.from_bytes(a, 'big') ^ int.from_bytes(b, 'big')).to_bytes(len(a), 'big') if a else b''


def opaque(pack, cid):
    """A challenge's directory name in a built pack: its id can name the cause, so learners get this instead.
    The same for every build of the pack, so what's solved is still known after a newer one is added."""
    return 'i' + hashlib.sha256(f'elahrairah id {pack}/{cid}'.encode()).hexdigest()[:10]


def skipped(name):
    return name in SKIP or name.startswith('.')


def add_tree(t, src, arcname, exclude=()):
    """Add src's files to tar t under arcname, without what learners don't get."""
    for d, dirs, files in os.walk(src):
        dirs[:] = sorted(x for x in dirs if not skipped(x))
        for f in sorted(files):
            p = os.path.join(d, f)
            rel = os.path.relpath(p, src)
            if not skipped(f) and rel not in exclude:
                t.add(p, os.path.join(arcname, rel) if arcname else rel)


def tar_dir(src, arcname, exclude=()):
    """A gzipped tar of src's files as bytes, without what learners don't get."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode='w:gz', dereference=True) as t:
        add_tree(t, src, arcname, exclude)
    return buf.getvalue()


def components(pack):
    """The components a pack's world names (component=<name> in world/hosts)."""
    hosts = os.path.join(pack, 'world', 'hosts')
    if not os.path.isfile(hosts):
        return set()
    return {c for line in open(hosts) for c in re.findall(r'\bcomponent=(\S+)', line.split('#')[0])}


def safe_extract(t, dest):
    """Extract a tar, refusing anything that would land outside dest (absolute paths, .., links)."""
    root = os.path.realpath(dest)
    for m in t.getmembers():
        target = os.path.realpath(os.path.join(dest, m.name))
        if not (m.isfile() or m.isdir()) or os.path.commonpath([root, target]) != root:
            raise ValueError(f'unsafe entry in pack: {m.name}')
    t.extractall(dest, **({'filter': 'data'} if hasattr(tarfile, 'data_filter') else {}))


def build(pack, out, framework=None, library=None, include=(), exclude=()):
    """framework, library: their components/ directories. Components found in neither the pack nor the
    framework are copied in from the library. include, exclude: glob patterns for challenge ids; only those
    matching an include (default: all) and no exclude go in. The world is whole either way. Returns the ids."""
    for pat in (*include, *exclude):  # a pattern that matches nothing is a typo
        if not any(fnmatch.fnmatchcase(os.path.basename(os.path.dirname(c)), pat) for c in challenge_files(pack)):
            raise ValueError(f'no incident matches {pat}')
    wanted = lambda i: any(fnmatch.fnmatchcase(i, p) for p in include or ('*',)) and \
        not any(fnmatch.fnmatchcase(i, p) for p in exclude)
    # The list's order goes by name where there's no `order`, and the names are about to go: those challenges
    # get an order that keeps their place, after every numbered one (counted over the whole pack, so holding
    # some back doesn't move the rest).
    has_order = lambda f: re.search(r'^order *= *\d', open(f).read(), re.M)
    unordered = sorted(os.path.basename(os.path.dirname(f)) for f in challenge_files(pack) if not has_order(f))
    built = []
    pack = os.path.abspath(pack)
    name = os.path.basename(pack)
    bundle = []
    for c in sorted(components(pack)):
        if any(d and os.path.isdir(os.path.join(d, c)) for d in (os.path.join(pack, 'components'), framework)):
            continue
        if not (library and os.path.isdir(os.path.join(library, c))):
            raise ValueError(f'unknown component: {c}')
        bundle.append(c)
    with tarfile.open(out, 'w:gz', dereference=True) as t:
        for c in bundle:
            add_tree(t, os.path.join(library, c), os.path.join(name, 'components', c))
        for d, dirs, files in os.walk(pack):
            dirs[:] = sorted(x for x in dirs if not skipped(x))
            rel = os.path.relpath(d, pack)
            if 'challenge.toml' in files:  # a challenge: its card in the clear, the rest scrambled
                dirs[:] = []
                if not wanted(os.path.basename(d)):
                    continue
                built.append(os.path.basename(d))
                cid = os.path.basename(d)
                rel = os.path.normpath(os.path.join(os.path.dirname(rel), opaque(name, cid)))
                card = open(os.path.join(d, 'challenge.toml'), 'rb').read()
                if cid in unordered:
                    card = card.rstrip(b'\n') + f'\norder = {1000000 + unordered.index(cid)}\n'.encode()
                blob = scramble(tar_dir(d, '', exclude={'challenge.toml'}))
                for f, data in (('challenge.toml', card), ('secret', blob)):
                    info = tarfile.TarInfo(os.path.join(name, rel, f))
                    info.size, info.mode = len(data), 0o644
                    t.addfile(info, io.BytesIO(data))
                continue
            for f in sorted(files):
                if not skipped(f):
                    t.add(os.path.join(d, f), os.path.normpath(os.path.join(name, rel, f)))
    if not built:
        os.remove(out)
        raise ValueError('no incidents left to build')
    return built


def challenge_files(pack):
    return [os.path.join(d, 'challenge.toml') for d, dirs, files in os.walk(pack) if 'challenge.toml' in files]


def add(file, packs):
    if file.startswith(('https://', 'http://')):
        with urllib.request.urlopen(file, timeout=60) as r, tempfile.NamedTemporaryFile(suffix='.warren') as f:
            shutil.copyfileobj(r, f)
            f.flush()
            return add(f.name, packs)
    with tarfile.open(file, 'r:gz') as t:
        names = {m.name.split('/')[0] for m in t.getmembers()}
        if len(names) != 1:
            raise ValueError('a built pack holds one pack')
        name = names.pop()
        os.makedirs(packs, exist_ok=True)
        tmp = os.path.join(packs, f'.{name}.new')
        shutil.rmtree(tmp, ignore_errors=True)
        safe_extract(t, tmp)
    shutil.rmtree(os.path.join(packs, name), ignore_errors=True)
    os.rename(os.path.join(tmp, name), os.path.join(packs, name))
    os.rmdir(tmp)
    return name


def unpack(challenge, dest):
    data = unscramble(open(os.path.join(challenge, 'secret'), 'rb').read())
    with tarfile.open(fileobj=io.BytesIO(data), mode='r:gz') as t:
        safe_extract(t, dest)


def read(challenge, name):
    """The text of one of a challenge's files, built or not; None if it has none."""
    secret = os.path.join(challenge, 'secret')
    if not os.path.isfile(secret):
        p = os.path.join(challenge, name)
        return open(p).read() if os.path.isfile(p) else None
    with tarfile.open(fileobj=io.BytesIO(unscramble(open(secret, 'rb').read())), mode='r:gz') as t:
        try:
            return t.extractfile(name).read().decode()
        except KeyError:
            return None


if __name__ == '__main__':
    cmd, args = sys.argv[1], sys.argv[2:]
    try:
        if cmd == 'build':  # build <pack> <file> <framework> <library> [--include <glob>|--exclude <glob>]...
            pos, opts = args[:4], args[4:]
            if len(opts) % 2 or any(o not in ('--include', '--exclude') for o in opts[::2]):
                sys.exit('warren: pack build takes --include <ids> and --exclude <ids>')
            pick = lambda o: [p for k, v in zip(opts[::2], opts[1::2]) if k == o for p in v.split(',') if p]
            print(len(build(*pos, include=pick('--include'), exclude=pick('--exclude'))))
        elif cmd == 'add':
            print(add(*args))
        elif cmd == 'unpack':
            unpack(*args)
        else:
            sys.exit(__doc__)
    except (OSError, ValueError, tarfile.TarError) as e:  # a bad file or link, said plainly
        sys.exit(f'warren: {e}')
