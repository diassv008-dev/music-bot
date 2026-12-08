import json
import time
import urllib.request
import urllib.parse
import ssl
import os
ssl._create_default_https_context = ssl._create_unverified_context

TOKEN = os.environ.get("TOKEN")
BASE = f"https://api.telegram.org/bot{TOKEN}"

CACHE = {}
SENT = set()

def api(method, payload):
    url = BASE + "/" + method
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode())

def send_message(chat_id, text, buttons=None):
    p = {"chat_id": chat_id, "text": text, "parse_mode": "HTML"}
    if buttons:
        p["reply_markup"] = {"inline_keyboard": buttons}
    return api("sendMessage", p)

def edit_message(chat_id, msg_id, text, buttons=None):
    p = {"chat_id": chat_id, "message_id": msg_id, "text": text, "parse_mode": "HTML"}
    if buttons:
        p["reply_markup"] = {"inline_keyboard": buttons}
    return api("editMessageText", p)

def send_audio(chat_id, audio_url, title, artist):
    p = {"chat_id": chat_id, "audio": audio_url, "title": title, "performer": artist, "caption": f"🎧 {title} - {artist}"}
    return api("sendAudio", p)

def search_artist_all_songs(query):
    q = urllib.parse.quote(query)
    url = f"https://itunes.apple.com/search?term={q}&media=music&entity=song&limit=200&country=KZ"
    with urllib.request.urlopen(url) as resp:
        return json.loads(resp.read().decode())

def get_youtube_audio(artist, name):
    try:
        q = urllib.parse.quote(f"{artist} {name}")
        search_url = f"https://pipedapi.kavin.rocks/search?q={q}&filter=music_songs"
        with urllib.request.urlopen(search_url, timeout=15) as resp:
            data = json.loads(resp.read().decode())
        if not data.get("items"):
            return None
        video_id = data["items"][0]["url"].split("=")[-1]
        stream_url = f"https://pipedapi.kavin.rocks/streams/{video_id}"
        with urllib.request.urlopen(stream_url, timeout=15) as resp:
            streams = json.loads(resp.read().decode())
        audios = streams.get("audioStreams", [])
        if not audios:
            return None
        audios.sort(key=lambda x: x.get("bitrate", 0), reverse=True)
        return audios[0]["url"]
    except Exception as e:
        print("YouTube қате:", e)
        return None

def make_keyboard(chat_id, page=0):
    tracks = CACHE[chat_id]["tracks"]
    per_page = 10
    start = page * per_page
    end = start + per_page
    page_tracks = tracks[start:end]
    buttons = []
    buttons.append([{"text": "🔍 Глубокий поиск", "callback_data": "deep"}])
    for i, t in enumerate(page_tracks):
        idx = start + i
        buttons.append([{"text": f"{t.get('trackName')} • {t.get('artistName')}", "callback_data": f"song:{idx}"}])
    total_pages = (len(tracks) + per_page - 1) // per_page
    nav = []
    if page > 0:
        nav.append({"text": "⬅️", "callback_data": f"page:{page-1}"})
    nav.append({"text": f"{page+1}/{total_pages} ⏬", "callback_data": "none"})
    if page < total_pages - 1:
        nav.append({"text": "➡️", "callback_data": f"page:{page+1}"})
    buttons.append(nav)
    return buttons

print("Бот іске қосылды!")
offset = 0
while True:
    try:
        url = BASE + f"/getUpdates?offset={offset}&timeout=30"
        with urllib.request.urlopen(url, timeout=35) as resp:
            data = json.loads(resp.read().decode())
        for update in data.get("result", []):
            offset = update["update_id"] + 1
            if "callback_query" in update:
                cq = update["callback_query"]
                chat_id = cq["message"]["chat"]["id"]
                msg_id = cq["message"]["message_id"]
                cb_data = cq["data"]
                api("answerCallbackQuery", {"callback_query_id": cq["id"]})
                if cb_data.startswith("page:"):
                    page = int(cb_data.split(":")[1])
                    CACHE[chat_id]["page"] = page
                    query = CACHE[chat_id]["query"]
                    edit_message(chat_id, msg_id, f"🎤 <b>{query}</b>\n📀 Барлығы: {len(CACHE[chat_id]['tracks'])} ән\n\nТаңда:", make_keyboard(chat_id, page))
                elif cb_data.startswith("song:"):
                    key = f"{chat_id}_{msg_id}_{cb_data}"
                    if key in SENT:
                        continue
                    SENT.add(key)
                    idx = int(cb_data.split(":")[1])
                    track = CACHE[chat_id]["tracks"][idx]
                    name = track.get('trackName')
                    artist = track.get('artistName')
                    send_message(chat_id, f"⏳ <b>{name} - {artist}</b> жүктеліп жатыр...")
                    audio_url = get_youtube_audio(artist, name)
                    if audio_url:
                        send_audio(chat_id, audio_url, name, artist)
                    else:
                        send_message(chat_id, "😔 Табылмады")
                elif cb_data == "deep":
                    query = CACHE[chat_id]["query"]
                    tracks = search_artist_all_songs(query)
                    CACHE[chat_id]["tracks"] = tracks
                    CACHE[chat_id]["page"] = 0
                    edit_message(chat_id, msg_id, f"🎤 <b>{query}</b>\n📀 Барлығы: {len(tracks)} ән\n\nТаңда:", make_keyboard(chat_id, 0))
                continue
            msg = update.get("message")
            if not msg:
                continue
            chat_id = msg["chat"]["id"]
            text = msg.get("text", "")
            if text == "/start":
                send_message(chat_id, "🎵 <b>Музыка Бот</b>\n\nӘншінің атын жаз, мен оның барлық әнін шығарамын.")
                continue
            tracks = search_artist_all_songs(text)
            if not tracks:
                send_message(chat_id, "😔 Табылмады")
                continue
            CACHE[chat_id] = {"query": text, "tracks": tracks, "page": 0}
            artist = tracks[0].get('artistName', text)
            send_message(chat_id, f"🎤 <b>{artist}</b>\n📀 Барлығы: {len(tracks)} ән\n\nТаңда:", make_keyboard(chat_id, 0))
    except Exception as e:
        print("Қате:", e)
        time.sleep(2)
