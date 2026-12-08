import json, urllib.request, urllib.parse, ssl, os, threading
from http.server import BaseHTTPRequestHandler, HTTPServer
ssl._create_default_https_context = ssl._create_unverified_context
TOKEN = os.environ.get('TOKEN')
BASE = 'https://api.telegram.org/bot' + TOKEN
WEB_URL = 'https://music-bot-i5lg.onrender.com'
D = 'https://api.deezer.com/search?q='
I = 'https://itunes.apple.com/search?term='
CACHE = {}
SENT = set()
def api(m, p):
 try:
  d = json.dumps(p).encode()
  q = urllib.request.Request(BASE + '/' + m, data=d)
  q.add_header('Content-Type', 'application/json')
  with urllib.request.urlopen(q, timeout=15) as r:
   return json.loads(r.read().decode())
 except:
  return {'ok': False}
def msg(cid, tx, btn=None):
 p = {'chat_id': cid, 'text': tx}
 if btn:
  p['reply_markup'] = {'inline_keyboard': btn}
 return api('sendMessage', p)
def emsg(cid, mid, tx, btn=None):
 p = {'chat_id': cid, 'message_id': mid, 'text': tx}
 if btn:
  p['reply_markup'] = {'inline_keyboard': btn}
 return api('editMessageText', p)
def aud(cid, url, ti, ar, cap):
 try:
  if not url or len(url) < 10:
   return None
  p = {'chat_id': cid, 'audio': url}
  p['title'] = ti[:30]
  p['performer'] = ar[:30]
  p['caption'] = cap
  return api('sendAudio', p)
 except:
  return None
def getj(url):
 try:
  with urllib.request.urlopen(url, timeout=12) as r:
   return json.loads(r.read().decode())
 except:
  return {}
def search_artists(qry):
 q = urllib.parse.quote(qry.strip())
 arts = {}
 d = getj(D + q)
 for it in d.get('data', [])[:100]:
  ar = it.get('artist', {})
  aid = str(ar.get('id', ar.get('name', '')))
  nm = ar.get('name', qry)
  if aid not in arts:
   arts[aid] = {'name': nm, 'id': aid}
 return list(arts.values())
def search_songs(artist_name):
 q = urllib.parse.quote(artist_name)
 out = []
 seen = set()
 def add(nm, ar, pv):
  if not nm:
   return
  k = nm.lower().strip()
  if k in seen:
   return
  seen.add(k)
  out.append({'n': nm, 'a': ar, 'pv': pv})
 d = getj(D + q)
 for it in d.get('data', [])[:100]:
  nm = it.get('title', '')
  ar = it.get('artist', {}).get('name', artist_name)
  if ar.lower() != artist_name.lower():
   continue
  pv = it.get('preview', '')
  add(nm, ar, pv)
 u = I + q + '&media=music&entity=song&limit=200'
 d = getj(u)
 for it in d.get('results', []):
  ar = it.get('artistName', '')
  if ar.lower() != artist_name.lower():
   continue
  nm = it.get('trackName', '')
  pv = it.get('previewUrl', '')
  add(nm, ar, pv)
 return out
def getau(tr):
 hosts = ['https://pipedapi.kavin.rocks', 'https://pipedapi.adminforge.de', 'https://pipedapi.leptons.xyz', 'https://pipedapi-libre.kavin.rocks']
 for P2 in hosts:
  try:
   q = urllib.parse.quote(tr['a'] + ' ' + tr['n'])
   u = P2 + '/search?q=' + q + '&filter=all'
   d = getj(u)
   if not d.get('items'):
    continue
   vid = d['items'][0]['url'].split('=')[-1]
   u2 = P2 + '/streams/' + vid
   s = getj(u2)
   a = s.get('audioStreams', [])
   if not a:
    continue
   a.sort(key=lambda x: x.get('bitrate', 0))
   url = a[-1]['url']
   if url and len(url) > 10:
    return url
  except:
   continue
 return None
def kb(cid, pg=0):
 tr = CACHE[cid]['tracks']
 st = pg * 10
 b = []
 b.append([{'text': 'Глубокий поиск', 'callback_data': 'deep'}])
 for i, t in enumerate(tr[st:st+10]):
  nm = t['n'] + ' • ' + t['a']
  nm = nm[:60]
  b.append([{'text': nm, 'callback_data': 'song:' + str(st+i)}])
 tot = (len(tr) + 9) // 10
 nav = []
 if pg > 0:
  nav.append({'text': '⬅️', 'callback_data': 'page:' + str(pg-1)})
 else:
  nav.append({'text': '⬅️', 'callback_data': 'none'})
 nav.append({'text': '⏬', 'callback_data': 'none'})
 if pg < tot - 1:
  nav.append({'text': '➡️', 'callback_data': 'page:' + str(pg+1)})
 else:
  nav.append({'text': '➡️', 'callback_data': 'none'})
 b.append(nav)
 return b
