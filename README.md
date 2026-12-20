# Groove

Personal, single-user music downloader. Install Docker Desktop or Docker Engine with Compose. Unzip the project and open a terminal inside the groove folder.

    docker compose up -d --build

Visit http://127.0.0.1:8080 (use this exact address for Spotify). YouTube works without Spotify setup. Stop with `docker compose down`. For extractor updates use `docker compose build --no-cache && docker compose up -d`.

## Optional Spotify setup

1. Create a Web API app at https://developer.spotify.com/dashboard and register the exact redirect URI `http://127.0.0.1:8080/callback`. Follow Spotify account, Premium and user allowlist requirements where applicable.
2. Create a file named .env beside compose.yaml containing these two lines with your own values. Keep it private.

       SPOTIFY_ID=your_client_id
       SPOTIFY_SECRET=your_client_secret

3. Run `docker compose up -d` again. Choose Connect Spotify and approve access. Paste a full open.spotify.com track or playlist link. Development mode can restrict access to playlists you own or collaborate on. The app follows Spotify's next links until exhausted and retries rate limits. It cannot unlock inaccessible playlists.

Spotify provides metadata only. Groove searches YouTube for each title and artist and rejects results differing by more than 15 seconds. Matches may be incorrect. Only use material you're authorized to download and follow platform terms. YouTube may block automated or hosted requests. Private, unavailable and region-restricted videos may fail. A YouTube URL with list= imports the playlist, so use a clean video link for a single track. Avoid endless mixes.

## Hosting and storage

Compose binds only to loopback. For a VPS use an SSH tunnel such as `ssh -L 8080:127.0.0.1:8080 user@server` and open the same local address. For a custom domain put access control and HTTPS in front, set CALLBACK=https://your-domain.example/callback in .env and register that URI. Do not expose publicly without authentication and resource controls. Keep one worker because jobs and credentials live in memory. Restart clears sessions and jobs. Temporary files use container storage. Recreate the container to reclaim leftovers after abnormal shutdown.

Select an output bitrate, queue a link, then choose Save MP3 or Save ZIP. Encoding cannot restore missing audio quality. Available ID3 fields include title, artist, album, date, track number and JPEG cover. ZIP entries preserve playlist order. Failed items are counted and the last error is shown. Cancellation takes effect between tracks. Completed files expire after six hours. There is no app track-count cap. Allow disk space for the full ZIP plus conversion scratch space. At 320 kbps, 1,000 four-minute songs need about 10 GB.

## Local checks

With Python 3.12, FFmpeg and Node 22 installed, create a virtual environment, install requirements.txt and run `python test.py`. Tests use simulated remote responses and generated audio. To run without Docker use `gunicorn --threads 8 -b 127.0.0.1:8080 app:app` with the Spotify environment variables exported if needed.

## Windows launcher

To build for Windows x64 on Linux with Go, Python 3 and pip, curl, tar, zip and unzip, run `bash windows/build.sh`. It downloads dependencies and creates windows/Groove.exe. Dependency versions can vary between builds. The Windows UI is in windows/index.html and shares the root app.py backend. Change the win64-v1 cache name in main.go when updating the bundled app.

On Windows, launch Groove.exe and keep its console open. The browser opens automatically. Click Connect Spotify to edit the local Spotify.txt file, save it and restart Groove before signing in. The launcher stores the unpacked app and settings in %LOCALAPPDATA%\Groove. Keep Spotify.txt private. The executable is unsigned.
