import os, re, secrets, time, tempfile, threading, queue, zipfile
from pathlib import Path
from urllib.parse import urlparse, parse_qs, urlencode
import requests, yt_dlp
from flask import Flask, request, session, redirect, send_file, abort
from mutagen.id3 import ID3, TIT2, TPE1, TALB, TDRC, TRCK, APIC, TPE2

app = Flask(__name__)
app.secret_key = secrets.token_bytes(32)
app.config.update(SESSION_COOKIE_SAMESITE='Lax', MAX_CONTENT_LENGTH=8192)
client = os.getenv('SPOTIFY_ID'), os.getenv('SPOTIFY_SECRET')
callback = os.getenv('CALLBACK','http://127.0.0.1:8080/callback')
tokens, jobs = {}, {}
pending = queue.Queue()
root = tempfile.TemporaryDirectory()

@app.get('/')
def home():
    return send_file('index.html')

@app.get('/account')
def account():
    return dict(configured=all(client), connected=session.get('uid') in tokens)

@app.get('/connect')
def connect():
    if not all(client):
        abort(400)
    session['state'] = secrets.token_urlsafe()
    return redirect('https://accounts.spotify.com/authorize?' + urlencode(dict(
        client_id=client[0], response_type='code', redirect_uri=callback,
        scope='playlist-read-private playlist-read-collaborative', state=session['state'])))

def token(**data):
    r = requests.post('https://accounts.spotify.com/api/token', auth=client, data=data, timeout=20)
    if not r.ok:
        raise ValueError('Spotify authorization failed. Reconnect and check credentials.')
    return r.json()

@app.get('/callback')
def authorize():
    if session.pop('state', None) != request.args.get('state','') or not request.args.get('code'):
        return redirect('/?failed')
    try:
        t = token(grant_type='authorization_code', code=request.args['code'], redirect_uri=callback)
    except (ValueError,requests.RequestException):
        return redirect('/?failed')
    session['uid'] = secrets.token_urlsafe()
    tokens[session['uid']] = t
    return redirect('/')

@app.post('/disconnect')
def disconnect():
    tokens.pop(session.pop('uid',None),None)
    return '',204

def parse(link):
    u = urlparse(link.strip())
    h, q = u.hostname, parse_qs(u.query)
    if u.scheme != 'https':
        raise ValueError('Use a full https:// link.')
    if h == 'open.spotify.com':
        m = re.fullmatch(r'/(?:intl-[\w-]+/)?(track|playlist)/([a-zA-Z0-9]{22})/?',u.path)
        if m:
            return 'spotify', *m.groups()
    if h in ('youtu.be','youtube.com','www.youtube.com','music.youtube.com','m.youtube.com'):
        pl = q.get('list',[''])[0]
        if re.fullmatch(r'[\w-]+',pl):
            return 'youtube','playlist',pl
        vid = q.get('v',[u.path.split('/')[-1]])[0]
        if re.fullmatch(r'[\w-]{11}',vid):
            return 'youtube','track',vid
    raise ValueError('Paste a YouTube or Spotify track or playlist URL.')

def spotify(kind, key, auth):
    url = 'https://api.spotify.com/v1/' + ('tracks/'+key if kind=='track' else 'playlists/'+key+'/items?limit=100')
    seen = set()
    while url:
        if url in seen or not url.startswith('https://api.spotify.com/'):
            raise ValueError('Spotify returned invalid pagination.')
        seen.add(url)
        for attempt in range(5):
            r = requests.get(url, headers={'Authorization':'Bearer '+auth['access_token']}, timeout=30)
            if r.status_code == 401:
                auth.update(token(grant_type='refresh_token',refresh_token=auth['refresh_token']))
            elif r.status_code == 429:
                time.sleep(int(r.headers.get('Retry-After',5)))
            else:
                break
        if not r.ok:
            raise ValueError(f'Spotify error {r.status_code}. Check your app permissions and playlist access.')
        data = r.json()
        if kind=='track':
            yield data
            return
        for item in data['items']:
            yield (item or {}).get('item') or (item or {}).get('track')
        url = data.get('next')

def tracks(source, kind, key, auth):
    if source=='spotify':
        yield from spotify(kind,key,auth)
    elif kind=='track':
        yield {'video':key}
    else:
        with yt_dlp.YoutubeDL(dict(extract_flat=True,quiet=True,lazy_playlist=True)) as y:
            for item in y.extract_info('https://www.youtube.com/playlist?list='+key,download=False)['entries']:
                yield {'video':item['id']} if item else None

