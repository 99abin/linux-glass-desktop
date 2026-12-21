#!/usr/bin/python3
"""Install the user app and Nautilus provider; system packages are separate."""
from pathlib import Path
import argparse
import hashlib
import json
import platform
import shutil
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parent

def fetch(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'linux-glass-desktop-installer'})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()

def install(skip_download=False):
    if platform.system() != 'Linux' or platform.machine() not in ('x86_64', 'AMD64'):
        raise RuntimeError('This installer downloads the Linux x86_64 yt-dlp build.')
    home = Path.home()
    target = home / '.local/share/glass-add-music'
    target.mkdir(parents=True, exist_ok=True)
    for name in ['app.py', 'backend.py', 'style.css']:
        shutil.copy2(ROOT / name, target / name)
    extension = home / '.local/share/nautilus-python/extensions/glass-add-music.py'
    extension.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(ROOT / 'nautilus-add-music.py', extension)
    binary = target / 'bin/yt-dlp'
    if not skip_download:
        release = json.loads(fetch('https://api.github.com/repos/yt-dlp/yt-dlp/releases/latest'))
        assets = {asset['name']:asset['browser_download_url'] for asset in release['assets']}
        data = fetch(assets['yt-dlp_linux'])
        sums = fetch(assets['SHA2-256SUMS']).decode()
        expected = next(line.split()[0] for line in sums.splitlines() if line.split()[-1] == 'yt-dlp_linux')
        if hashlib.sha256(data).hexdigest() != expected:
            raise RuntimeError('yt-dlp checksum did not match; nothing was executed.')
        binary.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=binary.parent, delete=False) as stream:
            stream.write(data)
            temp = Path(stream.name)
        temp.chmod(0o755)
        temp.replace(binary)
        print('Installed verified yt-dlp', release['tag_name'])
    elif not binary.is_file():
        raise RuntimeError('No existing yt-dlp. Omit --skip-download.')
    launcher = home / '.local/bin/glass-add-music'
    launcher.parent.mkdir(parents=True, exist_ok=True)
    launcher.write_text('#!/usr/bin/python3\nfrom pathlib import Path\nimport os, sys\nos.execv("/usr/bin/python3", ["/usr/bin/python3", str(Path.home()/".local/share/glass-add-music/app.py"), *sys.argv[1:]])\n')
    launcher.chmod(0o755)
    (home / 'Music').mkdir(exist_ok=True)
    print('Installed Add Music for ~/Music and its subfolders.')
    print('System dependency (once): sudo apt install python3-nautilus ffmpeg python3-gi python3-cairo')
    print('Then close/reopen Files, or run: nautilus -q')

if __name__ == '__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--skip-download',action='store_true')
    args=parser.parse_args()
    install(args.skip_download)
