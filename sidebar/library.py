"""Local Music folder indexing and playback queue, independent of the UI."""
from pathlib import Path
import os
import random

AUDIO = {'.mp3','.m4a','.aac','.ogg','.oga','.opus','.flac','.wav','.wma','.aiff','.aif','.mp4','.webm'}

def folder_path(value, root):
    path=Path(value).resolve(strict=True)
    root=Path(root).resolve()
    if not path.is_dir() or not path.is_relative_to(root):
        raise ValueError('Choose a playlist inside ~/Music.')
    return path

def tracks_in(folder, root):
    folder=folder_path(folder, root)
    tracks=[]
    for parent, dirs, files in os.walk(folder, followlinks=False):
        dirs[:]=sorted(d for d in dirs if not d.startswith('.') and not (Path(parent)/d).is_symlink())
        for name in sorted(files, key=str.casefold):
            path=Path(parent)/name
            if path.suffix.lower() in AUDIO and path.resolve().is_relative_to(Path(root).resolve()):
                tracks.append(str(path))
    return tracks

def playlists(root):
    root=Path(root)
    if not root.is_dir():return []
    rows=[]
    if any(p.is_file() and p.suffix.lower() in AUDIO for p in root.iterdir()):
        rows.append({'name':'Music','path':str(root),'count':len(tracks_in(root,root))})
    for folder in sorted(root.iterdir(),key=lambda p:p.name.casefold()):
        if folder.name.startswith('.') or not folder.is_dir():continue
        try:
            folder_path(folder,root)
            rows.append({'name':folder.name,'path':str(folder),'count':len(tracks_in(folder,root))})
        except (OSError,ValueError):continue
    return rows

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
