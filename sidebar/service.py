#!/usr/bin/python3
"""Session D-Bus playback service. GStreamer stays outside GNOME Shell."""
from pathlib import Path
import json
import threading
import subprocess
import gi
gi.require_version('Gst','1.0')
from gi.repository import Gio, GLib, Gst
from library import Queue, folder_path, playlists, tracks_in, track_path, track_title, playlist_details

NAME='org.abin.GlassMusic'
PATH='/org/abin/GlassMusic'
XML='''<node><interface name="org.abin.GlassMusic">
<method name="GetState"><arg type="s" direction="out"/></method>
<method name="Refresh"/>
<method name="GetPlaylist"><arg type="s" direction="in"/><arg type="s" direction="out"/></method>
<method name="PlayFrom"><arg type="s" direction="in"/><arg type="s" direction="in"/></method>
<method name="AddMusic"><arg type="s" direction="in"/></method>
<method name="Restore"><arg type="s" direction="in"/></method>
<method name="Play"><arg type="s" direction="in"/><arg type="b" direction="in"/></method>
<method name="Toggle"/><method name="Next"/><method name="Previous"/>
<method name="Seek"><arg type="d" direction="in"/></method>
<method name="SetShuffle"><arg type="b" direction="in"/></method>
<method name="CycleRepeat"/>
<method name="OpenFolder"><arg type="s" direction="in"/></method>
<signal name="Changed"><arg type="s"/></signal>
</interface></node>'''

