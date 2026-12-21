"""Folder validation and cancellable yt-dlp process for Add Music."""
from pathlib import Path
from urllib.parse import urlsplit
import json
import os
import shutil
import signal
import subprocess

ROOT = Path(__file__).resolve().parent

def music_folder(value, home=None):
    root = ((home or Path.home()) / 'Music').resolve()
    folder = Path(value).expanduser().resolve(strict=True)
    if not folder.is_dir() or not folder.is_relative_to(root):
        raise ValueError('Choose a folder inside ~/Music.')
    if not os.access(folder, os.W_OK):
        raise ValueError('This folder is not writable.')
    return folder

def youtube_url(value):
    value = value.strip()
    url = urlsplit(value)
    host = (url.hostname or '').lower()
    if (url.scheme != 'https' or url.username or url.password or url.port not in (None, 443)
            or host not in {'youtube.com', 'www.youtube.com', 'm.youtube.com', 'music.youtube.com', 'youtu.be'}
            or url.path in ('', '/')):
        raise ValueError('Paste a full https:// YouTube video or playlist link.')
    return value

def downloader():
    candidates = [ROOT / 'bin/yt-dlp', Path.home() / '.local/share/glass-add-music/bin/yt-dlp']
    for path in candidates:
        if path.is_file() and os.access(path, os.X_OK):
            return str(path)
    found = shutil.which('yt-dlp')
    if not found:
        raise RuntimeError('yt-dlp is missing. Run the Add Music installer again.')
    return found

def command(folder, url):
    if not shutil.which('ffmpeg'):
        raise RuntimeError('FFmpeg is missing. Install the ffmpeg system package.')
    args = [downloader(), '--ignore-config', '--newline', '--no-colors', '--no-simulate',
            '--yes-playlist', '--ignore-errors', '--no-overwrites', '--no-mtime',
            '--socket-timeout', '20', '--retries', '3', '--fragment-retries', '3',
            '-f', 'bestaudio/best', '--extract-audio', '--audio-format', 'mp3',
            '--audio-quality', '0', '--embed-metadata', '--windows-filenames',
            '--paths', str(folder), '-o', '%(title).160B [%(id)s].%(ext)s',
            '--progress-template', 'download:GLASS_PROGRESS %(progress)j',
            '--progress-template', 'postprocess:GLASS_POST %(progress)j',
            '--print', 'before_dl:GLASS_START {"title":%(title)j,"index":%(playlist_index|0)s,"count":%(playlist_count,n_entries|0)s}',
            '--print', 'after_move:GLASS_DONE {"path":%(filepath)j}']
    node = shutil.which('node')
    if node:
        args += ['--js-runtimes', 'node:' + node]
    return args + ['--', youtube_url(url)]

class Download:
    def __init__(self, folder, url):
        self.folder, self.url = music_folder(folder), youtube_url(url)
        self.process = None
        self.cancelled = False

    def cancel(self):
        self.cancelled = True
        if self.process and self.process.poll() is None:
            try: os.killpg(self.process.pid, signal.SIGTERM)
            except ProcessLookupError: pass

    def run(self, notify):
        errors, completed = [], set()
        self.process = subprocess.Popen(command(self.folder, self.url), stdout=subprocess.PIPE,
                                        stderr=subprocess.STDOUT, text=True, bufsize=1,
                                        start_new_session=True)
        if self.cancelled:
            self.cancel()
        for line in self.process.stdout:
            line = line.strip()
            if line.startswith('GLASS_'):
                name, _, payload = line.partition(' ')
                try: data = json.loads(payload)
                except (ValueError, TypeError): continue
                if name == 'GLASS_DONE':
                    path = Path(data.get('path', ''))
                    if path.is_file() and path.suffix.lower() == '.mp3' and path.resolve().parent == self.folder:
                        completed.add(str(path))
                notify(name, data)
            elif 'ERROR:' in line:
                errors.append(line.split('ERROR:', 1)[1].strip()[:500])
                errors = errors[-3:]
        status = self.process.wait()
        self.process.stdout.close()
        if self.cancelled:
            notify('cancelled', {'count': len(completed)})
        elif status or not completed or errors:
            notify('error', {'count': len(completed), 'message': '\n'.join(errors) or 'No MP3 was saved. Check the link and connection, then retry.'})
        else:
            notify('complete', {'count': len(completed)})
