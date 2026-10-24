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