def convert(t, folder, rate):
    video = t.get('video')
    if video:
        if not re.fullmatch(r'[\w-]{11}',video):
            raise ValueError('Invalid video')
        url = 'https://www.youtube.com/watch?v='+video
    else:
        artist = ', '.join(a['name'] for a in t['artists'])
        url = 'ytsearch1:'+artist+' '+t['name']+' official audio'
    opts = dict(quiet=True, format='bestaudio/best', noplaylist=True,
                js_runtimes={'node':{}}, socket_timeout=30,
                outtmpl=str(folder/'song.%(ext)s'),
                postprocessors=[dict(key='FFmpegExtractAudio',preferredcodec='mp3',preferredquality=rate)])
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(url,download=True)
        if not video:
            info = info['entries'][0]
            if abs(info['duration']-t['duration_ms']/1000)>15:
                raise ValueError('Match differs by over 15 seconds')
    if video:
        title = info.get('track') or info['title']
        artist = info.get('artist') or info.get('uploader') or 'Unknown'
        album, date, num, art, band = info.get('album'), (info.get('release_date') or info.get('upload_date') or '')[:4], info.get('track_number'), info.get('thumbnail'), None
    else:
        a = t['album']
        title, album, date, num = t['name'], a['name'], a.get('release_date'), t.get('track_number')
        art = (a.get('images') or [{}])[0].get('url')
        band = ', '.join(x['name'] for x in a.get('artists',[]))
    tags = ID3()
    for frame,value in [(TIT2,title),(TPE1,artist),(TALB,album),(TDRC,date),(TRCK,num),(TPE2,band)]:
        if value:
            tags.add(frame(encoding=3,text=str(value)))
    if art and art.startswith(('https://i.scdn.co/','https://i.ytimg.com/')):
        try:
            img = requests.get(art,timeout=10).content
            if img.startswith(b'\xff\xd8'):
                tags.add(APIC(mime='image/jpeg',type=3,data=img))
        except requests.RequestException:
            pass
    path = folder/'song.mp3'
    tags.save(path,v2_version=3)
    name = re.sub(r'[^\w .(),&+-]','_',artist+' - '+title).encode()[:200].decode(errors='ignore')
    return path, name.strip('. ') + '.mp3'

def run(j, spec, auth, rate, dest):
    j['status']='Reading playlist' if spec[1]=='playlist' else 'Finding track'
    archive = zipfile.ZipFile(dest,'w') if spec[1]=='playlist' else None
    try:
        for n,t in enumerate(tracks(*spec,auth),1):
            if j['cancel']:
                return
            j['status']=f"Converting {n} · {(t or {}).get('name') or spec[0].title()}"
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    if not t or t.get('is_local'):
                        raise ValueError('Unavailable track')
                    path,name = convert(t,Path(tmp),rate)
                    if archive:
                        archive.write(path,f'{n:04} {name}')
                    else:
                        path.replace(dest)
                        j['file']=name
                j['done']+=1
            except Exception as e:
                if not archive:
                    raise
                j['failed']+=1
                j['last']=str(e)[-220:]
        if not j['done']:
            raise ValueError(j.get('last','No accessible songs found.'))
    finally:
        if archive:
            archive.close()

def worker():
    while True:
        try:
            args = pending.get(timeout=30)
        except queue.Empty:
            args = None
        if args:
            j = args[0]
            try:
                if not j['cancel']:
                    run(*args)
                j['status']='Cancelled' if j['cancel'] else 'Ready'
            except Exception as e:
                j['status']='Failed'
                j['last']=re.sub(r'\x1b\[[0-9;]*m','',str(e))[-300:]
            if j['status']!='Ready':
                args[-1].unlink(missing_ok=True)
            j['finished']=time.time()
        for k,v in list(jobs.items()):
            if time.time()-v.get('finished',time.time())>21600:
                (Path(root.name)/k).unlink(missing_ok=True)
                jobs.pop(k,None)

@app.post('/jobs')
def create():
    d=request.get_json()
    try:
        spec=parse(d['link'])
    except ValueError as e:
        return dict(error=str(e)),400
    auth=tokens.get(session.get('uid'))
    if spec[0]=='spotify' and not auth:
        return dict(error='Connect Spotify first using the button above.'),400
    if d['rate'] not in ('128','192','256','320'):
        abort(400)
    k=secrets.token_urlsafe()
    jobs[k]=j=dict(status='Queued',done=0,failed=0,file='Groove.zip',cancel=False)
    pending.put((j,spec,auth,d['rate'],Path(root.name)/k))
    return dict(id=k)

@app.route('/jobs/<key>',methods=['GET','DELETE'])
def status(key):
    j=jobs.get(key)
    if not j:
        abort(404)
    if request.method=='DELETE':
        j['cancel']=True
    if 'download' in request.args and j['status']=='Ready':
        return send_file(Path(root.name)/key,as_attachment=True,download_name=j['file'])
    return j

threading.Thread(target=worker,daemon=True).start()
