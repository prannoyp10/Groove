import app, subprocess, tempfile, zipfile
from pathlib import Path
from unittest.mock import patch, Mock
from mutagen.id3 import ID3

def page(start, end, more):
    r=Mock(status_code=200)
    r.json.return_value=dict(items=[{'item':{'name':str(i)}} for i in range(start,end)],
        next=f'https://api.spotify.com/v1/playlists/example/items?offset={end}' if more else None)
    return r

with patch.object(app.requests,'get',side_effect=[page(0,100,True),page(100,200,True),page(200,231,False)]):
    songs=list(app.spotify('playlist','example',{'access_token':'test'}))
    assert [t['name'] for t in songs]==list(map(str,range(231)))

with tempfile.TemporaryDirectory() as d:
    folder=Path(d)
    subprocess.run(['ffmpeg','-loglevel','error','-f','lavfi','-i','sine=duration=1',str(folder/'song.mp3')],check=True)
    with patch.object(app.yt_dlp.YoutubeDL,'extract_info',return_value={'title':'Test','artist':'Artist'}):
        path,name=app.convert({'video':'abcdefghijk'},folder,'192')
    assert ID3(path)['TIT2'].text==['Test']
    dest=folder/'test.zip'
    with patch.object(app,'tracks',return_value=songs), patch.object(app,'convert',return_value=(path,name)):
        app.run(dict(cancel=False,done=0,failed=0),('spotify','playlist','example'),{},'192',dest)
    with zipfile.ZipFile(dest) as z:
        assert len(z.namelist())==231 and z.testzip() is None
assert app.parse('https://music.youtube.com/watch?v=abcdefghijk&list=abc')==('youtube','playlist','abc')
assert app.app.test_client().post('/jobs',json={'link':'https://example.com'}).status_code==400
print('Passed')
