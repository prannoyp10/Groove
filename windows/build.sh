#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
cp main.go "$dir"
mkdir "$dir/app"
cp start.py index.html ../app.py "$dir/app/"
cd "$dir"
curl -fsSL https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip -o python.zip
unzip -q python.zip -d app
printf 'python312.zip\n.\nlib\n' > app/python312._pth
python3 -m pip install --platform win_amd64 --python-version 3.12 --only-binary=:all: --target app/lib --no-compile flask requests mutagen 'yt-dlp[default]' waitress imageio-ffmpeg colorama
mv app/lib/imageio_ffmpeg/binaries/*.exe app/ffmpeg.exe
curl -fsSL https://registry.npmjs.org/node-win-x64/-/node-win-x64-22.16.0.tgz | tar -xzOf - package/bin/node.exe >app/node.exe
curl -fsSL https://registry.npmjs.org/@ffprobe-installer/win32-x64/-/win32-x64-5.1.0.tgz | tar -xzOf - package/ffprobe.exe >app/ffprobe.exe
curl -fsSL https://raw.githubusercontent.com/nodejs/node/v22.16.0/LICENSE -o app/node-license.txt
zip -q1r payload.zip app
GOOS=windows GOARCH=amd64 CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o "$OLDPWD/Groove.exe" main.go
