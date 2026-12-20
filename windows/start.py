import os, webbrowser, threading, subprocess
from pathlib import Path
from flask import request, abort
from waitress import create_server

home = Path(__file__).resolve().parent
os.chdir(home)
os.environ['PATH'] = str(home) + os.pathsep + os.environ['PATH']
config = home.parent.parent / 'Spotify.txt'
if not config.exists():
    config.write_text('''# Register http://127.0.0.1:8080/callback at https://developer.spotify.com/dashboard
# Paste your values after each equals sign. Save, then close and reopen Groove.
# Keep this file private.
SPOTIFY_ID=
SPOTIFY_SECRET=
''',encoding='utf-8')
for line in config.read_text(encoding='utf-8-sig').splitlines():
    key, _, value = line.partition('=')
    if key.strip() in ('SPOTIFY_ID','SPOTIFY_SECRET'):
        os.environ[key.strip()] = value.strip()

from app import app
url = 'http://127.0.0.1:8080'
@app.before_request
def local():
    if request.host != '127.0.0.1:8080' or request.headers.get('Origin',url)!=url:
        abort(403)
    if request.method != 'GET' and request.headers.get('X-Groove')!='1':
        abort(403)

@app.post('/setup')
def setup():
    subprocess.Popen([str(Path(os.environ['SystemRoot'])/'System32'/'notepad.exe'), str(config)])
    return '',204

print('Groove | Keep this window open while downloading. Press Ctrl+C to stop.',flush=True)
server = create_server(app,host='127.0.0.1',port=8080,threads=6)
print(url,flush=True)
threading.Timer(.5,webbrowser.open,args=(url,)).start()
server.run()
