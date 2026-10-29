#!/usr/bin/env python3
# python3 lib/game_test.py: the chat's timing, with no world.
import os, tempfile
os.environ.setdefault('ELAHRAIRAH', os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault('WARREN_STATE', tempfile.mkdtemp())
import game

chat = '0 Sam Down?\n2m Sam Customers are ringing.\nfail Sam Still down.\npass Sam Back! Thanks.\n'
said = lambda shown, events, now: [what for _, _, what in game.messages(chat, shown, events, now)]
assert said(None, [], 1000) == []  # nothing until the incident shows
assert said(100, [], 1000) == ['Down?', 'Customers are ringing.']
assert said(100, [(150, 'fail')], 1000) == ['Down?', 'Still down.', 'Customers are ringing.']
# Fixed before the 2 minutes were up: nobody rings after the thanks.
assert said(100, [(150, 'pass')], 1000) == ['Down?', 'Back! Thanks.']
print('ok')
