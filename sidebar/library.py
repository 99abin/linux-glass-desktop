"""Local Music folder indexing and playback queue, independent of the UI."""
from pathlib import Path
import os
import random
import json
import shutil
import subprocess
from functools import lru_cache

AUDIO = {'.mp3','.m4a','.aac','.ogg','.oga','.opus','.flac','.wav','.wma','.aiff','.aif','.mp4','.webm'}

def folder_path(value, root):
    path=Path(value).resolve(strict=True)
    root=Path(root).resolve()
    if not path.is_dir() or not path.is_relative_to(root):
        raise ValueError('Choose a playlist inside ~/Music.')
    return path

def added_time(path):
    """Filesystem creation time, with modification time as the fallback."""
    from gi.repository import Gio
    try:
        info=Gio.File.new_for_path(str(path)).query_info(
            'time::created,time::created-usec,time::modified,time::modified-usec',
            Gio.FileQueryInfoFlags.NONE,None)
        key='time::created' if info.get_attribute_uint64('time::created') else 'time::modified'
        return info.get_attribute_uint64(key)*1000000+info.get_attribute_uint32(key+'-usec')
    except Exception:
        try:return Path(path).stat().st_mtime_ns//1000
        except OSError:return float('inf')

def tracks_in(folder, root):
    folder=folder_path(folder, root)
    tracks=[]
    for parent, dirs, files in os.walk(folder, followlinks=False):
        dirs[:]=sorted(d for d in dirs if not d.startswith('.') and not (Path(parent)/d).is_symlink())
        for name in sorted(files, key=str.casefold):
            path=Path(parent)/name
            if path.suffix.lower() in AUDIO and path.resolve().is_relative_to(Path(root).resolve()):
                tracks.append(str(path))
    return sorted(tracks,key=lambda path:(added_time(path),path.casefold(),path))

@lru_cache(maxsize=2048)
def _read_title(path, mtime, size):
    probe=shutil.which('ffprobe')
    if probe:
        try:
            result=subprocess.run([probe,'-v','error','-show_entries','format_tags=title',
                                   '-of','json',path],capture_output=True,text=True,timeout=3,check=True)
            tags=json.loads(result.stdout).get('format',{}).get('tags',{})
            title=next((value.strip() for key,value in tags.items()
                        if key.lower()=='title' and isinstance(value,str) and value.strip()),None)
            if title:return title
        except (OSError,subprocess.SubprocessError,ValueError):pass
    return Path(path).stem

def track_title(path):
    path=Path(path)
    try:
        stat=path.stat()
        return _read_title(str(path),stat.st_mtime_ns,stat.st_size)
    except OSError:return path.stem

def track_path(value, root):
    path=Path(value).resolve(strict=True)
    if not path.is_file() or path.suffix.lower() not in AUDIO or not path.is_relative_to(Path(root).resolve()):
        raise ValueError('Choose an audio file inside ~/Music.')
    return path

def playlists(root):
    root=Path(root)
    if not root.is_dir():return []
    rows=[]
    # Folders always precede loose songs, independently of their names.
    for folder in sorted(root.iterdir(),key=lambda p:p.name.casefold()):
        if folder.name.startswith('.') or not folder.is_dir():continue
        try:
            folder_path(folder,root)
            rows.append({'kind':'playlist','name':folder.name,'path':str(folder),
                         'folder':str(folder),'count':len(tracks_in(folder,root))})
        except (OSError,ValueError):continue
    songs=[]
    for path in root.iterdir():
        if path.name.startswith('.') or not path.is_file() or path.suffix.lower() not in AUDIO:continue
        try:
            track_path(path,root)
            songs.append({'kind':'track','name':track_title(path),'path':str(path),
                          'folder':str(root),'count':1})
        except (OSError,ValueError):continue
    return rows+sorted(songs,key=lambda row:row['name'].casefold())

def playlist_details(value,root):
    target=Path(value)
    if target.is_file():
        track=track_path(target,root)
        paths=[str(track)];folder=track.parent;name=track_title(track);kind='track'
    else:
        folder=folder_path(target,root)
        paths=tracks_in(folder,root);name=folder.name;kind='playlist'
    return {'path':str(target.resolve()),'folder':str(folder),'name':name,'kind':kind,
            'count':len(paths),'tracks':[{'path':path,'title':track_title(path)} for path in paths]}

class Queue:
    def __init__(self):
        self.original=[];self.items=[];self.index=0;self.shuffle=False;self.repeat='off'
    @property
    def current(self):
        return self.items[self.index] if self.items else None
    def load(self,items,shuffle=False):
        self.original=list(items);self.items=list(items);self.index=0;self.shuffle=shuffle
        if shuffle:random.shuffle(self.items)
    def set_shuffle(self,enabled):
        current=self.current
        self.shuffle=enabled
        self.items=list(self.original)
        if enabled:
            if current in self.items:self.items.remove(current)
            random.shuffle(self.items)
            if current:self.items.insert(0,current)
        self.index=self.items.index(current) if current in self.items else 0
    def advance(self,step=1,eos=False):
        if not self.items:return None
        if eos and self.repeat=='one':return self.current
        index=self.index+step
        if index>=len(self.items):
            if self.repeat!='all':return None
            index=0
        if index<0:index=len(self.items)-1 if self.repeat=='all' else 0
        self.index=index
        return self.current