def artist_kb(arts):
 b = []
 for i, a in enumerate(arts[:10]):
  nm = a['name'][:50]
  b.append([{'text': nm, 'callback_data': 'artist:' + str(i)}])
 b.append([{'text': 'Бас мәзір', 'callback_data': 'menu'}])
 return b
def handle(up):
 try:
  if 'callback_query' in up:
   cq = up['callback_query']
   cid = cq['message']['chat']['id']
   mid = cq['message']['message_id']
   cb = cq['data']
   api('answerCallbackQuery', {'callback_query_id': cq['id']})
   if cb.startswith('page:'):
    pg = int(cb.split(':')[1])
    tx = '🎤 ' + CACHE[cid]['query']
    emsg(cid, mid, tx, kb(cid, pg))
   elif cb == 'deep':
    qy = CACHE[cid]['query']
    msg(cid, '🔍 Іздеп жатыр...')
    tr = search_songs(qy)
    CACHE[cid]['tracks'] = tr
    emsg(cid, mid, '🎤 ' + qy, kb(cid, 0))
   elif cb.startswith('artist:'):
    idx = int(cb.split(':')[1])
    art = CACHE[cid]['artists'][idx]
    msg(cid, '🔍 Іздеп жатыр...')
    tr = search_songs(art['name'])
    CACHE[cid]['query'] = art['name']
    CACHE[cid]['tracks'] = tr
    msg(cid, '🎤 ' + art['name'], kb(cid, 0))
   elif cb.startswith('song:'):
    k = str(cid) + cb
    if k in SENT:
     return
    SENT.add(k)
    tr = CACHE[cid]['tracks'][int(cb.split(':')[1])]
    msg(cid, '🔍 Іздеп жатыр...')
    au = getau(tr)
    if au:
     aud(cid, au, tr['n'], tr['a'], 'Tolyq nusqa')
    else:
     demo = tr.get('pv', '')
     if demo and len(demo) > 10:
      aud(cid, demo, tr['n'], tr['a'], 'Demo - 30 sek - Tolyq tabylmady')
     else:
      msg(cid, 'Tabylmady')
   elif cb == 'menu':
    emsg(cid, mid, '🎵 Музыка Бот')
   return
  mg = up.get('message')
  if not mg:
   mg = up.get('channel_post')
  if not mg:
   return
  cid = mg['chat']['id']
  tx = mg.get('text', '')
  if tx == '/start':
   msg(cid, '🎵 Музыка Бот - Anshinin atyn jaz')
   return
  msg(cid, '🔍 Іздеп жатыр...')
  arts = search_artists(tx)
  if not arts:
   msg(cid, 'Tabylmady')
   return
  if len(arts) == 1:
   tr = search_songs(arts[0]['name'])
   CACHE[cid] = {'query': arts[0]['name'], 'tracks': tr, 'artists': arts}
   msg(cid, '🎤 ' + arts[0]['name'], kb(cid, 0))
  else:
   CACHE[cid] = {'query': tx, 'tracks': [], 'artists': arts}
   msg(cid, 'Қай әнші? Таңда:', artist_kb(arts))
 except:
  pass
class H(BaseHTTPRequestHandler):
 def do_GET(self):
  self.send_response(200)
  self.end_headers()
  self.wfile.write(b'Bot is alive!')
 def do_POST(self):
  try:
   ln = int(self.headers.get('Content-Length', 0))
   data = self.rfile.read(ln)
   up = json.loads(data.decode())
   threading.Thread(target=handle, args=(up,), daemon=True).start()
  except:
   pass
  self.send_response(200)
  self.end_headers()
  self.wfile.write(b'OK')
 def log_message(self, *a):
  pass
port = int(os.environ.get('PORT', 8000))
try:
 api('deleteWebhook', {'drop_pending_updates': True})
 api('setWebhook', {'url': WEB_URL + '/webhook'})
 print('Webhook qosyldy: ' + WEB_URL)
except:
 pass
HTTPServer(('0.0.0.0', port), H).serve_forever()