class Player:
    def __init__(self,root=None,silent=False):
        GLib.set_application_name("Glass Music")
        Gst.init(None)
        self.root=Path(root or Path.home()/'Music')
        self.queue=Queue();self.rows=[];self.folder='';self.title='';self.artist='';self.error=''
        self.status='stopped';self.connection=None;self.scanning=False;self.bad_tracks=0;self.pending_restore=None
        self.player=Gst.ElementFactory.make('playbin',None)
        if not self.player:raise RuntimeError('GStreamer playbin is not installed.')
        self.player.set_property('video-sink',Gst.ElementFactory.make('fakesink',None))
        if silent:
            sink=Gst.ElementFactory.make('fakesink',None);sink.set_property('sync',True)
            self.player.set_property('audio-sink',sink)
        bus=self.player.get_bus();bus.add_signal_watch();bus.connect('message',self.message)
        self.refresh()
        self.timer=GLib.timeout_add_seconds(1,self.tick)

    def seconds(self,query):
        ok,value=query(Gst.Format.TIME)
        return max(0,value/Gst.SECOND) if ok else 0

    def state(self):
        return {'playlists':self.rows,'status':self.status,'active':bool(self.queue.current),
                'title':self.title,'artist':self.artist,'folder':self.folder,'track':self.queue.current,
                'single':len(self.queue.items)==1,
                'position':self.seconds(self.player.query_position),'duration':self.seconds(self.player.query_duration),
                'shuffle':self.queue.shuffle,'repeat':self.queue.repeat,'error':self.error,'scanning':self.scanning}

    def emit(self):
        if self.connection:
            self.connection.emit_signal(None,PATH,NAME,'Changed',GLib.Variant('(s)',(json.dumps(self.state()),)))
    def tick(self):
        if self.status=='playing':self.emit()
        return True

    def refresh(self):
        if self.scanning:return
        self.scanning=True
        def work():
            try:rows=playlists(self.root);error=''
            except OSError as exc:rows=[];error=str(exc)
            GLib.idle_add(finish,rows,error)
        def finish(rows,error):
            self.rows=rows;self.scanning=False
            if error:self.error=error
            self.emit();return False
        threading.Thread(target=work,daemon=True).start()

    def play(self,target,shuffle):
        target=Path(target)
        if target.is_file():
            track=track_path(target,self.root)
            items=[str(track)];folder=track.parent;shuffle=False
        else:
            folder=folder_path(target,self.root)
            items=tracks_in(folder,self.root)
        if not items:raise ValueError('This playlist has no supported audio files yet.')
        self.queue.load(items,shuffle);self.folder=str(folder);self.bad_tracks=0
        self.load_current()

    def play_from(self,folder,selected):
        folder=folder_path(folder,self.root)
        selected=str(track_path(selected,self.root))
        items=tracks_in(folder,self.root)
        # Validate membership before replacing any currently playing queue.
        index=next((i for i,path in enumerate(items) if str(Path(path).resolve())==selected),None)
        if index is None:raise ValueError('That song is not in this playlist.')
        self.queue.load(items,False);self.queue.index=index
        self.folder=str(folder);self.bad_tracks=0
        self.load_current()

    def add_music(self,folder):
        folder=folder_path(folder,self.root)
        app=Path.home()/'.local/share/glass-add-music/app.py'
        if not app.is_file():raise RuntimeError('Install the Add Music action first.')
        subprocess.Popen(['/usr/bin/python3',str(app),'--folder',str(folder)],
                         start_new_session=True,close_fds=True)

    def get_playlist_async(self,target,invocation):
        def finish(data,error):
            if error:invocation.return_dbus_error(NAME+'.Error',error)
            else:invocation.return_value(GLib.Variant('(s)',(json.dumps(data),)))
            return False
        def work():
            try:data=playlist_details(target,self.root)
            except Exception as exc:GLib.idle_add(finish,None,str(exc))
            else:GLib.idle_add(finish,data,None)
        threading.Thread(target=work,daemon=True).start()

    def restore(self,snapshot):
        """Restore a loaded song after a service update without playing other tracks."""
        track=track_path(snapshot['track'],self.root)
        folder=folder_path(snapshot['folder'],self.root)
        items=[str(track)] if snapshot.get('single') else tracks_in(folder,self.root)
        if str(track) not in items:raise ValueError('The restored track is not in this playlist.')
        self.queue.load(items,bool(snapshot.get('shuffle')))
        self.queue.index=self.queue.items.index(str(track))
        self.queue.repeat=snapshot.get('repeat') if snapshot.get('repeat') in ('off','all','one') else 'off'
        self.folder=str(folder);self.title=track_title(track);self.artist='';self.error=''
        self.player.set_state(Gst.State.NULL)
        self.player.set_property('uri',track.as_uri())
        self.pending_restore=(max(0,float(snapshot.get('position',0))),snapshot.get('status')=='playing')
        self.status='paused';self.player.set_state(Gst.State.PAUSED);self.emit()

    def load_current(self):
        self.pending_restore=None
        self.player.set_state(Gst.State.NULL)
        self.title=track_title(self.queue.current);self.artist='';self.error=''
        self.player.set_property('uri',Path(self.queue.current).as_uri())
        self.player.set_state(Gst.State.PLAYING);self.status='playing';self.emit()

    def toggle(self):
        if not self.queue.current:return
        if self.status=='playing':
            self.player.set_state(Gst.State.PAUSED);self.status='paused'
        elif self.status=='stopped':self.load_current()
        else:self.player.set_state(Gst.State.PLAYING);self.status='playing'
        self.emit()

    def seek(self,seconds):
        duration=self.seconds(self.player.query_duration)
        if duration:
            self.player.seek_simple(Gst.Format.TIME,Gst.SeekFlags.FLUSH|Gst.SeekFlags.KEY_UNIT,int(min(duration,max(0,seconds))*Gst.SECOND))
            self.emit()

    def next(self,step=1,eos=False):
        if step<0 and self.seconds(self.player.query_position)>3:
            self.seek(0);return
        if self.queue.advance(step,eos):self.load_current()
        elif self.queue.current:
            self.player.set_state(Gst.State.PAUSED);self.status='stopped';self.emit()

    def message(self,bus,message):
        if message.type==Gst.MessageType.EOS:
            self.bad_tracks=0;self.next(eos=True)
        elif message.type==Gst.MessageType.ERROR:
            error,_=message.parse_error();self.error=error.message
            self.bad_tracks+=1
            # Stop rather than loop forever if the whole playlist cannot decode.
            if self.bad_tracks<len(self.queue.items) and self.queue.repeat!='one' and self.queue.advance():
                self.load_current()
            else:
                self.player.set_state(Gst.State.NULL);self.status='stopped';self.emit()
        elif message.type==Gst.MessageType.TAG:
            tags=message.parse_tag()
            ok,title=tags.get_string('title')
            if ok:self.title=title
            ok,artist=tags.get_string('artist')
            if ok:self.artist=artist
            self.emit()
        elif message.type==Gst.MessageType.ASYNC_DONE:
            if self.pending_restore:
                seconds,playing=self.pending_restore;self.pending_restore=None
                self.seek(seconds)
                if playing:self.player.set_state(Gst.State.PLAYING);self.status='playing'
            self.emit()

    def dispatch(self,connection,sender,path,interface,method,parameters,invocation):
        try:
            args=parameters.unpack()
            if method=='GetState':
                invocation.return_value(GLib.Variant('(s)',(json.dumps(self.state()),)));return
            if method=='GetPlaylist':
                self.get_playlist_async(args[0],invocation);return
            if method=='Refresh':self.refresh()
            elif method=='Play':self.play(*args)
            elif method=='PlayFrom':self.play_from(*args)
            elif method=='AddMusic':self.add_music(*args)
            elif method=='Restore':self.restore(json.loads(args[0]))
            elif method=='Toggle':self.toggle()
            elif method=='Next':self.next()
            elif method=='Previous':self.next(-1)
            elif method=='Seek':self.seek(*args)
            elif method=='SetShuffle':self.queue.set_shuffle(args[0]);self.emit()
            elif method=='CycleRepeat':
                modes=['off','all','one'];self.queue.repeat=modes[(modes.index(self.queue.repeat)+1)%3];self.emit()
            elif method=='OpenFolder':
                folder=folder_path(args[0],self.root)
                Gio.AppInfo.launch_default_for_uri(folder.as_uri(),None)
            else:raise ValueError('Unknown action')
            invocation.return_value(GLib.Variant('()',()))
        except Exception as exc:
            self.error=str(exc);self.emit()
            invocation.return_dbus_error(NAME+'.Error',str(exc))

    def acquired(self,connection,name):
        self.connection=connection
        self.registration=connection.register_object(PATH,Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0],self.dispatch,None,None)

    def close(self):
        self.player.set_state(Gst.State.NULL)
        if self.timer:GLib.source_remove(self.timer);self.timer=0

if __name__=='__main__':
    player=Player()
    owner=Gio.bus_own_name(Gio.BusType.SESSION,NAME,Gio.BusNameOwnerFlags.NONE,player.acquired,None,None)
    loop=GLib.MainLoop()
    GLib.unix_signal_add(GLib.PRIORITY_DEFAULT,15,lambda:(loop.quit(),False)[1])
    try:loop.run()
    finally:player.close();Gio.bus_unown_name(owner)
