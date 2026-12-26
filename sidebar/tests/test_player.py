from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from service import Player
from gi.repository import GLib

class PlaybackTests(unittest.TestCase):
    def wait_for(self,predicate,seconds=5):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            while GLib.MainContext.default().pending():GLib.MainContext.default().iteration(False)
            if predicate():return
            time.sleep(.01)
        self.fail('Timed out waiting for playback state')

    def test_start_at_selected_song_and_add_music_destination(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'Music';folder=root/'Playlist';folder.mkdir(parents=True)
            for name in ['first','second','third']:
                subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','anullsrc=r=44100:cl=stereo',
                                '-t','5','-metadata','title='+name,str(folder/(name+'.mp3'))],check=True)
            outside=root/'Other';outside.mkdir();outsider=outside/'unrelated.mp3';outsider.write_bytes(b'')
            player=Player(root,silent=True)
            try:
                from library import tracks_in,playlist_details
                items=tracks_in(folder,root)
                data=playlist_details(folder,root)
                self.assertEqual(data['count'],3)
                self.assertEqual([t['path'] for t in data['tracks']],items)
                self.assertEqual([t['title'] for t in data['tracks']],['first','second','third'])
                player.play_from(folder,items[1])
                self.wait_for(lambda:player.state()['position']>.05)
                self.assertEqual(player.queue.index,1)
                self.assertEqual(player.queue.items,items)
                self.assertFalse(player.queue.shuffle)
                player.next();self.assertEqual(player.queue.current,items[2])
                current=player.queue.current
                with self.assertRaises(ValueError):player.play_from(folder,outsider)
                self.assertEqual(player.queue.current,current)
                single=playlist_details(items[1],root)
                self.assertEqual(single['kind'],'track');self.assertEqual(single['count'],1)
                home=Path(tmp)/'home';app=home/'.local/share/glass-add-music/app.py'
                app.parent.mkdir(parents=True);app.write_text('# test placeholder')
                with patch('service.Path.home',return_value=home),patch('service.subprocess.Popen') as launch:
                    player.add_music(folder)
                    self.assertEqual(launch.call_args.args[0],['/usr/bin/python3',str(app),'--folder',str(folder)])
            finally:player.close()

    def test_mp3_title_pause_seek_and_queue(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);folder=root/'Playlist';folder.mkdir()
            for name in ['first','second']:
                subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','sine=frequency=440:duration=5','-metadata','title='+name+' title',str(folder/(name+'.mp3'))],check=True)
            player=Player(root,silent=True)
            try:
                player.play(folder,False)
                self.wait_for(lambda:player.state()['position']>.15 and player.title=='first title')
                self.assertEqual(player.status,'playing')
                player.toggle();self.assertEqual(player.status,'paused')
                player.seek(2)
                self.wait_for(lambda:player.state()['position']>=1.9)
                player.toggle();self.assertEqual(player.status,'playing')
                player.next();self.wait_for(lambda:player.title=='second title')
                self.assertEqual(player.queue.index,1)
                player.queue.repeat='one';player.next(eos=True)
                self.assertEqual(player.queue.index,1)
                player.queue.repeat='all';player.next();self.assertEqual(player.queue.index,0)
                player.play(folder/'second.mp3',True)
                self.wait_for(lambda:player.title=='second title' and player.state()['position']>.05)
                self.assertEqual(player.queue.items,[str(folder/'second.mp3')])
                self.assertFalse(player.queue.shuffle)
                self.assertEqual(player.folder,str(folder))
                player.restore({'track':str(folder/'second.mp3'),'folder':str(folder),
                                'position':1.5,'status':'paused','shuffle':False,'repeat':'off'})
                self.wait_for(lambda:player.pending_restore is None and player.state()['position']>=1.4)
                self.assertEqual(player.status,'paused')
                self.assertEqual(player.queue.current,str(folder/'second.mp3'))
                self.assertEqual(len(player.queue.items),2)
                with self.assertRaises(ValueError):player.play(root.parent,False)
            finally:player.close()

if __name__=='__main__':unittest.main()
