#!/usr/bin/env python3
# python3 lib/game_test.py: the chat script rules.
import os
os.environ.setdefault('ELAHRAIRAH', '.')
os.environ.setdefault('WARREN_STATE', '.')
from game import messages

chat = """# when who what
0    Sam   Help, the shop is down!
2m   Alex Me too.
fail Sam   Still broken.
fail Sam   Still broken, really.
pass Sam   Thanks!
"""
assert messages(chat, None, [(5, 'fail')], 1000) == []  # nothing before the incident shows
assert [m[2] for m in messages(chat, 100, [], 219)] == ['Help, the shop is down!']
assert messages(chat, 100, [], 220)[1] == (220, 'Alex', 'Me too.')
fails = [(t, 'fail') for t in (50, 300, 400, 500)]  # the first was before the incident showed
assert [m[2] for m in messages(chat, 100, fails + [(600, 'pass')], 1000)][2:] == \
    ['Still broken.', 'Still broken, really.', 'Still broken, really.', 'Thanks!']
assert messages(chat, 100, [(300, 'fail')], 299)[-1][2] == 'Me too.'  # not yet
print('ok')

# Host actions: cutting a PDU's power cuts what it feeds, down the chain; power back brings back only those.
import tempfile, types
from pathlib import Path
import game
game.state = Path(tempfile.mkdtemp())
up = {'pdu1', 'pdu2', 'web1', 'db1', 'bastion'}


def fake_incus(cmd, *args):
    h = args[-1]
    if cmd == 'stop':
        up.discard(h)
    elif cmd == 'start':
        up.add(h)
    return types.SimpleNamespace(returncode=0, stderr='', stdout='')


game.incus = fake_incus
game.running = lambda h: h in up
(game.state / 'feeds').mkdir()
(game.state / 'feeds' / 'pdu1').write_text('pdu2\nweb1\nbastion')
(game.state / 'feeds' / 'pdu2').write_text('db1')
up.discard('bastion')  # someone turned the bastion's outlet off earlier
assert game.power_off('pdu1') is None and up == set(), up
assert game.power_on('pdu1') is None and up == {'pdu1', 'pdu2', 'web1', 'db1'}, up  # not the bastion
assert not (game.state / 'fed-off' / 'pdu1').exists() and not (game.state / 'fed-off' / 'pdu2').exists()
print('ok')
