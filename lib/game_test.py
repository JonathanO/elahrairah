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
assert game.world_site('shop.example.localhost:7000') == ('shop.example', 80, False)
assert game.world_site('db1.port8080.localhost:7000') == ('db1', 8080, False)
assert game.world_site('10.1.2.3.localhost') == ('10.1.2.3', 80, False)
assert game.world_site('www.example.https.localhost:7000') == ('www.example', 443, True)
assert game.world_site('db1.https8443.localhost:7000') == ('db1', 8443, True)
assert game.world_site('localhost:7000') is None and game.world_site('evil.com') is None and game.world_site(None) is None
page = ('<a href="http://shop.example/x?y=1">http://shop.example/</a> <img src=\'http://db1:8080/i\'> url(http://web1/a.png) '
        '"http://localhost:7000/" "http://www.w3.org/2000/svg" "https://cdn.jsdelivr.net/x.js" "https://www.example/" "https://wiki:8443/a"')
assert game.to_browser(page) == ('<a href="http://shop.example.localhost:7000/x?y=1">http://shop.example/</a> '  # the text stays
                                 '<img src=\'http://db1.port8080.localhost:7000/i\'> url(http://web1.localhost:7000/a.png) '
                                 '"http://localhost:7000/" "http://www.w3.org/2000/svg" "https://cdn.jsdelivr.net/x.js" '
                                 '"http://www.example.https.localhost:7000/" "http://wiki.https8443.localhost:7000/a"')
assert game.from_browser('http://shop.example.localhost:7000/x') == 'http://shop.example/x'
assert game.from_browser('http://db1.port8080.localhost:7000') == 'http://db1:8080'
assert game.from_browser('http://www.example.https.localhost:7000/x') == 'https://www.example/x'

# The world's alerts: posts, with or without an incident, and host actions that act as a host.
import json, threading, time, urllib.error, urllib.request
state = game.state
assert game.current_chat() == []
assert game.post('logs', 'Insight', 'FIRING errors: 3 from web1 in 5m', 1000) is None
assert game.post('logs', 'two words', 'x', 1001) and game.post('logs', 'Insight', 'a\nb', 1001)
assert game.post('logs', 'Insight', 'x' * (game.POST_LEN + 1), 1001)
assert game.current_chat() == [(1000, 'Insight', 'FIRING errors: 3 from web1 in 5m', True)]  # no incident needed
assert game.chat_lines()[0].endswith(' [alert] Insight: FIRING errors: 3 from web1 in 5m')
for i in range(game.POST_RATE - 1):
    assert game.post('logs', 'Insight', f'n{i}', 1010) is None
assert game.post('logs', 'Insight', 'one too many', 1020).startswith('too many')
assert game.post('pdu1', 'PDU', 'outlet 1 off', 1020) is None  # per host
assert game.post('logs', 'Insight', 'a minute on', 1061) is None
(state / 'actions').mkdir()
(state / 'actions' / 'logs').write_text('tok-logs\nchat\nsettings\n')
(state / 'actions' / 'pdu1').write_text('tok-pdu\npower\n')
assert game.caller('tok-logs') == ('logs', {'chat', 'settings'}) and game.caller('nope') is None and game.caller('') is None
(state / 'posts').unlink()

srv = game.ThreadingHTTPServer(('127.0.0.1', 0), game.Actions)
threading.Thread(target=srv.serve_forever, daemon=True).start()


def act(method, path, token=None, body=None):
    req = urllib.request.Request(f'http://localhost:{srv.server_port}{path}', method=method,
                                 data=None if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode()),
                                 headers={'Host': 'host-actions', **({'Authorization': f'Bearer {token}'} if token else {})})
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b'null')


assert act('POST', '/chat', 'tok-logs', {'who': 'Insight', 'what': 'FIRING disk'})[0] == 200
assert act('POST', '/chat', 'tok-pdu', {'who': 'PDU', 'what': 'hi'})[0] == 403  # its component doesn't declare chat
assert act('POST', '/chat', None, {'who': 'Anyone', 'what': 'hi'})[0] == 403
assert act('POST', '/chat', 'tok-logs', {'who': 'Insight'})[0] == 400
assert act('POST', '/chat', 'tok-logs', b'not json')[0] == 400
assert [(w, m, a) for _, w, m, a in game.current_chat()] == [('Insight', 'FIRING disk', True)]
assert act('GET', '/settings', 'tok-logs') == (200, {})
assert act('PUT', '/settings', 'tok-logs', {'rules': [{'name': 'disk'}]}) == (200, {'ok': True})
assert act('GET', '/settings', 'tok-logs') == (200, {'rules': [{'name': 'disk'}]})
assert act('PUT', '/settings', 'tok-logs', [1, 2])[0] == 400 and act('GET', '/settings', 'tok-pdu')[0] == 403
assert act('PUT', '/settings', 'tok-logs', {'x': 'y' * game.SETTINGS_MAX})[0] == 400  # too big
print('ok')
