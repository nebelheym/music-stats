"""Hourly: pull recently played tracks from Spotify and append them to recent.json.
The refresh token lives in token.enc, encrypted with AES-GCM; the key is the SP_KEY secret."""
import base64, datetime, json, os, sys, urllib.parse, urllib.request
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

CID = '66401cb057df4e25b69458a74366d163'
key = base64.b64decode(os.environ['SP_KEY'])
if not os.path.exists('token.enc'):
    sys.exit('token.enc is missing: run the setup on auth.html first')
blob = base64.b64decode(open('token.enc').read().strip())
refresh = AESGCM(key).decrypt(blob[:12], blob[12:], None).decode()

def post(url, data):
    req = urllib.request.Request(url, urllib.parse.urlencode(data).encode(), {'Content-Type': 'application/x-www-form-urlencoded'})
    return json.load(urllib.request.urlopen(req))

tok = post('https://accounts.spotify.com/api/token', {'grant_type': 'refresh_token', 'refresh_token': refresh, 'client_id': CID})
if tok.get('refresh_token') and tok['refresh_token'] != refresh:
    iv = os.urandom(12)
    ct = AESGCM(key).encrypt(iv, tok['refresh_token'].encode(), None)
    open('token.enc', 'w').write(base64.b64encode(iv + ct).decode())

rec = json.load(open('recent.json')) if os.path.exists('recent.json') else {'after': 0, 'plays': []}
url = 'https://api.spotify.com/v1/me/player/recently-played?' + urllib.parse.urlencode({'limit': 50, 'after': rec['after']})
data = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={'Authorization': 'Bearer ' + tok['access_token']})))
seen = {p['t'] for p in rec['plays']}
new = []
for it in data.get('items', []):
    tr = it['track']
    if it['played_at'] in seen:
        continue
    new.append({'t': it['played_at'], 'n': tr['name'], 'a': tr['artists'][0]['name'] if tr['artists'] else '', 'id': tr['id'], 'ms': tr['duration_ms']})
if new:
    rec['plays'] = sorted(rec['plays'] + new, key=lambda p: p['t'])
    cur = (data.get('cursors') or {}).get('after')
    if cur:
        rec['after'] = int(cur)
rec['checked'] = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%MZ')
json.dump(rec, open('recent.json', 'w'), ensure_ascii=False, separators=(',', ':'))
print(f'{len(new)} new plays, {len(rec["plays"])} total')
