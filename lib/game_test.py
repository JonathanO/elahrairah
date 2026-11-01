#!/usr/bin/env python3
# python3 lib/game_test.py: the chat's timing and world URLs, with no world.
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
# Noticed it's back before anyone checked: the back line, and no more ringing; then the check's thanks.
chat += 'back Sam Oh, it works again!\n'
assert said(100, [(150, 'back')], 1000) == ['Down?', 'Oh, it works again!']
assert said(100, [(150, 'back'), (300, 'pass')], 1000) == ['Down?', 'Oh, it works again!', 'Back! Thanks.']
# Browsing the world through *.localhost.
assert game.world_site('shop.example.localhost:7000') == ('shop.example', 80)
assert game.world_site('db1.port8080.localhost:7000') == ('db1', 8080)
assert game.world_site('10.1.2.3.localhost') == ('10.1.2.3', 80)
assert game.world_site('localhost:7000') is None and game.world_site('evil.com') is None and game.world_site(None) is None
page = ('<a href="http://shop.example/x?y=1">http://shop.example/</a> <img src=\'http://db1:8080/i\'> url(http://web1/a.png) '
        '"http://localhost:7000/" "http://www.w3.org/2000/svg" "https://cdn.example/"')
assert game.to_browser(page) == ('<a href="http://shop.example.localhost:7000/x?y=1">http://shop.example/</a> '  # the text stays
                                 '<img src=\'http://db1.port8080.localhost:7000/i\'> url(http://web1.localhost:7000/a.png) '
                                 '"http://localhost:7000/" "http://www.w3.org/2000/svg" "https://cdn.example/"')
assert game.from_browser('http://shop.example.localhost:7000/x') == 'http://shop.example/x'
assert game.from_browser('http://db1.port8080.localhost:7000') == 'http://db1:8080'
print('ok')
