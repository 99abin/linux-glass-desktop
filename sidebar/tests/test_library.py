from pathlib import Path
import sys
import subprocess
import time
from unittest.mock import patch
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from library import playlists, tracks_in, Queue

class LibraryTests(unittest.TestCase):
    def test_folders_formats_and_escape(self):
        with tempfile.TemporaryDirectory() as temp:
            base=Path(temp);root=base/'Music';root.mkdir()
            jazz=root/'Jazz';jazz.mkdir();(jazz/'Disc 1').mkdir()
            (jazz/'a.mp3').write_bytes(b'');(jazz/'Disc 1/b.FLAC').write_bytes(b'')
            (jazz/'notes.txt').write_text('ignored')
            (root/'Empty').mkdir();(root/'.hidden').mkdir()
            outside=base/'elsewhere';outside.mkdir();(outside/'secret.mp3').write_bytes(b'')
            (root/'escaped').symlink_to(outside,target_is_directory=True)
            (jazz/'escaped.mp3').symlink_to(outside/'secret.mp3')
            rows=playlists(root)
            self.assertEqual([(r['name'],r['count']) for r in rows],[('Empty',0),('Jazz',2)])
            self.assertEqual(len(tracks_in(jazz,root)),2)
            with self.assertRaises(ValueError):tracks_in(outside,root)
    def test_folders_first_and_individual_tagged_songs(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'Z playlist').mkdir()
            for filename,title in [('z filename','A song title'),('a filename','Z song title')]:
                subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','anullsrc=r=44100:cl=stereo',
                                '-t','0.1','-metadata','title='+title,str(root/(filename+'.mp3'))],check=True)
            rows=playlists(root)
            self.assertEqual([row['kind'] for row in rows],['playlist','track','track'])
            self.assertEqual([row['name'] for row in rows],['Z playlist','A song title','Z song title'])
            self.assertEqual(rows[1]['folder'],str(root))
            self.assertEqual(rows[1]['path'],str(root/'z filename.mp3'))
            self.assertNotIn('Music',[row['name'] for row in rows])

    def test_oldest_added_across_nested_folders(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);nested=root/'A directory';nested.mkdir()
            first=root/'Z oldest.mp3';first.write_bytes(b'');time.sleep(.02)
            second=nested/'B middle.mp3';second.write_bytes(b'');time.sleep(.02)
            third=root/'A newest.mp3';third.write_bytes(b'')
            self.assertEqual(tracks_in(root,root),[str(first),str(second),str(third)])
            # On filesystems without birth time, the modification-time fallback
            # still orders all folders together, independently of filename order.
            with patch('library.added_time',side_effect=lambda p:{str(first):20,str(second):10,str(third):30}[str(p)]):
                self.assertEqual(tracks_in(root,root),[str(second),str(first),str(third)])

    def test_queue_shuffle_and_repeat(self):
        q=Queue();q.load(['a','b','c'])
        self.assertEqual(q.current,'a')
        q.advance();self.assertEqual(q.current,'b')
        q.set_shuffle(True);self.assertEqual(q.current,'b');self.assertCountEqual(q.items,['a','b','c'])
        q.set_shuffle(False);self.assertEqual(q.current,'b');self.assertEqual(q.items,['a','b','c'])
        q.repeat='one';self.assertEqual(q.advance(eos=True),'b')
        q.repeat='all';q.index=2;self.assertEqual(q.advance(),'a');self.assertEqual(q.advance(-1),'c')
        q.repeat='off';self.assertIsNone(q.advance())

if __name__=='__main__':unittest.main()
